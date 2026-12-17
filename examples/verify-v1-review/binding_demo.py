"""Illustrative HTTP mapping checks. No commands or network requests from a suite are run."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
from jsonschema import Draft202012Validator

root = Path(__file__).resolve().parent
def read(name):
    return json.loads((root / name).read_text(encoding="utf-8"))

validator = Draft202012Validator(read("../../skills/meta-spec-verify-executor/references/verify-suite.schema.json"))
mapping = read("verify-map.example.json")
suite = read("example-plus.json")

def stable(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False)

def static_gaps(s):
    validator.validate(s)
    gaps = []
    if s["suite_id"] != mapping["suite_id"]:
        gaps.append("SUITE_ID")
    counts = Counter(c["id"] for c in s["verifies"])
    gaps.extend("DUPLICATE:" + k for k,n in counts.items() if n>1)
    cases = {v["id"]:v for v in s["verifies"]}
    for binding in mapping["http_bindings"]:
        vid = binding["verify_id"]
        c = cases.get(vid)
        if c is None or not c["required"] or c["category"] != binding["category"]:
            gaps.append("CASE:" + vid)
            continue
        if not (c.get("oracle","").strip() or c.get("baseline_evidence","").strip()):
            gaps.append("BASIS:" + vid)
        verify = c["verify"]
        if verify["type"] != "http" or stable(binding["request"]) != stable(verify.get("request")):
            gaps.append("REQUEST:" + vid)
        # This demo's trusted mapping uses case-relative /verify/pass/N pointers only.
        for a in binding["assertions"]:
            index = int(a["pointer"].split("/")[-1])
            if index >= len(verify["pass"]) or stable(verify["pass"][index]) != stable(a["rule"]):
                gaps.append("ASSERTION:" + vid + "/" + a["id"])
    return gaps

def probe(label, edit, expected):
    candidate = deepcopy(suite)
    edit(candidate["verifies"])
    found = static_gaps(candidate)
    print(label, "Schema 接受，HTTP 映射缺口", found)
    if found != expected:
        raise RuntimeError((found, expected))

if __name__ == "__main__":
    probe("原样",lambda v: None, [])
    probe("删除金额断言",lambda v: v[0]["verify"]["pass"].pop(),["ASSERTION:V001/A3"])
    probe("换成另一个金额",lambda v: v[0]["verify"]["pass"][2].update(expected=0),["ASSERTION:V001/A3"])
    probe("重复 ID",lambda v: v[2].update(id="V002"),["DUPLICATE:V002"])
    probe("删除对照用例",lambda v: v.pop(),["CASE:V005"])
    probe("降级为可选",lambda v: v[4].update(required=False),["CASE:V005"])
    probe("改掉查询期间",lambda v: v[4]["verify"]["request"]["body"].update(period="2026-10"),["REQUEST:V005"])
    print("没有运行真实验证。仍缺脚本级证据", [b["verify_id"] for b in mapping["pending_script_evidence"]])
