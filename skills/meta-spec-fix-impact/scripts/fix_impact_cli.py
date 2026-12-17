#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""meta-spec-fix-impact：修复影响契约（FIC）、影响矩阵、差分回归与四层覆盖校验。

子命令：
    validate  校验 fix-contract / impact-matrix / corpus 与 verify suite 的映射
    coverage  计算 L1/L2/L3/L4 四层覆盖并写出 verify/coverage.json
    delta     对比 baseline/after 快照，输出 delta-report.json
    status    查看 FIC 相关产物
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
CONTRACTS = SKILL_DIR / "contracts"

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_BLOCKED = 2
EXIT_USAGE = 4

SNAPSHOT_SUFFIXES = (".json", ".txt", ".md", ".xml", ".csv", ".log")
LAYER_NAMES = ("L1_target", "L2_invariant", "L3_corpus", "L4_observable")

try:
    import jsonschema
except ImportError:  # 可选依赖
    jsonschema = None


class ImpactError(Exception):
    def __init__(self, code: str, message: str, exit_code: int = EXIT_USAGE) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def read_json(path: Path, errors: List[str], label: str) -> Optional[Any]:
    if not path.is_file():
        errors.append(f"{label} 不存在：{path.name}")
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{label} 无法解析：{exc}")
        return None


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def validate_schema(payload: Any, schema_name: str, label: str, errors: List[str]) -> None:
    if payload is None:
        return
    if jsonschema is None:
        if not isinstance(payload, dict):
            errors.append(f"{label} 必须是对象")
        return
    schema = json.loads((CONTRACTS / schema_name).read_text(encoding="utf-8"))
    try:
        jsonschema.validate(payload, schema)
    except jsonschema.ValidationError as exc:
        location = "/".join(str(item) for item in exc.absolute_path) or "<root>"
        errors.append(f"{label} 不符合契约（{location}）：{exc.message}")


def bug_dir(project_root: Path, bug_id: str) -> Path:
    return project_root / "systemspec" / "bugfix" / bug_id


def envelope(command: str, bug_id: Optional[str]) -> Dict[str, Any]:
    return {"command": command, "status": "FAIL", "code": None,
            "bug_id": bug_id, "errors": [], "warnings": []}


def emit(payload: Dict[str, Any], pretty: bool, exit_code: int) -> int:
    print(json.dumps(payload, ensure_ascii=False, indent=2 if pretty else None))
    return exit_code


def suite_cases(base: Path, errors: List[str], required: bool = True) -> Dict[str, Dict[str, Any]]:
    path = base / "verify" / "verify-suite.json"
    if not path.is_file():
        if required:
            errors.append("verify/verify-suite.json 不存在")
        return {}
    doc = read_json(path, [], "verify/verify-suite.json")
    cases: Dict[str, Dict[str, Any]] = {}
    if not isinstance(doc, dict):
        if required:
            errors.append("verify/verify-suite.json 必须是对象")
        return cases
    for item in doc.get("verifies") or []:
        if isinstance(item, dict) and item.get("id"):
            cases[str(item["id"])] = item
    if not cases and required:
        errors.append("verify/verify-suite.json 没有可用用例")
    return cases


def load_run_results(base: Path, errors: List[str]) -> Dict[str, str]:
    """读取最近一次 run_verify 的逐用例状态；没有执行记录时 L1/L2 不得通过。"""
    result_path = base / "verify" / "result.json"
    if not result_path.is_file():
        errors.append("verify/result.json 缺失，无法确认用例执行结果")
        return {}
    try:
        result = json.loads(result_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"verify/result.json 无法解析：{exc}")
        return {}
    run_dir = result.get("run_dir") if isinstance(result, dict) else None
    if not run_dir:
        errors.append("verify/result.json 缺少 run_dir")
        return {}
    candidate = Path(str(run_dir))
    run_path = base / candidate if candidate.parts and candidate.parts[0] == "runs" \
        else base / "runs" / candidate
    report_path = run_path / "suite" / "report.json"
    if not report_path.is_file():
        errors.append(f"{report_path.relative_to(base).as_posix()} 缺失，无法确认用例执行结果")
        return {}
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"suite/report.json 无法解析：{exc}")
        return {}
    statuses: Dict[str, str] = {}
    for item in report.get("results") or []:
        if isinstance(item, dict) and item.get("id"):
            statuses[str(item["id"])] = str(item.get("status") or "UNKNOWN")
    return statuses


