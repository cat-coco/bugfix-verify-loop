"""Draft 2020-12 probes. Does not execute any command in suite files."""
from pathlib import Path
from copy import deepcopy
import json
from jsonschema import Draft202012Validator
root=Path(__file__).resolve().parent
def read(path):
    return json.loads((root/path).read_text(encoding='utf-8'))
schema=read('../../skills/meta-spec-verify-executor/references/verify-suite.schema.json')
Draft202012Validator.check_schema(schema)
validator=Draft202012Validator(schema)
results=[]
def test(label,obj,expected):
    valid=validator.is_valid(obj)
    results.append(dict(probe=label,valid=valid))
    print('接受' if valid else '拒绝',label)
    if valid!=expected:
        raise ValueError(label)
for name in ['example-1.json','example-generator.json','example-plus.json']:
    test(name,read(name),True)
original=read('example-generator.json')
def mutate(label,action,expected=True):
    s=deepcopy(original)
    action(s['verifies'])
    test(label,s,expected)
mutate('重复用例 ID',lambda v:v[1].update(id='V001'))
mutate('必选 fix 既无 oracle 也无 baseline_evidence',lambda v:v[0].pop('oracle'))
mutate('保留金额检查说明却删掉金额断言',lambda v:v[0]['verify']['pass'].pop())
mutate('仅要求 status_code 存在',lambda v:v[0]['verify'].update({'pass':[dict(target='status_code',op='exists',expected=True)]}))
mutate('删除 Playwright 的 artifacts',lambda v:v[1]['verify'].pop('artifacts'))
mutate('必选 fix 改为可选',lambda v:v[0].update(required=False),False)
mutate('HTTP 删除状态码断言',lambda v:v[0]['verify']['pass'].pop(0),False)
mutate('进程断言为 exit_code eq 1',lambda v:v[1]['verify']['pass'][0].update(expected=1),False)
mutate('用例直接添加 branch_id',lambda v:v[0].update(branch_id='B1'),False)
mutate('断言直接添加 assertion_id',lambda v:v[0]['verify']['pass'][2].update(assertion_id='A1'),False)
mutate('构造 101 条不同 ID 的用例',lambda v:v.extend([dict(v[1],id=f'X{i}') for i in range(97)]),False)
