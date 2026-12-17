"""Isolated regression probes for the supplied CLI. Never signs off a real FIC."""
from pathlib import Path
import json, subprocess, sys, tempfile
CLI = Path(__file__).resolve().parents[2]/'skills/meta-spec-fix-impact/scripts/fix_impact_cli.py'

def put(p, x):
    p.parent.mkdir(exist_ok=True, parents=True)
    p.write_text(json.dumps(x), encoding='utf8')

def call(*args):
    r = subprocess.run([sys.executable, str(CLI), *map(str,args)], capture_output=True, text=True)
    if r.returncode not in (0,1):
        raise RuntimeError(r.stderr + r.stdout)
    return json.loads(r.stdout)

def experiment(root):
    base = root/'systemspec/bugfix/synthetic'
    v = base/'verify'
    a,b = root/'before',root/'after'
    for d in (a,b): d.mkdir()
    for k in ['R1','R2','R3']:
        put(a/(k+'.json'), {'fee':60, 'owner':'A'})
        if k!='R1': put(b/(k+'.json'), {'fee':60, 'owner':'A'})
    corpus = v/'regression-corpus.json'
    delta = v/'delta-report.json'
    results={}
    for name,allowed in [('missing_control',[]),('missing_allowed',['R1']),('extra_change_allowed',['R1'])]:
        put(corpus,{'corpus_id':'demo','min_items':3,'allowed_deltas':allowed,'items':[{'id':k} for k in ('R1','R2','R3')]})
        if name=='extra_change_allowed':
            # Business permits only fee to change. The CLI has only the sample ID.
            put(b/'R1.json',{'fee':0,'owner':'B'})
        r=call('delta','--baseline',a,'--after',b,'--out',delta,'--corpus',corpus)
        results[name]=[r['gate'],json.loads(delta.read_text())['deltas'][0]['type']]
    # Fixture only. No oracle is synthesized. The overall coverage must fail on L4.
    put(v/'result.json',{'run_dir':'runs/probe'})
    statuses={'V1':'PASS','V2':'FAIL','V3':'PASS'}
    put(base/'runs/probe/suite/report.json',{'gate':'FAIL','results':[{'id':k,'status':s} for k,s in statuses.items()]})
    put(v/'verify-suite.json',{'verifies':[{'id':k,'category':cat,'required':True,'oracle':'fixture'}
        for k,cat in [('V1','fix'),('V2','boundary'),('V3','regression')]]})
    put(base/'solution/fix-contract.json',{'changed_branches':[{'id':'B','input_classes':[{'id':'I'}],
          'positive_cases':['V1','V2'],'negative_cases':['V3']}]})
    for label,order in [('failed_first',['V1','V2','V3']),('failed_last',['V1','V3','V2'])]:
        put(base/'solution/impact-matrix.json',{'cases':[{'case_id':'M'+k,'verify_id':k,'branch_id':'B','input_class':'I'} for k in order]})
        r=call('coverage','--project-root',root,'--bug-id','synthetic')
        results[label]={'L1':r['layers']['L1_target']['status'],'L2':r['layers']['L2_invariant']['status'],'whole_gate':r['gate']}
    print(json.dumps(results,indent=2))
    assert results['missing_control']==['FAIL','missing']
    assert results['missing_allowed']==['PASS','expected']
    assert results['extra_change_allowed']==['PASS','expected']
    assert results['failed_first']=={'L1':'PASS','L2':'PASS','whole_gate':'FAIL'}
    assert results['failed_last']=={'L1':'PASS','L2':'FAIL','whole_gate':'FAIL'}

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        experiment(Path(tmp))