def contract_branch_ids(contract: Dict[str, Any]) -> List[str]:
    return [str(item.get("id")) for item in contract.get("changed_branches") or []
            if isinstance(item, dict) and item.get("id")]


def cmd_validate(args: Any, base: Path) -> Tuple[Dict[str, Any], int]:
    payload = envelope("validate", args.bug_id)
    errors: List[str] = []
    warnings: List[str] = []
    contract = read_json(base / "solution" / "fix-contract.json", errors, "solution/fix-contract.json")
    matrix = read_json(base / "solution" / "impact-matrix.json", errors, "solution/impact-matrix.json")
    corpus_path = base / "verify" / "regression-corpus.json"
    corpus = read_json(corpus_path, [], "verify/regression-corpus.json") if corpus_path.is_file() else None

    validate_schema(contract, "fix-contract.schema.json", "fix-contract", errors)
    validate_schema(matrix, "impact-matrix.schema.json", "impact-matrix", errors)
    if corpus is not None:
        validate_schema(corpus, "regression-corpus.schema.json", "regression-corpus", errors)
    else:
        warnings.append("未提供 verify/regression-corpus.json，L3 语料差分将无法通过")

    require_suite = bool(getattr(args, "require_suite", False))
    cases = suite_cases(base, errors if require_suite else [], required=require_suite)
    case_ids = set(cases)
    if not require_suite and not cases:
        warnings.append("verify-suite.json 尚未生成；用例映射将在阶段 4 用 --require-suite 校验")

    required_pairs: Set[Tuple[str, str]] = set()
    branches = []
    if isinstance(contract, dict):
        branches = [item for item in contract.get("changed_branches") or []
                    if isinstance(item, dict)]
        seen = set()
        for branch in branches:
            branch_id = str(branch.get("id") or "")
            if branch_id in seen:
                errors.append(f"fix-contract 分支 id 重复：{branch_id}")
            seen.add(branch_id)
            positives = [str(x) for x in branch.get("positive_cases") or []]
            negatives = [str(x) for x in branch.get("negative_cases") or []]
            if not positives:
                errors.append(f"分支 {branch_id} 缺少 positive_cases")
            if not negatives:
                errors.append(f"分支 {branch_id} 缺少 negative_cases")
            if require_suite:
                for case_id in positives + negatives:
                    if case_id not in case_ids:
                        errors.append(f"分支 {branch_id} 引用的用例不存在：{case_id}")
            if not branch.get("invariant"):
                warnings.append(f"分支 {branch_id} 未声明守恒/不变量")
            input_classes = [item for item in branch.get("input_classes") or []
                             if isinstance(item, dict)]
            if not input_classes:
                errors.append(f"分支 {branch_id} 缺少 input_classes")
            seen_inputs = set()
            for input_class in input_classes:
                input_id = str(input_class.get("id") or "")
                if not input_id:
                    errors.append(f"分支 {branch_id} 存在未声明 id 的 input_class")
                    continue
                if input_id in seen_inputs:
                    errors.append(f"分支 {branch_id} input_class id 重复：{input_id}")
                seen_inputs.add(input_id)
                required_pairs.add((branch_id, input_id))
        backport = contract.get("backport")
        if isinstance(backport, dict) and backport.get("source") \
                and backport.get("local_reverified") is not True:
            errors.append("backport 修复必须提供 local_reverified=true")

        mapped = set()
        for branch in branches:
            mapped.update(str(x) for x in branch.get("positive_cases") or [])
            mapped.update(str(x) for x in branch.get("negative_cases") or [])
        # 目标用例必须来自某个变更分支；全局回归/边界用例允许独立存在
        if require_suite:
            unmapped_fix = sorted(
                case_id for case_id, case in cases.items()
                if case.get("required") is True and str(case.get("category")) == "fix"
                and case_id not in mapped)
            if unmapped_fix:
                errors.append(f"必选 fix 用例未映射到任何变更分支：{unmapped_fix}")
            unmapped_other = sorted(
                case_id for case_id, case in cases.items()
                if case.get("required") is True and str(case.get("category")) != "fix"
                and case_id not in mapped)
            if unmapped_other:
                warnings.append(f"以下必选回归/边界用例未映射到具体分支（全局不变量）：{unmapped_other}")

    if isinstance(matrix, dict):
        matrix_cases = [item for item in matrix.get("cases") or [] if isinstance(item, dict)]
        dimensions = matrix.get("dimensions") or {}
        seen_cases = set()
        matrix_pairs: Set[Tuple[str, str]] = set()
        for item in matrix_cases:
            case_key = str(item.get("case_id") or "")
            if case_key in seen_cases:
                errors.append(f"impact-matrix case_id 重复：{case_key}")
            seen_cases.add(case_key)
            verify_id = str(item.get("verify_id") or "")
            if require_suite and verify_id and verify_id not in case_ids:
                errors.append(f"impact-matrix 用例 {case_key} 引用了不存在的 verify_id：{verify_id}")
            branch_id = str(item.get("branch_id") or "")
            input_id = str(item.get("input_class") or "")
            is_global = bool(item.get("global"))
            if branch_id or input_id:
                if not branch_id or not input_id:
                    errors.append(
                        f"impact-matrix 用例 {case_key} 必须同时标注 branch_id 与 input_class")
                else:
                    pair = (branch_id, input_id)
                    if pair not in required_pairs:
                        errors.append(
                            f"impact-matrix 用例 {case_key} 的分支/输入类未在 fix-contract 中声明：{branch_id}/{input_id}")
                    matrix_pairs.add(pair)
                    if require_suite and verify_id in cases \
                            and cases[verify_id].get("required") is not True:
                        errors.append(
                            f"impact-matrix 用例 {case_key} 的分支输入类用例必须 required=true：{verify_id}")
            elif not is_global:
                warnings.append(
                    f"impact-matrix 用例 {case_key} 未标注分支/输入类，按全局用例处理")
            combo = item.get("combo")
            if isinstance(combo, dict) and isinstance(dimensions, dict):
                for key, value in combo.items():
                    allowed_values = dimensions.get(key)
                    if not isinstance(allowed_values, list):
                        errors.append(f"impact-matrix 用例 {case_key} 的维度 {key} 未在 dimensions 中定义")
                    elif str(value) not in {str(v) for v in allowed_values}:
                        errors.append(f"impact-matrix 用例 {case_key} 的维度 {key}={value} 不在 dimensions 取值中")
        missing_pairs = sorted(required_pairs - matrix_pairs)
        if missing_pairs:
            errors.append(
                f"以下分支输入类缺少 impact-matrix 用例：{missing_pairs}")
        coverage = matrix.get("coverage") or {}
        try:
            required = int(coverage.get("required", 0))
            covered = int(coverage.get("covered", 0))
        except (TypeError, ValueError):
            errors.append("impact-matrix.coverage required/covered 必须是整数")
        else:
            if required <= 0:
                errors.append("impact-matrix.coverage.required 必须大于 0")
            if covered < required:
                errors.append(f"impact-matrix 覆盖不足：{covered}/{required}")
            if covered != len(matrix_cases):
                errors.append(f"impact-matrix.coverage.covered={covered} 与 cases 数量 {len(matrix_cases)} 不一致")
            if required > len(matrix_cases):
                errors.append(f"impact-matrix.coverage.required={required} 超过 cases 数量 {len(matrix_cases)}")
            if required_pairs and required < len(required_pairs):
                errors.append(
                    f"impact-matrix.coverage.required={required} 小于分支输入类数量 {len(required_pairs)}")

    if isinstance(corpus, dict):
        items = [item for item in corpus.get("items") or [] if isinstance(item, dict)]
        minimum = int(corpus.get("min_items") or 1)
        if len(items) < minimum:
            errors.append(f"regression-corpus 仅 {len(items)} 条，低于 min_items={minimum}")
        if len(items) < 3:
            warnings.append("语料少于 3 条，建议补充真实样本以覆盖批次/边界")

    result = {
        "schema_version": "1.0",
        "bug_id": args.bug_id,
        "checked_at": now_iso(),
        "ok": not errors,
        "branch_count": len(branches),
        "verify_case_count": len(case_ids),
        "corpus_present": corpus is not None,
        "issues": errors,
        "warnings": warnings,
    }
    write_json(base / "solution" / "fic-check.json", result)
    payload.update(result)
    payload["status"] = "OK" if not errors else "FAIL"
    payload["code"] = None if not errors else "ERR_FIC_INCOMPLETE"
    return payload, EXIT_OK if not errors else EXIT_FAIL


