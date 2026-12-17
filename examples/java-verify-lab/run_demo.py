"""Reproduce the isolated Java experiment. No external services or production writes."""
import sys, subprocess, contextlib, argparse
from pathlib import Path
from planner import HOME, read, load, save, digest, canonical, require, compile_java, scan, discover, generate, verify_design, FIELDS

REPO=HOME.parents[1]
RUNNER=REPO/"skills/meta-spec-verify-executor/scripts/run_verify.py"
ORIGINAL=HOME/"java/Fees.java"
SOURCE=[ORIGINAL,HOME/'java/Scan.java',HOME/'java/Serve.java',HOME/'planner.py',HOME/'run_demo.py',RUNNER,
        REPO/'skills/meta-spec-verify-executor/references/verify-suite.schema.json',*(HOME/"model").glob("*.json")]

def build(root,version):
    d=root/version
    d.mkdir()
    code=read(ORIGINAL)
    if version!='original':
        old='corporate && !express && cents > 10000'
        require(code.count(old)==1,'unknown original section')
        code=code.replace(old,read(HOME/f'variants/{version}.txt').strip())
    (d/'Fees.java').write_text(code,encoding='utf8')
    compile_java(d/'build',d/'Fees.java', HOME/'java/Serve.java')
    return d

@contextlib.contextmanager
def server(d,port):
    with subprocess.Popen(['java','-cp',str(d/'build'),'Serve',str(port)],
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as p:
        try:
            actual=int(p.stdout.readline())
            require(port in (0,actual),"port drift")
            yield actual
        finally:
            p.stdin.close()
            try: p.wait(timeout=5)
            except subprocess.TimeoutExpired: p.kill();p.wait()
            require(p.returncode==0,"server shutdown failed")

def inspect(report,plan,side,locked):
    require(report["suite_id"]=="FEE-DEMO" and not report["changed_during_run"],"wrong run or changed input")
    require(report["suite_sha256"]==locked["verify-suite.json"] and
            report["context_sha256"]==locked["context.json"],"digest mismatch")
    require([r["id"] for r in report["results"]]==[p["id"] for p in plan],"missing case / order mismatch")
    failed=[]
    for r,p in zip(report["results"],plan):
        rows=r['assertions']
        require(r["required"] and r["category"]==p["role"] and r["status"] in ("PASS","FAIL"),"invalid run")
        require([v['target'] for v in rows]==FIELDS and all(v["op"]=="eq" for v in rows),"assertion drift")
        require(all(not a['missing'] and type(a.get('actual')) is int for a in rows),"missing or wrong type")
        actual=[a['actual'] for a in rows]
        require([a['expected'] for a in rows]==p["after"],"wrong expected values")
        require([a['passed'] for a in rows]==[a==b for a,b in zip(actual,p['after'])],"inconsistent results")
        require((r['status']=='PASS')==(actual==p["after"]),"inconsistent case")
        if side=="original":
            require(actual==p['before'],"baseline signature mismatch "+r['id'])
        if r['status']!='PASS':failed.append(r['id'])
    require((report["gate"]=="PASS")==(not failed),"unexpected gate")
    return failed

def run(out, expand):
    out.mkdir(parents=True,exist_ok=False)
    issue=load(HOME/"model/issue.json")
    rules=load(HOME/"model/business.json")
    prior=load(HOME/"model/prior.json")
    facts=scan(out,issue)
    plan=discover(facts,issue,rules,prior)
    extras=[]
    if expand:
        # New revision: see only structural impact, never use the candidate as oracle.
        probe=out/'inspect'
        probe.mkdir()
        candidate=build(probe,'large')/'Fees.java'
        updated=scan(out,issue,candidate)
        require(updated['callers']==facts['callers'], 'new route, re-run impact discovery')
        known={int(c[2]) for c in facts['comparisons']}
        require(all(k=='cents' and op in ('GREATER_THAN','GREATER_THAN_EQUAL','EQUAL_TO','LESS_THAN_EQUAL','LESS_THAN')
                    for k,op,n in updated['comparisons']), 'unsupported predicate')
        extra={int(c[2]) for c in updated['comparisons']}-known
        save(out/'impact-change.json',{'original':facts,'candidate':updated,'new_thresholds':sorted(extra)})
        revised=discover(facts,issue,rules,prior,extra)
        require(generate(revised[:len(plan)],issue)==generate(plan,issue),'existing assertions drifted')
        plan=revised
        extras=[candidate,out/'impact-change.json',HOME/'variants/large.txt']
    save(out/'facts.json',facts)
    save(out/'obligations.json',plan)
    suite=generate(plan,issue)
    require(not verify_design(plan,suite,issue),"invalid generated suite")
    save(out/'verify-suite.json',suite)
    print('AST',facts,'obligations',len(plan),flush=True)
    # Initial revision never reads candidate implementations before baseline collection.
    port=0
    versions={}
    for version in (['original','large','reference'] if expand else ['original','broad','large','reference']):
        d=build(out,version)
        with server(d,port) as port:
            common=['--suite',str(out/'verify-suite.json'),'--project-root',str(out),'--context',str(out/'context.json')]
            if version=='original':
                save(out/'context.json',{'env':{'backend_url':'http://127.0.0.1:'+str(port)}})
                paths=SOURCE+extras+[out/p for p in ('verify-suite.json','context.json','facts.json','obligations.json')]
                def freeze():
                    return {str(p.relative_to(REPO)) if p in SOURCE else p.name:digest(p) for p in paths}
                locked=freeze()
                save(out/'lock.json',locked)
                subprocess.run([sys.executable,str(RUNNER),'validate',*common],check=True)
            require(locked==freeze(),'changes before run')
            report_dir=d/'suite'
            # Values are synthetic. Do not enable value logging for sensitive data.
            r=subprocess.run([sys.executable,str(RUNNER),'run',*common,'--out',str(report_dir),
                              '--include-assertion-values'],capture_output=True,text=True,timeout=240)
            (d/'runner.log').write_text(r.stdout+r.stderr,encoding='utf8')
            require(r.returncode in (0,1),r.stderr)
            require(locked==freeze(),'changes during run')
            report=load(report_dir/'report.json')
            failed=inspect(report,plan,version,locked)
            require((r.returncode==0)==(not failed),'exit inconsistency')
            focus=[x for x in plan if 'U1' in x['sources']]
            version_result={'runner_gate':report['gate'],'failed':failed,
                            'repro_only':[x['id'] for x in focus if x['id'] in failed],
                            'grid':[x['id'] for x in plan if 'boundary-grid' in x['sources'] and x['id'] in failed],
                            'rule_violations':[{'input':x['input'],'rule':x['rule']} for x in plan if x['id'] in failed],
                            'java_sha256':digest(d/'Fees.java'),'report_sha256':digest(report_dir/'report.json')}
            versions[version]=version_result
            print(version,report['gate'],failed,flush=True)
    save(out/'summary.json',{'scope':'synthetic Java fee model only','plans':len(plan),'versions':versions})
    observed=[(len(v['repro_only']),len(v['grid']),len(v['failed'])) for v in versions.values()]
    expected=[(1,2,2),(0,0,12),(0,0,0)] if expand else [(1,2,2),(0,2,2),(0,0,1),(0,0,0)]
    require(observed==expected, 'demo expectations changed')
    print("Experiment reproduced. No production FIC gate was evaluated.")

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument('--out',type=Path,required=True)
    cli.add_argument('--expand',action='store_true',help='Replan from the large patch in an independent revision')
    args=cli.parse_args()
    run(args.out.resolve(),args.expand)
