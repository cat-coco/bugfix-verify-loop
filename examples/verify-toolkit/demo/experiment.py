"""Generate comparable suites and run them locally. Python 3.9+ standard library."""
import argparse
import hashlib
import itertools
import json
from copy import deepcopy
from pathlib import Path

from model import FAULTS, submit

ROOT = Path(__file__).resolve().parent
DESIGN = json.loads((ROOT / "design.json").read_text(encoding="utf-8"))
FACTORS = [DESIGN["factors"][name] for name in ("mode", "row", "item")]
CHECKS = {"A1": "message", "A2": "requests", "A3": "stored"}

def require(value, reason):
    if not value:
        raise RuntimeError(reason)

def make_case(n, lines, mode, kind, rule, refs, coords=None):
    old = [{"source": "OLD", "exclude": []}] if mode == "edit" else None
    oracle = DESIGN["oracle"][kind]
    expected = {"message": oracle["message"], "requests": oracle["requests"],
                "stored": {"unchanged": old, "submitted": lines}[oracle["state"]]}
    return {"id": f"V{n:02d}", "obligation": rule, "sources": refs,
            "category": "fix" if kind == "reject" else "regression",
            "required": True, "mode": mode, "position": coords, "lines": lines,
            "before": old, "expected": expected}

def generate():
    # Labels come from deliberately constructed inputs, never from submit().
    cases, pairs = [], []
    for coords in itertools.product(*FACTORS):
        mode, row, item = coords
        # For three binary factors, even parity gives a pairwise covering array.
        pair = sum(values.index(v) for values, v in zip(FACTORS, coords)) % 2 == 0
        for conflict in (True, False):
            lines = [{"source": "A", "exclude": ["C", "D"]},
                     {"source": "B", "exclude": ["E", "F"]}]
            lines[row-1]["exclude"][item-1] = lines[row-1]["source"] if conflict else "G"
            refs = ["U1", "I1", "K1"]
            if list(coords) == DESIGN["human_risk_tuple"]:
                refs.append("H1")
            c = make_case(len(cases)+1, lines, mode, "reject" if conflict else "allow",
                          "O1" if conflict else "O2", refs, list(coords))
            cases.append(c)
            if pair:
                pairs.append(c)
    controls = [
        make_case(17, [{"source": "A", "exclude": []}], "create", "allow", "O3", ["K1"]),
        make_case(18, [{"source": "A", "exclude": ["B"]}, {"source": "B", "exclude": ["C"]}],
                  "edit", "allow", "O4", ["K1", "I1"])]
    manual = [c for c in cases if "H1" in c["sources"] and c not in pairs]
    return {"S0": cases[:1], "S1": pairs+controls, "S1H": pairs+manual+controls,
            "S2": cases+controls}

def run_case(case, version):
    actual = submit(case["mode"], deepcopy(case["lines"]), deepcopy(case["before"]), version)
    failed = [a for a, key in CHECKS.items() if actual[key] != case["expected"][key]]
    return {"id": case["id"], "failed": failed, "observed": actual}

def measure(cases):
    # Count each feasible value pair for the conflict cases only.
    pairs = set()
    for c in cases:
        if c["category"] == "fix":
            pairs.update(itertools.combinations(enumerate(c["position"]), 2))
    possible = set()
    for coords in itertools.product(*FACTORS):
        possible.update(itertools.combinations(enumerate(coords), 2))
    out = {"case_ids": [c["id"] for c in cases], "pairs": len(pairs), "possible": len(possible)}
    rows = {name: [run_case(c, name) for c in cases] for name in ("original", "reference", *FAULTS)}
    out["failures"] = {name: {r["id"]: r["failed"] for r in results if r["failed"]}
                       for name, results in rows.items()}
    out["survivors"] = [name for name in FAULTS if not out["failures"][name]]
    out["detected"] = len(FAULTS)-len(out["survivors"])
    return out, rows

def experiment(directory):
    suites = generate()
    results, evidence = {}, {}
    print("组别   用例   目标两两组合   检出错误实现   未检出")
    for label, cases in suites.items():
        r, evidence[label] = measure(cases)
        results[label] = r
        print(f"{label:3}    {len(cases):2d}      {r['pairs']:2d}/{r['possible']}          "
              f"{r['detected']}/{len(FAULTS)}         {','.join(r['survivors']) or '无'}")
    full = results["S2"]["failures"]
    targets = {c["id"] for c in suites["S2"] if c["category"] == "fix"}
    require(set(full["original"]) == targets and len(targets) == 8, "基线失败集合变化")
    require(all(set(v) == set(CHECKS) for v in full["original"].values()), "基线失败原因变化")
    require(not full["reference"], "参考实现未通过")
    require(results["S0"]["detected"] == 1, "S0 检出数变化")
    require(results["S1"]["pairs"] == results["S1"]["possible"] == 12, "两两组合不完整")
    require(results["S1"]["survivors"] == ["M7"], "S1 漏检对象变化")
    require(len(suites["S1H"]) == 12 and not results["S1H"]["survivors"], "人工补充未检出预期错误")
    require(not results["S2"]["survivors"], "S2 仍有漏检")
    require(full["M7"] == {"V15": ["A1", "A2", "A3"]}, "人工补充场景的失败原因变化")
    require(full["M5"] and all(v == ["A2"] for v in full["M5"].values()), "请求断言失效")
    print("S2 原始实现：8 条冲突用例失败，10 条合法用例通过。参考实现：18 条通过。")
    print("仅为离线模型对照实验。没有真实语料或在线用户证据，不能据此签发修复成功。")
    if directory:
        directory.mkdir(parents=True, exist_ok=False)
        hashes = {p: hashlib.sha256((ROOT/p).read_bytes()).hexdigest()
                  for p in ("experiment.py", "model.py", "design.json")}
        data = {"cases": suites["S2"], "evidence": evidence,
                "summary": {"scope": "offline_demo_only", "sha256": hashes,
                            "checks": CHECKS, "faults": FAULTS, "suites": results}}
        for name, value in data.items():
            (directory / (name + ".json")).write_text(
                json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="写入尚不存在的输出目录")
    parser.add_argument("--case", help="单独执行一条用例，如 V15，必须同时指定 --version")
    parser.add_argument("--version", choices=["reference", "original", *FAULTS])
    args = parser.parse_args()
    if args.case or args.version:
        cases = {c["id"]: c for c in generate()["S2"]}
        if args.case not in cases or not args.version or args.out:
            parser.error("单独运行需要 --case V01 至 V18 和 --version，不能同时指定 --out")
        result = run_case(cases[args.case], args.version)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        raise SystemExit(1 if result["failed"] else 0)
    experiment(args.out)