def _canonical_json(raw: bytes) -> Optional[str]:
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeError):
        return None
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _normalize_text(raw: bytes) -> str:
    text = raw.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
    return "\n".join(line.rstrip() for line in text.splitlines()).strip()


def normalize_snapshot(path: Path, comparator: str = "auto") -> str:
    """通用快照规范化：json / text / binary，其它类型按字节哈希。"""
    raw = path.read_bytes()
    mode = (comparator or "auto").strip().lower()
    if mode in ("binary", "bytes", "sha256", "hash"):
        return "sha256:" + hashlib.sha256(raw).hexdigest()
    if mode == "json":
        canonical = _canonical_json(raw)
        return canonical if canonical is not None else _normalize_text(raw)
    if mode in ("text", "text-diff", "normalized-diff", "normalized", "log"):
        return _normalize_text(raw)
    # auto：按内容而不是业务类型判断
    if b"\x00" in raw or path.suffix.lower() in (
            ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".pdf",
            ".zip", ".gz", ".tar", ".jar", ".xlsx", ".docx", ".pptx"):
        return "sha256:" + hashlib.sha256(raw).hexdigest()
    if path.suffix.lower() == ".json":
        canonical = _canonical_json(raw)
        if canonical is not None:
            return canonical
    try:
        raw.decode("utf-8")
    except UnicodeDecodeError:
        return "sha256:" + hashlib.sha256(raw).hexdigest()
    return _normalize_text(raw)


