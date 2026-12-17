#!/usr/bin/env python3
"""Deterministic, local Verify Suite runner. Not an OS sandbox."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import urllib.request
import urllib.error
import urllib.parse
import xml.etree.ElementTree as ET

from jsonschema import Draft202012Validator

SCHEMA = Path(__file__).resolve().parent.parent / 'references' / 'verify-suite.schema.json'
TOKEN = re.compile(r'\{((?:state|config|env)(?:\.[A-Za-z0-9_-]+)+)\}')
MISSING = object()
MAX_BODY = 2 * 1024 * 1024
MAX_LOG_READ = 2 * 1024 * 1024


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'), parse_constant=lambda x: (_ for _ in ()).throw(ValueError('Invalid JSON constant: '+x)))


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(65536), b''):
            h.update(block)
    return h.hexdigest()


def lookup(value, path):
    for key in path.split('.'):
        if isinstance(value, dict) and key in value:
            value = value[key]
        elif isinstance(value, list) and key.isdecimal() and int(key) < len(value):
            value = value[int(key)]
        else:
            return MISSING
    return value


def resolve(value, context):
    if isinstance(value, dict):
        return {k: resolve(v, context) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve(x, context) for x in value]
    if not isinstance(value, str):
        return value
    def get(match):
        v = lookup(context, match.group(1))
        if v is MISSING:
            raise ValueError('Missing context variable: '+match.group(1))
        return v
    match = TOKEN.fullmatch(value)
    if match:
        return get(match)
    def sub(match):
        v = get(match)
        if not isinstance(v, (str, int, float, bool)):
            raise ValueError('Embedded variable must be scalar: '+match.group(1))
        return str(v)
    return TOKEN.sub(sub, value)


def under(root, value):
    p = (root / value).resolve()
    if not p.is_relative_to(root):
        raise ValueError('Path escapes project root: '+str(value))
    return p


def origin(url):
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ('http','https') or not u.hostname or u.username is not None or u.password is not None or u.fragment:
        raise ValueError('Invalid HTTP URL or origin')
    return (u.scheme, u.hostname.lower(), u.port or (443 if u.scheme == 'https' else 80))


def schema_check(suite):
    validator = Draft202012Validator(read_json(SCHEMA))
    errors = sorted(validator.iter_errors(suite), key=lambda e: str(list(e.absolute_path)))
    if errors:
        # Avoid dumping potentially sensitive configuration values.
        raise ValueError('Schema invalid at '+('/'.join(map(str, errors[0].absolute_path)) or '<root>')+' ('+str(errors[0].validator)+')')


def prepare(args):
    root = Path(args.project_root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError('project-root must be a directory')
    suite = read_json(args.suite)
    schema_check(suite)
    context = read_json(args.context) if args.context else {}
    if not isinstance(context, dict):
        raise ValueError('context must be an object')
    # Resolve executable fields only, not descriptions/checks or identifiers.
    for case in suite['verifies']:
        v = case['verify']
        for k in ('cmd','cwd','request','pass','artifacts'):
            if k in v:
                v[k] = resolve(v[k], context)
        if 'cmd' in v:
            v['cmd'] = [str(x) if type(x) in (int,float) else x for x in v['cmd']]
    schema_check(suite)
    ids = set()
    hashes = {}
    allowed = set(map(origin, args.allow_origin))
    for c in suite['verifies']:
        if c['id'] in ids:
            raise ValueError('Duplicate Verify id: '+c['id'])
        ids.add(c['id'])
        v = c['verify']
        if v['type'] == 'http':
            o = origin(v['request']['url'])
            if o[1] not in ('localhost','127.0.0.1','::1') and o not in allowed:
                raise ValueError('HTTP origin is not permitted for '+c['id'])
        else:
            cwd = under(root, v.get('cwd','.'))
            if not cwd.is_dir():
                raise ValueError('Invalid cwd for '+c['id'])
        for p in v.get('artifacts', []):
            file = under(root,p)
            if not file.is_file():
                raise ValueError('Missing artifact: '+p)
            hashes[p] = digest(file)
    return root, suite, hashes


def equal(a,b):
    if type(a) is bool or type(b) is bool:
        return type(a) is type(b) and a == b
    if isinstance(a,(int,float)) and isinstance(b,(int,float)):
        return a == b
    if type(a) is not type(b):
        return False
    if isinstance(a,list):
        return len(a)==len(b) and all(equal(x,y) for x,y in zip(a,b))
    if isinstance(a,dict):
        return a.keys()==b.keys() and all(equal(a[k],b[k]) for k in a)
    return a==b


def evaluate(obs, assertion, include=False):
    target, op, expected = (assertion[k] for k in ('target','op','expected'))
    if target.startswith('headers.'):
        actual = lookup(obs, 'headers.'+target[8:].lower())
    else:
        actual = lookup(obs,target)
    if op == 'exists':
        ok = (actual is not MISSING) == expected
    elif actual is MISSING:
        ok = False
    elif op == 'eq':
        ok = equal(actual,expected)
    elif op == 'ne':
        ok = not equal(actual,expected)
    elif op == 'contains':
        if isinstance(actual,str) and isinstance(expected,str):
            ok = expected in actual
        elif isinstance(actual,list):
            ok = any(equal(x,expected) for x in actual)
        elif isinstance(actual,dict) and isinstance(expected,str):
            ok = expected in actual
        else:
            ok = False
    elif type(actual) in (int,float) and type(expected) in (int,float):
        ok = {'gt':lambda: actual>expected,'gte':lambda: actual>=expected,'lt':lambda: actual<expected,'lte':lambda: actual<=expected}[op]()
    else:
        ok = False
    result = {'target':target,'op':op,'passed':bool(ok),'missing':actual is MISSING}
    if include:
        result['expected'] = expected
        if actual is not MISSING:
            result['actual'] = actual
    return result


def log_text(path):
    with path.open('rb') as f:
        data = f.read(MAX_LOG_READ+1)
    if len(data)>MAX_LOG_READ:
        raise ValueError('Command log exceeds assertion read limit')
    return data.decode('utf-8',errors='replace')


def stop_process(proc):
    if os.name == 'posix':
        try: os.killpg(proc.pid,signal.SIGKILL)
        except ProcessLookupError: pass
    elif os.name == 'nt':
        try: subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'], stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5,check=False)
        except (OSError,subprocess.TimeoutExpired): pass
        if proc.poll() is None: proc.kill()
    else: proc.kill()
    proc.wait(timeout=10)


def process_runner(case, root, evidence):
    v = case['verify']
    env = os.environ.copy()
    env['VERIFY_EVIDENCE_DIR'] = str(evidence)
    opts = {'start_new_session':True} if os.name=='posix' else ({'creationflags':subprocess.CREATE_NEW_PROCESS_GROUP} if os.name=='nt' else {})
    with (evidence/'stdout.log').open('wb') as stdout, (evidence/'stderr.log').open('wb') as stderr:
        proc = subprocess.Popen(v['cmd'],cwd=under(root,v.get('cwd','.')),env=env,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,shell=False,**opts)
        try:
            proc.wait(timeout=case['timeout_seconds'])
        except subprocess.TimeoutExpired:
            stop_process(proc)
            raise TimeoutError('Command timed out')
    obs = {'exit_code':proc.returncode}
    for field in ('stdout','stderr'):
        if any(a['target']==field for a in v['pass']):
            obs[field] = log_text(evidence/(field+'.log'))
    return obs


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def http_runner(case):
    req = case['verify']['request']
    headers = dict(req.get('headers',{}))
    data = None
    if 'body' in req:
        data = json.dumps(req['body'],ensure_ascii=False,allow_nan=False).encode('utf-8')
        if not any(k.lower()=='content-type' for k in headers):
            headers['Content-Type']='application/json'
    request = urllib.request.Request(req['url'],data=data,headers=headers,method=req['method'])
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    try:
        response = opener.open(request, timeout=case['timeout_seconds'])
    except urllib.error.HTTPError as e:
        response = e
    with response:
        body = response.read(MAX_BODY+1)
        if len(body)>MAX_BODY:
            raise ValueError('HTTP response exceeds 2 MiB')
        obs={'status_code':response.code,'headers':{k.lower():v for k,v in response.headers.items()}}
        try: obs['json']=json.loads(body)
        except (ValueError,UnicodeError): pass
        return obs


def run_http_worker(case, evidence):
    # Isolated child gives a wall-clock deadline even for slow streaming responses.
    opts = {'start_new_session':True} if os.name=='posix' else {}
    # Do not pass resolved secrets as argv or save request on disk.
    proc = subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'_http_worker'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,**opts)
    try:
        output,_ = proc.communicate(json.dumps(case,ensure_ascii=False).encode('utf-8'),timeout=case['timeout_seconds'])
    except subprocess.TimeoutExpired:
        stop_process(proc)
        raise TimeoutError('HTTP wall-clock timeout')
    if proc.returncode != 0:
        raise RuntimeError('HTTP worker error')
    result=json.loads(output)
    if 'error' in result:
        if result['error']=='TimeoutError': raise TimeoutError('HTTP timeout')
        raise RuntimeError('HTTP request error: '+result['error'])
    return result['observation']


def execute(case,root,out,include):
    start=time.monotonic()
    evidence=out/'evidence'/case['id']; evidence.mkdir(parents=True)
    result={k:case[k] for k in ('id','name','category','required')}
    result.update({'type':case['verify']['type'],'checks':case['verify']['checks'],'assertions':[],'evidence_dir':str(evidence.relative_to(out))})
    try:
        obs = run_http_worker(case,evidence) if case['verify']['type']=='http' else process_runner(case,root,evidence)
        obs['duration_ms']=round((time.monotonic()-start)*1000)
        result['assertions']=[evaluate(obs,a,include) for a in case['verify']['pass']]
        for k in ('exit_code','status_code'):
            if k in obs: result[k]=obs[k]
        result['status']='PASS' if all(a['passed'] for a in result['assertions']) else 'FAIL'
    except TimeoutError:
        result.update(status='TIMEOUT',error='Execution exceeded timeout')
    except Exception as e:
        result.update(status='ERROR',error=type(e).__name__ + (': '+str(e) if isinstance(e,(RuntimeError,ValueError)) else ''))
    result['duration_ms']=round((time.monotonic()-start)*1000)
    return result


def junit(report,path):
    results=report['results']
    suite=ET.Element('testsuite',name=report['suite_id'],tests=str(len(results)),failures=str(sum(r['status']=='FAIL' for r in results)),errors=str(sum(r['status'] in ('ERROR','TIMEOUT') for r in results)),time=str(sum(r['duration_ms'] for r in results)/1000))
    for r in results:
        case=ET.SubElement(suite,'testcase',name=r['id']+' '+r['name'],classname=r['category'],time=str(r['duration_ms']/1000))
        if r['status']!='PASS':
            tag='failure' if r['status']=='FAIL' else 'error'
            ET.SubElement(case,tag,message=r['status']).text=r.get('error') or ', '.join(a['target']+' '+a['op'] for a in r['assertions'] if not a['passed'])
    ET.ElementTree(suite).write(path,encoding='utf-8',xml_declaration=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['validate','run'])
    parser.add_argument('--suite',required=True)
    parser.add_argument('--context')
    parser.add_argument('--project-root',default='.')
    parser.add_argument('--out')
    parser.add_argument('--allow-origin',action='append',default=[])
    parser.add_argument('--include-assertion-values',action='store_true')
    args=parser.parse_args()
    out=None
    try:
        if args.action=='run':
            if not args.out: raise ValueError('--out required for run')
            candidate=Path(args.out).resolve()
            candidate.mkdir(parents=True,exist_ok=False)
            out=candidate
        root,suite,hashes=prepare(args)
        suite_hash=digest(args.suite)
        context_hash=digest(args.context) if args.context else None
        if args.action=='validate':
            print(json.dumps({'status':'VALID','count':len(suite['verifies']),'suite_sha256':suite_hash},ensure_ascii=False)); return 0
        results=[]
        for case in suite['verifies']:
            result=execute(case,root,out,args.include_assertion_values)
            results.append(result)
            print(f"{result['id']} {result['status']} ({result['duration_ms']} ms)",flush=True)
        summary={s:sum(r['status']==s for r in results) for s in ('PASS','FAIL','ERROR','TIMEOUT')}
        summary['total']=len(results)
        gate='PASS' if all(r['status']=='PASS' for r in results if r['required']) else 'FAIL'
        changed=[p for p,h in hashes.items() if not under(root,p).is_file() or digest(under(root,p))!=h]
        if digest(args.suite)!=suite_hash: changed.append('suite')
        if args.context and digest(args.context)!=context_hash: changed.append('context')
        if changed: gate='ERROR'
        report={'schema_version':'1.0','suite_id':suite['suite_id'],'gate':gate,'suite_sha256':suite_hash,'context_sha256':context_hash,'artifact_sha256':hashes,'changed_during_run':changed,'summary':summary,'optional_warnings':[r['id'] for r in results if not r['required'] and r['status']!='PASS'],'results':results}
        (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        junit(report,out/'junit.xml')
        print(json.dumps({'gate':gate,'summary':summary,'report':str(out/'report.json')},ensure_ascii=False))
        return {'PASS':0,'FAIL':1,'ERROR':2}[gate]
    except Exception as e:
        message=type(e).__name__+': '+str(e)
        if out:
            try:
                (out/'report.json').write_text(json.dumps({'schema_version':'1.0','gate':'ERROR','error':message,'results':[]},ensure_ascii=False,indent=2),encoding='utf-8')
            except OSError: pass
        print(message,file=sys.stderr); return 2


if __name__=='__main__':
    if sys.argv[1:]==['_http_worker']:
        try: result={'observation':http_runner(json.load(sys.stdin))}
        except Exception as e: result={'error':type(e).__name__}
        print(json.dumps(result,ensure_ascii=False))
    else:
        sys.exit(main())
