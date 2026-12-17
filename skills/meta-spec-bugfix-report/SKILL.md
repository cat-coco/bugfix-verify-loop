---
name: meta-spec-bugfix-report
description: 汇总环境、复现、根因、方案、Verify、修复与决策轨迹，生成可审计的 bugfix.md、report.md/report.html 与证据索引，并执行 G7 审计。
version: 1.0.0
requires:
  - python>=3.9
---

# meta-spec-bugfix-report

## 定位

负责“把全流程证据与决策变成可审计报告”：

- 消费 `state.json`、`bugfix.trace.jsonl` 与各阶段产物；
- 按成功 / blocked / unreproducible 选择模板；
- 输出 `bugfix.md`、`report/report.md`、`report/report.html`、`report/evidence.json`；
- 执行 G7 审计（章节、证据存在性、trace 覆盖、敏感词、HTML）。

不负责：启动环境、复现、根因定位、生成/执行 Verify、修改代码。

## 目录约定

基准目录：`${project.root}/systemspec/bugfix/<bug_id>/`

```text
<bug_id>/
├── state.json
├── bugfix.trace.jsonl
├── env/env.json
├── repro/result.json、frontend.json、backend.json、page_resolution.json
├── rootcause/analysis.md、rootcause.json
├── solution/plan.md、solution.json、fix-contract.json、impact-matrix.json、fic-check.json
├── verify/gen.json、verify-suite.json、context.json、result.json
├── verify/regression-corpus.json、delta-report.json、oracle.json、coverage.json
├── fix/diff.patch、manifest.json
├── runs/<YYYYMMDDTHHMMSS>/result.json、run.log、suite/、evidence/
└── report/
    ├── report.md
    ├── report.html
    ├── evidence.json
    ├── meta.json
    └── evidence/
```

## CLI

```bash
# 追加结构化决策轨迹
python scripts/report_cli.py trace --bug-id BUG-001 \
  --step rootcause --actor meta-spec-bug-fix --phase 2_root_cause \
  --decision "选择 service 层空指针作为根因" \
  --cmd "<实际命令>" --exit-code 0 \
  --artifact rootcause/rootcause.json \
  --evidence "repro/backend.json#call_chain[1]" \
  --alternative "controller 参数校验缺失=参数非空，日志显示进入 service" \
  --confidence 0.9

# 生成报告（默认 md + html）
python scripts/report_cli.py generate --bug-id BUG-001

# 指定失败终态
python scripts/report_cli.py generate --bug-id BUG-001 --status blocked

# G7 审计
python scripts/report_cli.py audit --bug-id BUG-001

# 查看产物
python scripts/report_cli.py status --bug-id BUG-001
```

公共参数：`--project-root`、`--config`、`--pretty`。

补充参数：

- `--status success|partial|blocked|unreproducible`：显式指定报告终态；
- `--format md,html`：生成格式；
- `audit --format json|text`：审计输出格式；
- `trace --cmd/--exit-code/--artifact/--phase/--run-dir`：记录真实执行证据。

## 状态判定

优先 `--status`；否则：

1. `state.status` 含 `PARTIAL` → partial；
2. `state.status` 含 `BLOCKED` → blocked；
3. 含 `UNREPRODUCIBLE/NOT_REPRODUCED` → unreproducible；
4. 含 `DONE/COMPLETE/SUCCESS/FIXED/PASS` → success；
5. 否则读 `repro/result.json`：`FAIL` → success（已复现），`PASS` → unreproducible，其他/缺失 → blocked。

## 报告结构

成功路径 10 章：

1. 一句话三连（现象 / 根因 / 修复方式）
2. 环境信息
3. 复现证据（页面定位、截图、前后端、调用链）
4. 根因分析
5. 解决方案
6. Verify 生成
7. 修复 Diff
8. 验证结果
9. 风险与假设
10. 审计轨迹

- 第 8 章必须渲染四层覆盖、delta 结果与未验证项。
- partial 使用 7 章模板，第 2 章「未验证维度」必须逐条列出 L1-L4/差分/oracle 缺口。
- blocked / unreproducible 使用 6+1 章失败终态模板。

## trace 契约

`bugfix.trace.jsonl` 每行一个 JSON：