def find_snapshot(directory: Path, item: Dict[str, Any], side: str) -> Optional[Path]:
    explicit = item.get(side)
    if isinstance(explicit, str) and explicit.strip():
        candidate = directory / explicit
        if candidate.is_file():
            return candidate
    item_id = str(item.get("id"))
    for suffix in SNAPSHOT_SUFFIXES:
        candidate = directory / f"{item_id}{suffix}"
        if candidate.is_file():
            return candidate
    return None


def cmd_delta(args: Any) -> Tuple[Dict[str, Any], int]:
    payload = envelope("delta", None)
    errors: List[str] = []
    baseline = Path(args.baseline).expanduser().resolve()
    after = Path(args.after).expanduser().resolve()
    corpus = read_json(Path(args.corpus).expanduser(), errors, "regression-corpus")
    if not baseline.is_dir():
        errors.append(f"baseline 不是目录：{baseline}")
    if not after.is_dir():
        errors.append(f"after 不是目录：{after}")
    if errors:
        payload["errors"] = errors
        payload["code"] = "ERR_FIC_DELTA_INPUT"
        return payload, EXIT_BLOCKED
    if not isinstance(corpus, dict):
        payload["errors"] = errors or ["regression-corpus 必须是对象"]
        payload["code"] = "ERR_FIC_DELTA_INPUT"
        return payload, EXIT_BLOCKED

    allowed = {str(item) for item in corpus.get("allowed_deltas") or []}
    default_comparator = str(corpus.get("comparator") or "auto")
    deltas: List[Dict[str, Any]] = []
    for item in corpus.get("items") or []:
        if not isinstance(item, dict):
            continue
        item_id = str(item.get("id"))
        item_allowed = item_id in allowed or item.get("allowed_delta") is True
        baseline_file = find_snapshot(baseline, item, "baseline")
        after_file = find_snapshot(after, item, "after")
        if baseline_file is None or after_file is None:
            missing = []
            if baseline_file is None:
                missing.append("baseline")
            if after_file is None:
                missing.append("after")
            deltas.append({
                "item": item_id,
                "type": "expected" if item_allowed else "missing",
                "detail": f"缺少快照：{', '.join(missing)}",
            })
            continue
        comparator = str(item.get("comparator") or default_comparator)
        before = normalize_snapshot(baseline_file, comparator)
        changed = normalize_snapshot(after_file, comparator)
        if before == changed:
            continue
        deltas.append({
            "item": item_id,
            "type": "expected" if item_allowed else "unexpected",
            "detail": f"{baseline_file.name} → {after_file.name} 内容发生变化",
        })

    unexpected = [item for item in deltas if item["type"] in ("unexpected", "missing")]
    gate = "FAIL" if unexpected else "PASS"
    report = {
        "schema_version": "1.0",
        "baseline": str(baseline),
        "after": str(after),
        "corpus_id": corpus.get("corpus_id"),
        "comparator": corpus.get("comparator"),
        "checked_at": now_iso(),
        "summary": {"total": len(corpus.get("items") or []),
                    "changed": len(deltas), "unexpected": len(unexpected)},
        "deltas": deltas,
        "gate": gate,
    }
    out = Path(args.out).expanduser()
    write_json(out, report)
    payload.update({"status": "OK" if gate == "PASS" else "FAIL", "gate": gate,
                    "report": str(out), "summary": report["summary"],
                    "unexpected": unexpected})
    payload["code"] = None if gate == "PASS" else "ERR_FIC_UNEXPECTED_DELTA"
    return payload, EXIT_OK if gate == "PASS" else EXIT_FAIL


