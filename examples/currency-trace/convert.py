"""Import one exported feature path, recognize the two EXL currency scenarios, emit draft cases."""
import argparse
import hashlib
import json
from pathlib import Path
import re

ENDPOINT='efm/adHocAnalysisService/services/adhocrun/dataTraceFacade/v1/adhoc/cell/trace'
IDS={'EXL040203_096':'INSERT_ROW','EXL040203_097':'NEW_SHEET'}

def write(path, data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n', encoding='utf-8')

def parse(text):
    # Export assumed to contain a full breadcrumb for a leaf. Do not guess a level
    # from repeated ## markers if switching features within a single export.
    text=re.sub(r'\\(?=[#\-]|[ \t]*$)', '', text, flags=re.M)
    parts=re.split(r'(?m)^###\s*用例名称\s*[:：]',text)
    crumbs=re.findall(r'(?m)^##\s*特性名称\s*[:：][ \t]*(.+)$',parts[0])
    if not crumbs or len(parts)==1:
        raise ValueError('未识别路径或用例，请使用示例中的单个叶目录导出格式')
    if any(re.search(r'(?m)^##\s*特性名称',p) for p in parts[1:]):
        raise ValueError('多个叶目录请按完整目录路径分别导出，避免猜测层级')
    rows=[]
    for block in parts[1:]:
        fields={}
        for m in re.finditer(r'(?ms)^-[ \t]+([^:：\n]+)[:：][ \t]*(.*?)(?=^-[ \t]+[^:：\n]+[:：]|^-{3,}|\Z)',block):
            key=m[1].strip()
            if key in fields: raise ValueError('重复字段 '+key)
            fields[key]=m[2].strip()
        title=fields.get('用例名称',block.splitlines()[0].strip())
        cid=fields.get('用例编号','')
        steps=fields.get('测试步骤','')
        expected=fields.get('预期结果','')
        pre=fields.get('前置条件','')
        clean=re.sub(r'[\s"“”]+','',steps).replace('，',',')
        match=re.fullmatch(r'1[、.]调接口/?'+re.escape(ENDPOINT)+r'2[、.]displayType传(INSERT_ROW|NEW_SHEET),Currency传非DefaultCurrency[。;；]?',clean)
        problems=[]
        if not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,79}',cid): problems.append('未识别编号')
        if not match: problems.append('接口或操作未匹配此模板')
        if not re.fullmatch(r'(1[、.])?返回的来源数据Currency不需要做处理[。；;]?',re.sub(r'\s','',expected)):
            problems.append('预期需要单独解析')
        if re.sub(r'\s','',pre)!='1.用户正常登录EFM系统；2.用户拥有即席管理权限，拥有数据权限；':
            problems.append('前置条件需要单独绑定')
        if not any(x.startswith('EXL040203-') for x in crumbs) or crumbs[-1].strip()!='后端':
            problems.append('不属于目标后端子特性')
        if match and cid in IDS and IDS[cid]!=match[1]: problems.append('编号对应的模式已变化')
        rows.append(dict(id=cid,title=title,feature_path=crumbs,platform_automatable=fields.get('可自动化用例'),
                         platform_automated=fields.get('自动化类型'),preconditions=pre,steps=steps,expected=expected,
                         source_sha256=hashlib.sha256(block.encode()).hexdigest(),gaps=problems,
                         mode=match[1] if match else None,endpoint=ENDPOINT if match else None,
                         state='REVIEW' if problems else 'OFFLINE_CANDIDATE',live_enabled=False))
    if len({r['id'] for r in rows})!=len(rows): raise ValueError('用例编号冲突，不能合并')
    return rows

def item(row):
    return dict(id=row['id'], name=row['title'],category='regression',required=True,timeout_seconds=15,
                oracle='独立来源币种快照，按稳定来源键比较。仅限此样例假设。',
                verify={'type':'script','cmd':['{env.python}','check_currency.py','--case',row['id'],
                    '--mode',row['mode'],'--endpoint',row['endpoint'],'--fixtures','{config.fixtures}',
                    '--observations','{config.observations}'],
                    'pass':[{'target':'exit_code','op':'eq','expected':0}],
                    'checks':['独立来源样本有效，币种可区分','登录和两项权限已确认，实际请求与样本匹配',
                              '接口业务成功且结果完整','逐键核对返回来源行及其原币种'],
                    'artifacts':['check_currency.py','{config.fixtures}/'+row['id']+'.json']})

def convert(src,out):
    rows=parse(src.read_text(encoding='utf-8-sig'))
    out.mkdir(exist_ok=False,parents=True)
    write(out/'case-plan.json',rows)
    items=[item(r) for r in rows if not r['gaps']]
    write(out/'regression-fragment.json',{'verifies':items})
    return rows,items

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('export',type=Path)
    ap.add_argument('--out',type=Path,required=True)
    args=ap.parse_args()
    rows,items=convert(args.export,args.out)
    print('输入',len(rows),'离线候选',len(items),'需复核',len(rows)-len(items),'线上启用 0')
    raise SystemExit(0 if len(rows)==len(items) else 2)