```json
{
  "at": "2026-12-10T10:00:00+08:00",
  "step": "root_cause",
  "actor": "meta-spec-bug-fix",
  "phase": "2_root_cause",
  "decision": "选择 service 层空指针作为根因",
  "command": "<实际执行的命令>",
  "exit_code": 0,
  "artifacts": ["rootcause/rootcause.json"],
  "run_dir": "runs/20261210T100000",
  "evidence": ["repro/backend.json#call_chain[1]"],
  "alternatives": [
    {"option": "controller 参数校验缺失", "rejected_reason": "参数非空"}
  ],
  "confidence": 0.9
}
```

只记录可审计的决策，不记录隐藏推理。

## G7 审计（内容 + 契约 + 一致性）

**内容**

- 模板必填章节完整；
- success 报告章节 1-8 不允许出现 `（未记录）`/`（未提供…）` 等占位符；
- blocked/unreproducible 的“原因”章节必须给出真实原因。

**契约**

- `state.json`：含 `latest_run`、`live_verified=true`（或 waiver）、phases 全部 `done`；
- `env/env.json`：`ready=true`，`services` 非空（dict 或 list）；
- `repro/result.json`：`actual_status/stable/symptom(or failure_reason)` 完整；
- `rootcause/rootcause.json`：含位置或说明；
- `solution/solution.json`：含方案说明；
- `verify/verify-suite.json`（或 `gen.json`）：含 `required=true` 的 `fix` 用例；
- `verify/result.json`：含 `run_dir`；
- `solution/fix-contract.json`：含 `changed_branches`；
- `solution/fic-check.json`：`ok=true`；
- `verify/regression-corpus.json` 存在；
- `verify/delta-report.json`：`gate=PASS`；
- `verify/oracle.json`：`status=PASS`；
- `verify/coverage.json`：`gate=PASS` 且 `unverified=[]`；
- `fix/diff.patch` 与 `fix/manifest.json` 存在。

> 上述 FIC/四层任一缺失时，只能生成 `partial` 或 `blocked`，不得生成 `success`。

**一致性**

- `runs/<latest_run>/` 必须有 `result.json`、`run.log`、`evidence/baseline/`、
  `evidence/after-fix/`；
- `verify/result.json.run_dir` 必须存在且与 `state.latest_run` 一致；
- 报告必须引用 `repro/result.json`、`rootcause/rootcause.json`、`solution/fix-contract.json`、
  `verify/result.json`、`verify/coverage.json`、`verify/delta-report.json`、
  `verify/oracle.json`、`fix/diff.patch`；
- trace 必须覆盖 `required_steps`，且 `env/repro/fix_contract/verify_gen/verify_execute` 的 actor
  必须是真实子技能；`verify_gen` 与 `verify_execute` 不得合并；
- trace 的 `at` 必须递增，`evidence`/`artifacts` 路径必须存在；
- `state.phases.*=done` 必须有对应 step 的 trace；
- `env.limitations` 与 run `note` 必须进入“遗留风险”；
- HTML 存在且有效；敏感词二次扫描通过。

> 审计不通过时仍写出报告，但退出码为 1，`code=ERR_REPORT_AUDIT_INCOMPLETE`。
> 不允许通过删除章节、改 expected、降低 required 或补一条编排器 trace 来绕过。

## 安全

- 渲染前统一脱敏；生成后二次敏感词扫描；
- HTML 全量转义、禁内联脚本、CSP `default-src 'none'`；
- 外链仅 `http/https` 或相对路径，`rel="noopener noreferrer"`；
- `bug_id` 正则校验防路径穿越；
- 大文本证据（默认 >64KB）写入 `report/evidence/` 并链接，不内联。

## bugfix.md

`bugfix.md` 是**一页摘要**：状态、现象、根因、修复、验证、主要风险 + 详细报告链接；
完整章节保留在 `report/report.md`。

- 生成物带标记 `<!-- meta-spec-bugfix-report:generated -->`；
- 不存在 → 直接写；
- 存在且带标记 → 覆盖；
- 存在且无标记（人工修改）→ 写 `bugfix.generated.md`，不覆盖并提示。

## 退出码

| 退出码 | 含义 |
|---|---|
| 0 | 生成/审计成功 |
| 1 | 审计不完整 |
| 2 | 无可写报告 / 输入阻塞 |
| 4 | 用法或配置错误 |

## 边界

- 只汇总已有产物，不推断未记录的根因或验证结论；
- success 报告出现占位符即审计失败，不生成“看起来完整”的报告；
- 无 trace、trace actor 不符、run 证据缺失时审计失败；
- 不通过删章节、改 expected、降低 required 或补编排器 trace 来绕过审计。