def cmd_coverage(args: Any, base: Path) -> Tuple[Dict[str, Any], int]:
    payload = envelope("coverage", args.bug_id)
    errors: List[str] = []
    warnings: List[str] = []
    contract = read_json(base / "solution" / "fix-contract.json", errors, "solution/fix-contract.json")
    matrix = read_json(base / "solution" / "impact-matrix.json", errors, "solution/impact-matrix.json")
    cases = suite_cases(base, errors)
    corpus_path = base / "verify" / "regression-corpus.json"
    corpus = read_json(corpus_path, [], "verify/regression-corpus.json") if corpus_path.is_file() else None
    delta = read_json(base / "verify" / "delta-report.json", [], "verify/delta-report.json")
    oracle = read_json(base / "verify" / "oracle.json", [], "verify/oracle.json")
    if isinstance(oracle, dict):
        validate_schema(oracle, "oracle.schema.json", "oracle", errors)

    layers: Dict[str, Dict[str, Any]] = {}

    statuses = load_run_results(base, errors)
    required_cases = [case for case in cases.values() if case.get("required") is True]
    fix_cases = [case for case in required_cases if str(case.get("category")) == "fix"]
    fix_ids = sorted(str(case.get("id")) for case in fix_cases)
    missing_fix = [case_id for case_id in fix_ids if case_id not in statuses]
    failed_fix = [case_id for case_id in fix_ids if statuses.get(case_id) not in (None, "PASS")]
    l1_ok = bool(fix_cases) and all(
        bool(case.get("baseline_evidence") or case.get("oracle")) for case in fix_cases) \
        and not missing_fix and not failed_fix
    if not fix_cases:
        l1_reason = "缺少必选 fix 用例"
    elif missing_fix:
        l1_reason = f"目标用例未执行：{missing_fix}"
    elif failed_fix:
        l1_reason = f"目标用例未通过：{failed_fix}"
    elif not all(bool(case.get("baseline_evidence") or case.get("oracle")) for case in fix_cases):
        l1_reason = "缺少 baseline_evidence/oracle"
    else:
        l1_reason = ""
    layers["L1_target"] = {
        "status": "PASS" if l1_ok else "FAIL",
        "evidence": fix_ids,
        "reason": l1_reason,
    }

    negatives: List[str] = []
    input_pairs: Set[Tuple[str, str]] = set()
    if isinstance(contract, dict):
        for branch in contract.get("changed_branches") or []:
            if isinstance(branch, dict):
                negatives.extend(str(x) for x in branch.get("negative_cases") or [])
                branch_id = str(branch.get("id") or "")
                for input_class in branch.get("input_classes") or []:
                    if isinstance(input_class, dict) and input_class.get("id"):
                        input_pairs.add((branch_id, str(input_class["id"])))
    matrix_case_by_pair: Dict[Tuple[str, str], str] = {}
    if isinstance(matrix, dict):
        for item in matrix.get("cases") or []:
            if not isinstance(item, dict):
                continue
            branch_id = str(item.get("branch_id") or "")
            input_id = str(item.get("input_class") or "")
            if branch_id and input_id:
                matrix_case_by_pair[(branch_id, input_id)] = str(item.get("verify_id") or "")
    missing_input_cases = sorted(input_pairs - set(matrix_case_by_pair))
    optional_input_cases = sorted(
        (pair, case_id) for pair, case_id in matrix_case_by_pair.items()
        if pair in input_pairs and case_id in cases
        and cases[case_id].get("required") is not True)
    missing_input_runs = sorted(
        (pair, case_id) for pair, case_id in matrix_case_by_pair.items()
        if pair in input_pairs and case_id not in statuses)
    failed_input_runs = sorted(
        (pair, case_id) for pair, case_id in matrix_case_by_pair.items()
        if pair in input_pairs and case_id in statuses and statuses.get(case_id) != "PASS")
    missing_negative = sorted({case_id for case_id in negatives if case_id not in cases})
    optional_negative = sorted(
        case_id for case_id in negatives
        if case_id in cases and cases[case_id].get("required") is not True)
    missing_run_negative = sorted({case_id for case_id in negatives if case_id not in statuses})
    failed_negative = sorted({case_id for case_id in negatives
                              if statuses.get(case_id) not in (None, "PASS")})
    l2_ok = bool(negatives) and bool(input_pairs) and not missing_input_cases \
        and not optional_input_cases and not missing_input_runs and not failed_input_runs \
        and not missing_negative and not optional_negative \
        and not missing_run_negative and not failed_negative
    if not input_pairs:
        reason = "变更分支未声明 input_classes"
    elif missing_input_cases:
        reason = f"分支输入类缺少 impact-matrix 用例：{missing_input_cases}"
    elif optional_input_cases:
        reason = f"分支输入类用例必须 required=true：{optional_input_cases}"
    elif missing_input_runs:
        reason = f"分支输入类用例未执行：{missing_input_runs}"
    elif failed_input_runs:
        reason = f"分支输入类用例未通过：{failed_input_runs}"
    elif missing_negative:
        reason = f"反向用例不存在：{missing_negative}"
    elif optional_negative:
        reason = f"反向用例必须 required=true：{optional_negative}"
    elif missing_run_negative:
        reason = f"反向用例未执行：{missing_run_negative}"
    elif failed_negative:
        reason = f"反向用例未通过：{failed_negative}"
    else:
        reason = "" if l2_ok else "没有为变更分支声明 negative_cases"
    layers["L2_invariant"] = {
        "status": "PASS" if l2_ok else "FAIL",
        "evidence": sorted(set(negatives)),
        "reason": reason,
    }

    delta_ok = isinstance(delta, dict) and delta.get("gate") == "PASS"
    l3_ok = corpus is not None and delta_ok
    layers["L3_corpus"] = {
        "status": "PASS" if l3_ok else "FAIL",
        "evidence": ["verify/regression-corpus.json", "verify/delta-report.json"]
        if corpus is not None and delta is not None else [],
        "reason": "" if l3_ok else
                  ("缺少 regression-corpus" if corpus is None
                   else "delta-report 缺失或 gate != PASS"),
    }

    oracle_ok = isinstance(oracle, dict) and str(oracle.get("status", "")).upper() == "PASS"
    evidence_paths = oracle.get("evidence") if isinstance(oracle, dict) else None
    if isinstance(evidence_paths, str):
        evidence_paths = [evidence_paths]
    resolved = []
    if oracle_ok and isinstance(evidence_paths, list):
        for item in evidence_paths:
            candidate = Path(str(item))
            if not candidate.is_absolute():
                candidate = base / candidate
            resolved.append({"path": str(item), "exists": candidate.exists()})
        oracle_ok = all(entry["exists"] for entry in resolved) if resolved else False
    elif oracle_ok:
        oracle_ok = False
    layers["L4_observable"] = {
        "status": "PASS" if oracle_ok else "FAIL",
        "evidence": resolved,
        "reason": "" if oracle_ok else "verify/oracle.json 缺失、status!=PASS 或证据路径不存在",
    }

    unverified = [name for name in LAYER_NAMES if layers[name]["status"] != "PASS"]
    gate = "PASS" if not unverified else "FAIL"
    result = {
        "schema_version": "1.0",
        "bug_id": args.bug_id,
        "checked_at": now_iso(),
        "gate": gate,
        "layers": layers,
        "unverified": unverified,
        "issues": errors,
        "warnings": warnings,
    }
    write_json(base / "verify" / "coverage.json", result)
    payload.update(result)
    payload["status"] = "OK" if gate == "PASS" else "FAIL"
    payload["code"] = None if gate == "PASS" else "ERR_FIC_COVERAGE_INCOMPLETE"
    return payload, EXIT_OK if gate == "PASS" else EXIT_FAIL


