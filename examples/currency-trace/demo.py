"""Synthetic, offline replay only. No EFM connection or platform updates."""
from pathlib import Path
import json,subprocess,sys,tempfile
from convert import convert,write,IDS

home=Path(__file__).resolve().parent
def main(d):
    rows,items=convert(home/'cases.md',d/'converted')
    if {r['id']:r['mode'] for r in rows}!=IDS or len(items)!=2:
        raise ValueError("示例只处理这两条输入。其他导出文件请先用 convert.py。")
    # Separate toy bug for this demo only: INSERT_ROW forces USD. Never infer this role from the library.
    for item in items:
        if item['id']=='EXL040203_096': item['category']='fix'
    suite=d/'verify-suite.json'
    write(suite,{'schema_version':'1.0','suite_id':'OFFLINE-SYNTHETIC-TRACE',
                 'description':'仅限合成回放，模拟 INSERT_ROW 的币种覆盖缺陷。线上未启用。','verifies':items})
    runner=home.parents[1]/'skills/meta-spec-verify-executor/scripts/run_verify.py'
    matrix={'preserved':['PASS','PASS'],'row_overwrite':['FAIL','PASS'],
            'sheet_overwrite':['PASS','FAIL'],'no_access':['BLOCKED','BLOCKED']}
    summary={}
    for flavor,want in matrix.items():
        work=d/flavor
        work.mkdir()
        context=work/'context.json'
        write(context,{'env':{'python':sys.executable},'config':{'fixtures':'examples/oracle','observations':'examples/'+flavor}})
        common=['--project-root',str(home),'--suite',str(suite),'--context',str(context)]
        subprocess.run([sys.executable,str(runner),'validate',*common],check=True,capture_output=True,text=True)
        run=work/'suite'
        r=subprocess.run([sys.executable,str(runner),'run',*common,'--out',str(run)],capture_output=True,text=True)
        if r.returncode not in (0,1): raise RuntimeError(r.stderr)
        report=json.loads((run/'report.json').read_text(encoding='utf8'))
        outcomes=[json.loads((run/'evidence'/cid/'currency-check.json').read_text(encoding='utf8')) for cid in IDS]
        got=[o['status'] for o in outcomes]
        if got!=want or report['changed_during_run'] or report['gate']!=('PASS' if want==['PASS','PASS'] else 'FAIL'):
            raise RuntimeError((flavor,report['gate'],got))
        summary[flavor]={'runner_gate':report['gate'],'observations':outcomes}
        print(flavor,dict(zip(IDS,got)))
    write(d/'summary.json',summary)
    print('离线自检完成。没有请求真实系统。')
if __name__=='__main__':
    if len(sys.argv)==1:
        with tempfile.TemporaryDirectory() as tmp: main(Path(tmp))
    elif len(sys.argv)==2:
        out=Path(sys.argv[1]).resolve()
        out.mkdir(parents=True,exist_ok=False)
        main(out)
    else:
        raise SystemExit('python3 demo.py [new_output_directory]')
