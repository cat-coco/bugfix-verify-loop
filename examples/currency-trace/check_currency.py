"""Compare independently prepared currency fixtures against normalized offline observations."""
import argparse
import json
import os
import re
from pathlib import Path

def read(p):
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d: raise ValueError("duplicate JSON key")
            d[k]=v
        return d
    return json.loads(p.read_text(encoding='utf8'),object_pairs_hook=unique)

def text(v):
    return type(v) is str and bool(v.strip()) and v.strip()==v

def check(cid,mode,path,fixture,observed):
    def result(status,reason,**facts):
        return dict(case_id=cid,display_type=mode,status=status,reason=reason,**facts)
    if fixture.get('case_id')!=cid or observed.get('case_id')!=cid or not text(fixture.get('dataset')) or fixture.get('dataset')!=observed.get('dataset'):
        return result('BLOCKED','CASE_OR_DATASET_MISMATCH')
    originals=fixture.get('original_by_key')
    if not isinstance(originals,dict) or not originals or not all(text(k) and text(v) for k,v in originals.items()):
        return result('BLOCKED','NO_VALID_INDEPENDENT_SOURCE')
    if not all(observed.get(k) is True for k in ['authenticated','can_manage_adhoc','can_read_data']):
        return result('BLOCKED','ACCESS_NOT_CONFIRMED')
    if observed.get('endpoint')!=path or observed.get('displayType')!=mode:
        return result('BLOCKED','WRONG_REQUEST')
    requested=observed.get('request_currency')
    default=fixture.get('default_currency')
    if (not text(requested) or not text(default) or requested!=fixture.get('request_currency')
            or requested in ('DefaultCurrency',default)):
        return result('BLOCKED','NON_DEFAULT_PRECONDITION_NOT_MET')
    if requested in set(originals.values()) and len(set(originals.values()))==1:
        return result('BLOCKED','INPUT_CANNOT_DISTINGUISH_A_FORCED_COPY')
    if observed.get('business_success') is not True:
        return result('BLOCKED','NO_SUCCESSFUL_RESPONSE')
    if observed.get('all_pages_collected') is not True:
        return result('BLOCKED','COLLECTION_INCOMPLETE')
    rows=observed.get('sources')
    if not isinstance(rows,list) or not rows:
        return result('FAIL','EMPTY_OR_MISSING_SOURCES')
    actual={}
    for row in rows:
        if not isinstance(row,dict) or not text(row.get('source_key')):
            return result('BLOCKED','SOURCE_KEY_UNAVAILABLE')
        key=row['source_key']
        if key in actual: return result('BLOCKED','SOURCE_KEY_NOT_UNIQUE')
        if not text(row.get('currency')): return result('FAIL','MISSING_CURRENCY')
        actual[key]=row['currency']
    if actual.keys()!=originals.keys():
        return result('FAIL','SOURCE_SET_CHANGED',missing_count=len(originals.keys()-actual.keys()),
                      extra_count=len(actual.keys()-originals.keys()))
    changed=sum(actual[k]!=originals[k] for k in originals)
    return result('FAIL' if changed else 'PASS','CURRENCY_CHANGED' if changed else 'PRESERVED',
                  compared=len(originals),mismatch_count=changed)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ['case','mode','endpoint','fixtures','observations']:p.add_argument('--'+key,required=True)
    a=p.parse_args()
    try:
        if not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,79}',a.case): raise ValueError()
        f=read(Path(a.fixtures)/(a.case+'.json'))
        o=read(Path(a.observations)/(a.case+'.json'))
        res=check(a.case,a.mode,a.endpoint,f,o)
    except (ValueError,OSError,AttributeError,TypeError):
        res={'status':'BLOCKED','reason':'MISSING_OR_INVALID_INPUT'}
    payload=json.dumps(res,ensure_ascii=False)
    print(payload)
    if os.getenv('VERIFY_EVIDENCE_DIR'):
        (Path(os.environ['VERIFY_EVIDENCE_DIR'])/'currency-check.json').write_text(payload+'\n',encoding='utf8')
    raise SystemExit({'PASS':0,'FAIL':1,'BLOCKED':2}[res['status']])