def cmd_status(args: Any, base: Path) -> Tuple[Dict[str, Any], int]:
    payload = envelope("status", args.bug_id)
    names = ["solution/fix-contract.json", "solution/impact-matrix.md",
             "solution/fic-check.json", "verify/regression-corpus.json",
             "verify/delta-report.json", "verify/oracle.json", "verify/coverage.json"]
    payload["artifacts"] = {name: str(base / name) for name in names if (base / name).is_file()}
    payload["missing"] = [name for name in names if not (base / name).is_file()]
    payload["status"] = "OK"
    return payload, EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--project-root", default=".")
    common.add_argument("--pretty", action="store_true", default=False)

    parser = argparse.ArgumentParser(description="meta-spec-fix-impact")
    sub = parser.add_subparsers(dest="command", required=True)

    validate = sub.add_parser("validate", parents=[common])
    validate.add_argument("--bug-id", required=True)
    validate.add_argument("--require-suite", action="store_true",
                          help="阶段 4 使用：校验 suite 存在且分支↔用例映射完整")

    coverage = sub.add_parser("coverage", parents=[common])
    coverage.add_argument("--bug-id", required=True)

    delta = sub.add_parser("delta", parents=[common])
    delta.add_argument("--baseline", required=True)
    delta.add_argument("--after", required=True)
    delta.add_argument("--corpus", required=True)
    delta.add_argument("--out", required=True)

    status = sub.add_parser("status", parents=[common])
    status.add_argument("--bug-id", required=True)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    started = time.time()
    args = build_parser().parse_args(argv)
    try:
        project_root = Path(args.project_root).expanduser().resolve(strict=True)
    except OSError as exc:
        return _fail_usage(str(exc), args.pretty)
    if args.command == "delta":
        payload, code = cmd_delta(args)
    else:
        base = bug_dir(project_root, args.bug_id)
        if not base.is_dir():
            payload = envelope(args.command, args.bug_id)
            payload.update({"errors": [f"产物目录不存在：{base}"],
                            "code": "ERR_FIC_NO_INPUT", "status": "FAIL"})
            code = EXIT_BLOCKED
        elif args.command == "validate":
            payload, code = cmd_validate(args, base)
        elif args.command == "coverage":
            payload, code = cmd_coverage(args, base)
        else:
            payload, code = cmd_status(args, base)
    payload["duration_ms"] = round((time.time() - started) * 1000)
    return emit(payload, args.pretty, code)


def _fail_usage(message: str, pretty: bool) -> int:
    return emit({"command": None, "status": "FAIL", "code": "ERR_FIC_USAGE",
                 "errors": [message]}, pretty, EXIT_USAGE)


if __name__ == "__main__":
    sys.exit(main())
