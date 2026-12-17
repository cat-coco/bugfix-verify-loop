"""A process-local teaching model. No network, browser, business DB or live user data."""
from copy import deepcopy

FAULTS = {
    "M1": "一律禁止保存",
    "M2": "只检查首行",
    "M3": "只检查首个排除项",
    "M4": "全表比对，跨行误拦",
    "M5": "已提示冲突但仍发请求，下游拒绝，原值不变",
    "M6": "只校验新增",
    "M7": "编辑回填时漏验非首行的非首项",
    "M8": "空排除列表也禁止保存"
}

def submit(mode, lines, previous, version):
    """The model under test never receives the oracle, case IDs or expected outcomes."""
    if version not in ("original", "reference", *FAULTS):
        raise ValueError(version)
    db, sent = deepcopy(previous), []
    sources = {line["source"] for line in lines}
    invalid = version == "M1"
    for i, line in enumerate(lines):
        if version == "M2" and i > 0:
            continue
        if version == "M8" and not line["exclude"]:
            invalid = True
        for j, account in enumerate(line["exclude"]):
            if version == "M3" and j > 0:
                continue
            if version == "M7" and mode == "edit" and i > 0 and j > 0:
                continue
            if version == "M4":
                invalid |= account in sources
            else:
                invalid |= account == line["source"]
    if version == "original" or (version == "M6" and mode == "edit"):
        invalid = False
    if invalid:
        if version == "M5":
            sent.append(deepcopy(lines))
        msg = "排除行的科目不能与该规则行数据源的科目相同"
    else:
        sent.append(deepcopy(lines))
        db = deepcopy(lines)
        msg = "保存成功"
    return {"message": msg, "requests": len(sent), "stored": db}
