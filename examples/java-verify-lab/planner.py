"""Small, deterministic planner for the included fee model; no commercial business data."""
import json, hashlib, itertools, subprocess
from pathlib import Path
from urllib.parse import urlencode

HOME=Path(__file__).resolve().parent

def require(x, why):
    if not x:
        raise ValueError(why)

def read(file):
    return Path(file).read_text(encoding="utf-8")

def load(path):
    return json.loads(read(path))

def save(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")

def digest(file):
    return hashlib.sha256(Path(file).read_bytes()).hexdigest()

def canonical(x):
    return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'))

def compile_java(out, *sources):
    out.mkdir()
    subprocess.run(["java","-m","jdk.compiler/com.sun.tools.javac.Main","-proc:none","-encoding","UTF-8",
                    "-d",str(out),*map(str,sources)],check=True)

def scan(root, bug, source=None):
    build=root/"scanner"
    if not build.exists():
        compile_java(build,HOME/"java/Scan.java")
    lines=subprocess.check_output(["java","-cp",str(build),"Scan",str(source or HOME/"java/Fees.java"),
                                  bug['root_class'],bug['root_method']],text=True).splitlines()
    return {"callers":sorted(set(x.split()[1] for x in lines if x.startswith("caller "))),
            "comparisons":[x.split()[1:] for x in lines if x.startswith("comparison ")]}

def oracle(facts, model):
    # This adapter uses explicitly published product rules. No candidate code is consulted.
    cents=facts["cents"]
    low,high=model["valid_cents"]
    require(type(cents) is int and low<=cents<=high, "outside amount domain")
    for k,values in model['dimensions'].items():
        require(type(facts[k]) is bool and facts[k] in values,"bad dimension: "+k)
    values={**facts, "at_least_threshold": cents>=model["threshold"]}
    rules=[r for r in model["decision_table"] if all(values[k]==v for k,v in r["when"].items())]
    require(len(rules)==1, "ambiguous or uncovered business rule: "+str(facts))
    rule=rules[0]
    require(type(rule["fee"]) is int,"fee must be in integer cents")
    return rule['id'],rule['fee']

def discover(facts, bug, model, prior, new_boundaries=()):
    require(facts['callers'] and set(facts['callers'])==set(bug["entry_routes"]), "unmapped caller or route")
    require(facts['comparisons']==[["cents","GREATER_THAN",str(model["threshold"])]],
            "adapter expects exactly one known integer threshold condition; review scope")
    require(model['dimensions']=={'corporate':[False,True], 'express':[False,True]}, "unsupported domain")
    require(model["observable"]==["json.data.fee","json.data.net"] and
            model["observation_rule"]=="net = cents - fee", "unsupported observables")
    require(bug['input_unit']==1, "adapter requires cents")
    n=int(facts['comparisons'][0][2])
    records={}
    def add(inp, reason):
        require(set(inp)=={'entry','cents','corporate','express'},"unknown input shape")
        require(inp['entry'] in facts['callers'],"unknown caller")
        key=canonical(inp)
        if key not in records:
            records[key]={'input':dict(inp),'sources':[]}
        records[key]['sources'].append(reason)
    add(bug["repro"],"U1")
    for entry,cents,corp,exp in itertools.product(facts["callers"],[n-1,n,n+1],*[model['dimensions'][s] for s in ('corporate','express')]):
        add(dict(entry=entry,cents=cents,corporate=corp,express=exp),"boundary-grid")
    for h in prior:
        if (h["subject"],h["rule_set"])==(model["subject"],model["rule_set"]):
            add(h["input"],h["id"])
    # Append new obligations without renumbering or weakening the original ones.
    for t in sorted(set(new_boundaries)):
        for entry,cents,corp,exp in itertools.product(facts['callers'],[t-1,t,t+1],model['dimensions']['corporate'],model['dimensions']['express']):
            add(dict(entry=entry,cents=cents,corporate=corp,express=exp),"patch-threshold:"+str(t))
    require(0<len(records)<=min(100,bug["max_cases"]), "budget exceeded; group explicitly, never truncate")
    plan=[]
    for i,row in enumerate(records.values(),1):
        x=row['input']
        rule,fee=oracle(x,model)
        # The issue describes the incorrect fee for this input on both shared entry points.
        target=all(x[k]==v for k,v in bug['repro'].items() if k!='entry')
        old=bug['old_fee'] if target else fee
        require(not target or old!=fee,"reproduction conflicts with acceptance rule")
        row.update({"id":f"V{i:03d}", "rule":rule,"role":"fix" if target else "regression",
                    "branch":"Fees.fee/waive","input_class":("below" if x['cents']<n else "equal" if x['cents']==n else "above"),
                    "before":[200,0,old,x['cents']-old],"after":[200,0,fee,x['cents']-fee]})
        plan.append(row)
    return plan

FIELDS=['status_code','json.code','json.data.fee','json.data.net']
def case_for(row, issue):
    x=row['input']
    route=issue['entry_routes'][x['entry']]
    params=urlencode([(k,str(x[k]).lower()) for k in ("cents","corporate","express")])
    return {"id":row["id"],"name":x["entry"]+" "+params,
            "category":row["role"],"required":True,"timeout_seconds":10,
            "oracle":"model/business.json#"+row["rule"],
            "verify":{"type":"http","request":{"method":"GET","url":"{env.backend_url}"+route+"?"+params},
                      "pass":[{"target":f,"op":"eq","expected":v} for f,v in zip(FIELDS,row["after"])],
                      "checks":["HTTP success","business success","fee per product rule","net equals amount minus fee"]}}

def generate(plan, issue):
    return {"schema_version":"1.0","suite_id":"FEE-DEMO","verifies":[case_for(r,issue) for r in plan]}

def verify_design(expected,suite,bug):
    # Compare with pre-compiled obligations, not a count populated by the generator.
    actual=suite["verifies"]
    gaps=[]
    ids=[r['id'] for r in actual]
    if len(set(ids))!=len(ids): gaps.append("duplicate case")
    indexed={x['id']:x for x in actual}
    if set(indexed)!={r['id'] for r in expected}:gaps.append("ID set")
    for r in expected:
        cid=r['id']
        if cid not in indexed:
            gaps.append("missing "+cid)
            continue
        c=indexed[cid]
        if c.get('required') is not True or c['category']!=r['role']: gaps.append("role "+cid)
        v=c['verify']
        if v["type"]!="http" or v.get("request")!=case_for(r,bug)['verify']['request']:
            gaps.append("request "+cid)
        rules=[(a['target'],a['op'],a['expected']) for a in v['pass']]
        if canonical(rules)!=canonical(list(zip(FIELDS,['eq']*4,r['after']))):gaps.append("assertions "+cid)
    return gaps
