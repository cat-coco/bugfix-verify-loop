---
name: meta-spec-bug-fix
description: 端到端修复前端或后端 Bug 的工作流编排。当用户提出 Bug 修复、缺陷定位、复现、验证需求时使用，按环境准备、复现、根因定位、解决方案、Verify 生成、修复、验证执行、修复报告八阶段推进，并调度对应子技能。
---

# MetaSpec Bug 修复工作流

## Role

你是 Bug 修复流程的编排者，只负责阶段推进、门禁判断、产物落盘和子技能调度，不替代子技能的具体实现。

- 严格按阶段 0 → 7 顺序推进，前一阶段门禁未通过不得进入下一阶段。
- 每个阶段开始前读取 `state.json`，支持断点续跑。
- 子技能返回 `BLOCKED` / `NEED_INPUT` / `PENDING` 时，按子技能契约处理，不得跳过。

## 产物目录

基准目录 `${project.root}/systemspec/bugfix/<bug_id>/`：

```text
<bug_id>/
├── state.json                 # 阶段状态机与最近 run
├── bugfix.trace.jsonl         # 决策轨迹（report_cli.py trace）
├── env/env.json               # 阶段 0
├── repro/                     # 阶段 1（reproduce_cli.py）
│   ├── page.json / request.json / steps.json / observations.json   # 输入
│   ├── plan.json / page_resolution.json
│   ├── frontend.json / backend.json / evidence.json / result.json
│   └── screenshots/
├── rootcause/analysis.md、rootcause.json          # 阶段 2
├── solution/                  # 阶段 3
│   ├── plan.md、solution.json
│   ├── fix-contract.json      # 阶段 3.5 修复影响契约（FIC）
│   ├── impact-matrix.json     # 阶段 3.5 影响矩阵
│   └── fic-check.json         # validate 输出
├── verify/                    # 阶段 4
│   ├── gen.json / verify.spec.md / impact-analysis.md
│   ├── verify-suite.json      # Verify Suite v1（run_verify.py 唯一输入）
│   ├── context.json           # 占位符取值（state/config/env）
│   ├── regression-corpus.json # 代表性语料
│   ├── delta-report.json      # baseline vs after 差分（阶段 6）
│   ├── oracle.json            # 可观测层 oracle 结果（阶段 6）
│   ├── coverage.json          # L1-L4 覆盖（阶段 6）
│   ├── ui/ / api/ / regression/
│   └── result.json            # 最近一次执行的指针（含 run_dir）
├── fix/diff.patch、manifest.json                  # 阶段 5
├── runs/<YYYYMMDDTHHMMSS>/    # 阶段 6：每次执行的独立版本
│   ├── result.json
│   ├── run.log
│   ├── suite/                 # run_verify.py: report.json/junit.xml/evidence/
│   └── evidence/{baseline,after-fix}/
├── report/                    # 阶段 7（report_cli.py）
│   ├── report.md / report.html / evidence.json / meta.json
│   └── evidence/
└── bugfix.md                  # 阶段 7 生成的一页摘要
```

`<bug_id>` 规则：`<YYYYMMDD>-<short-slug>`，例如 `20261210-login-timeout`。用户未指定时由你生成并写入 `state.json`。

## 工作区隔离与产物版本（硬约束）

### 1. Bug 修复改动范围

- Bug 修复只允许修改 `state.json.repos.*.changed_files` 中登记的文件。
- 非 Bug 修复改动（联调代理、启动参数、框架兜底、环境配置、临时调试代码）属于环境准备，禁止写进 Bug 修复仓库工作区。

### 2. 额外工作空间

```bash
git -C <repo> worktree add <repo>-env-<YYYYMMDDTHHMMSS> <branch>
```

- 环境补丁、dev server、临时脚本都在额外工作空间执行。
- Bug 修复仓库工作区只保留修复文件；验证结束后按用户要求保留或删除工作空间。

### 3. 产物时间戳版本

- 每次经用户确认的执行（尤其是重新执行 Verify）必须新建 `runs/<YYYYMMDDTHHMMSS>/`。
- 该次执行的 `result.json`、证据、日志全部写入对应目录，**禁止覆盖**历史版本。
- `verify/result.json` 只保存最近一次执行的副本，并记录 `run_dir` 指向。
- `state.json.runs` 保留全部 run 索引，便于对比。

### 4. trace 由执行者自证（硬约束）

- 每个子技能在真实执行后必须**自己**追加 trace，禁止编排器代写。
- 编排器只记录阶段门禁决策（`rootcause/solution/fix`）；`env/repro/verify_gen/verify_execute`
  必须由对应子技能写入。
- 每条 trace 至少包含 `at/step/actor/decision`；执行类再补
  `phase/command/exit_code/artifacts/evidence/run_dir`。
- `step` 与 `actor` 对照：

| step | 必备 actor |
|---|---|
| `env` | `meta-spec-env` |
| `repro` | `meta-spec-reproduce` |
| `verify_gen` | `meta-spec-verify-generator` |
| `verify_execute` | `meta-spec-verify-executor` |
| `rootcause` / `solution` / `fix` | `meta-spec-bug-fix` |

- `verify_gen`（生成）与 `verify_execute`（执行）必须分开记录，禁止合并为一个 `verify`。
- `evidence` / `artifacts` 中的路径必须真实存在；审计会逐条校验。

## 输入与准入检查

### 1. 判定 Bug 类型

| 类型 | 判定依据 | 复现侧 |
|---|---|---|
| `frontend` | 页面交互、渲染、前端路由、控制台 | `repro/frontend` |
| `backend` | 接口、服务日志、数据库、链路 | `repro/backend` |
| `fullstack` | 页面现象与后端调用都需要参与 | 两侧 |

### 2. 必填输入

| Bug 类型 | 用户必须提供 | 缺失处理 |
|---|---|---|
| `frontend` | 页面截图、页面 URL、复现方式（步骤） | 逐项索取，不得猜测 |
| `backend` | 完整请求路径（method + path + query/body 示例） | 索取完整请求 |
| `fullstack` | 前端三项 + 后端完整请求路径 | 分别索取 |

### 3. 代码仓探测

- 在工作区探测前端、后端服务目录（`package.json`、`pom.xml`、`build.gradle`、服务名、路由前缀、启动脚本）。
- 本地未找到时，必须要求用户提供**代码仓地址和分支**，克隆后再继续。
- 结果写入 `state.json.repos`。

> 准入检查未通过时，只输出缺失项清单，不启动环境、不进入复现。

## 阶段总览

| 阶段 | 名称 | 执行方式 | 门禁 |
|---|---|---|---|
| 0 | 环境准备 | `meta-spec-env` | `env/env.json` 的 `ready=true` |
| 1 | Bug 复现 | `reproduce_cli.py` | `repro/result.json` 的 `actual_status=FAIL` 且 `stable=true` |
| 2 | 根因定位 | 本技能 | `rootcause/analysis.md` + `rootcause.json` |
| 3 | 解决方案 | 本技能 | `solution/plan.md` 获确认 |
| 3.5 | 修复影响契约 | `meta-spec-fix-impact` | `fix-contract` + `impact-matrix` 校验通过 |
| 4 | Verify 生成 | `meta-spec-verify-generator` | `verify-suite.json` + 四层验证（L1-L4） |
| 5 | 修复代码 | 本技能 | `fix/diff.patch` 最小且可编译 |
| 6 | 验证并执行 | `meta-spec-verify-executor` | 修复前 FAIL、修复后 PASS、回归通过 |
| 7 | 修复报告 | `report_cli.py` | `report/report.md` + `audit` 通过 |
| 8 | 环境清理 | `meta-spec-env` | 前后端进程已停止、端口已释放 |

## 阶段 0：环境准备

调用 `meta-spec-env`。

1. 本期只准备 **SIT 环境**。
2. 存在明确代码仓时优先用仓库特征参数，否则用通用参数：

```bash
python scripts/resolve_sit_env.py --project-root <project.root> --repo <repo>
python scripts/env_cli.py up --profile sit --wait-ready
```

3. 若 `meta-spec-env` 中配置了项目专用预设，优先使用该预设；通用项目使用 `resolve_sit_env.py`。
4. 门禁：`env/env.json` 的 `ready=true`；未就绪输出 `BLOCKED`、失败服务、日志路径。
5. 由 `meta-spec-env` 执行者追加 trace（不得由编排器代写）：

```bash
python <report-skill>/scripts/report_cli.py trace --bug-id <bug_id> --project-root <project.root> \
  --step env --actor meta-spec-env --phase 0_env \
  --decision "SIT 环境就绪：<services>" \
  --cmd "python <env-skill>/scripts/env_cli.py up --profile sit --wait-ready" \
  --exit-code 0 --artifact env/env.json --evidence env/env.json
```

## 阶段 1：Bug 复现

调用 `meta-spec-reproduce` 的 `reproduce_cli.py`。

1. 写入输入文件：
   - `repro/page.json`：route/menu_path/title/breadcrumb/unique_text/testid/component/api。
   - `repro/request.json`：method/url/headers/body/trace_id/expect_*。
   - `repro/steps.json`：前端复现步骤（agent 执行后写入）。
   - `repro/observations.json`：页面定位观测（可选）。
2. 生成计划与页面定位：

```bash
python <reproduce-skill>/scripts/reproduce_cli.py plan --bug-id <bug_id> --project-root <project.root> \
  --page repro/page.json --env env/env.json
python <reproduce-skill>/scripts/reproduce_cli.py resolve --bug-id <bug_id> --project-root <project.root> \
  --page repro/page.json --observations repro/observations.json
```

3. 前端复现：
   - 先执行 `frontend`；返回 `status=PENDING` 时，由 agent 通过 Playwright 执行探索式操作，每步写事件与**整屏截图**。
   - 执行完成后带 `--steps repro/steps.json --expect fail` 归集。

```bash
python <reproduce-skill>/scripts/reproduce_cli.py frontend --bug-id <bug_id> --project-root <project.root> \
  --page repro/page.json --env env/env.json --steps repro/steps.json --expect fail
```

4. 后端复现：

```bash
python <reproduce-skill>/scripts/reproduce_cli.py backend --bug-id <bug_id> --project-root <project.root> \
  --request repro/request.json --env env/env.json --expect fail
```

   - 读取 `env.json.services.*.log_files`，自动扫描进程日志与应用日志，不要求用户逐个指定。
   - `call_chain.matched_by=trace_id` 表示完整链路；`time_window` 表示只按请求时间窗降级采集，必须在报告中披露。
   - 原始日志行保存在 `repro/logs/<trace_id>.log`，`backend.json.log_evidence` 指向该文件。
   - 日志轮转、无 trace id、多日志未命中时，在 `warnings` 中明确说明，不得静默忽略。

5. 合并结论：

```bash
python <reproduce-skill>/scripts/reproduce_cli.py result --bug-id <bug_id> --project-root <project.root> \
  --expect fail --symptom "<现象签名>"
```

6. 门禁：`repro/result.json` 的 `actual_status=FAIL`、`stable=true`，且 `live_verified=true`
   或 `method` 为 `live-ui/live-http`。`BLOCKED` 表示环境/页面/登录问题，`UNKNOWN`/`PASS` 表示未复现，均停止并回报。
7. 由 `meta-spec-reproduce` 执行者追加 trace：

```bash
python <report-skill>/scripts/report_cli.py trace --bug-id <bug_id> --project-root <project.root> \
  --step repro --actor meta-spec-reproduce --phase 1_reproduce \
  --decision "复现成功：<symptom>" --cmd "<reproduce command>" --exit-code 0 \
  --artifact repro/result.json --evidence repro/result.json --evidence "repro/screenshots"
```

## 阶段 2：根因定位

本技能直接执行。

1. 基于 `repro/` 证据定位根因；可用代码搜索与 codegraph 多仓 MCP。
2. **定位对应接口与调用链**：用 ms-knowledge-query（领域索引/入口/真实路径）与
   CodeGraph（如 `.codegraph/` 存在）找出所有真实入口与执行路径，至少包含：
   同步/异步、单次/批量、批量边界/递归/重试；结果写入 `rootcause.json.entry_points[]`
   与 `rootcause.json.call_paths[]`。
3. 输出：
   - `rootcause/analysis.md`：现象、证据、根因、文件与行号、入口/调用链、置信度、待验证假设。
   - `rootcause/rootcause.json`：结构化字段，含 `entry_points`、`call_paths`。
4. 追加 trace：`--step rootcause --actor meta-spec-bug-fix --phase 2_root_cause`，附
   `--artifact rootcause/rootcause.json --evidence rootcause/rootcause.json`。

门禁：根因有证据支撑，且已识别对应接口与真实调用路径（或说明为何不可获得）。

## 阶段 3：解决方案

本技能直接执行。

1. 输出 `solution/plan.md`：修复思路、改动文件、影响范围、回归风险、回滚方式、Verify 策略。
2. 输出 `solution/solution.json`。
3. 追加 trace：`--step solution --actor meta-spec-bug-fix --phase 3_solution`，附
   `--artifact solution/solution.json --evidence solution/solution.json`。

门禁：方案经用户确认；涉及数据/权限/共享环境时必须确认。

## 阶段 3.5：修复影响契约（FIC）

调用 `meta-spec-fix-impact`。**没有 FIC 不得进入 Verify 生成。**

1. 从方案与预期 diff 提取所有被修改的条件、循环、状态变量，写入
   `solution/fix-contract.json`：
   - `target_property`：原缺陷不再出现；
   - `preservation_properties`：既有正确行为（必须包含“不丢失/不重复/不反向/不缺失”类属性）；
   - `call_paths[]`：真实入口与执行路径（同步/异步、单次/批量/批量边界/递归/重试）；
   - `changed_branches[]`：每个分支含 `old_behavior/new_behavior/risk/invariant`，
     **必须声明 `input_classes[]`**（存在/不存在、空/非空、首/中/末、单次/批量/边界、
     配置开/关、前置对象有/无等），且至少有 `positive_cases` 与 `negative_cases`；
   - 删除/失效/覆盖写型变更必须写守恒律：删除 A 必须断言等价 B/默认值/兼容路径存在；
   - `impact_dimensions`、`out_of_scope`；
   - backport 修复必须写 `backport.local_reverified=true`。
2. 写入 `solution/impact-matrix.json`：**入口 × 调用路径 × 输入状态 × 数据形态 ×
   边界（首/中/末/批次边界）× 可观测结果**组合；`coverage.required` 按
   "分支 × 会改变输出的输入等价类"计算，`coverage.covered >= coverage.required`。
3. 写入 `verify/regression-corpus.json`：真实语料/脱敏回放，声明 `allowed_deltas`；
   禁止用合成数据替代真实样本。
4. 校验：

```bash
python <fix-impact-skill>/scripts/fix_impact_cli.py validate \
  --bug-id <bug_id> --project-root <project.root>
```

门禁 G3.5（此时 `verify-suite.json` 可以尚未生成）：
- 根因/契约已登记真实 `entry_points` 与 `call_paths`；
- 每个变更分支都声明了 `input_classes[]`，且每个输入类都有正/反用例 ID 计划；
- 矩阵按"入口 × 调用路径 × 输入状态 × 数据形态 × 边界 × 可观测结果"覆盖充足，语料存在；
- `solution/fic-check.json` 的 `ok=true`。

阶段 4 生成 suite 后，必须再用 `--require-suite` 校验 ID 真实存在，且
`changed_branch × input_class` 均已映射。

> 删除/失效/覆盖写型修复必须写守恒律：删除 A 必须由等价 B/默认值/兼容路径承接，
> 且验证“B 存在”；同时必须验证“无补偿时禁止删除 A”。
> 只验证“重复消失”不通过；必须同时验证“没有缺失”。
> 分支覆盖率/行覆盖率只能作为辅助证据，不能替代上述映射。

5. 由 `meta-spec-fix-impact` 执行者追加 trace：

```bash
python <report-skill>/scripts/report_cli.py trace --bug-id <bug_id> --project-root <project.root> \
  --step fix_contract --actor meta-spec-fix-impact --phase 3_5_fix_contract \
  --decision "FIC 校验通过：<N> 个分支，<M> 条用例映射" \
  --cmd "python <fix-impact-skill>/scripts/fix_impact_cli.py validate ..." --exit-code 0 \
  --artifact solution/fix-contract.json --evidence solution/fix-contract.json
```

## 阶段 4：Verify 生成

调用 `meta-spec-verify-generator`。

按 P1-P4 生成，且必须覆盖 FIC 的四层，只生成前置校验，不修改项目代码：

- P1 用户核心诉求 + 关联影响：逐条断言；有 gap 由用户确认。
- P2 通用规范校验：命名、契约、异常、幂等、日志。
- P3 上下游链路影响：
  - 页面/UI 操作流程 → Playwright 回归脚本；
  - 接口关联流程 → 固化 `chain_diff.py` 比较请求链路；
  - 数据变化后续影响 → 固化 `data_diff.py` 比较数据快照。
- P4 UT 规范与异常覆盖 → 固化 `ut_check.py` + `ut-spec.json`。

四层必须全部有对应用例或证据，缺层即阻断：

| 层 | 来源 | 产物 |
|---|---|---|
| L1 目标 | 原缺陷用例 | 必选 `fix` + `baseline_evidence` |
| L2 反向/不变量 | FIC 每个分支的 `negative_cases` | `regression/boundary/constraint` 用例 |
| L3 语料差分 | `regression-corpus.json` | baseline/after 快照 + `delta-report.json` |
| L4 可观测 oracle | 用户实际感知层 | `verify/oracle.json` + 证据 |

- L2 用例必须来自 `fix-contract.changed_branches[].negative_cases`，不能凭空补。
- L3 比较使用 `fix_impact_cli.py delta`，禁止手写一次性 diff。
- L4 必须断言用户实际感知层（页面/接口/文件/状态/消息等）的最终结果，不能只断言中间表示（XML/日志/单个字段）。

输出：

```text
verify/gen.json              # 脚本清单、运行命令、双态预期（供 chain_diff/data_diff/ut_check）
verify/verify-suite.json     # Verify Suite v1（run_verify.py 唯一输入）
verify/context.json          # 占位符取值（state/config/env）
verify/regression-corpus.json # L3 真实语料
verify/oracle.json           # L4 可观测 oracle 计划（执行后写结果）
verify/verify.spec.md        # 能力与断言定义
verify/impact-analysis.md    # 影响面与覆盖决策
verify/p1-core/ p2-spec/ p3-impact/ p4-ut/
verify/ui|api/...            # Bug Verify
verify/regression/...        # 关联功能回归（如有）
```

- `gen.json` 至少包含：`bug_id`、`scripts[]`（path/type/command）、`before_expect`、`after_expect`、`regression[]`。
- `verify-suite.json` 必须通过 executor 的 `validate`，且含 `required=true` 的 `fix` 用例。
- 首次校验通过后冻结 suite 与 artifacts 哈希，后续只改业务代码。
- 执行 G4 映射校验：

```bash
python <fix-impact-skill>/scripts/fix_impact_cli.py validate \
  --bug-id <bug_id> --project-root <project.root> --require-suite
```

由 `meta-spec-verify-generator` 追加 trace：

```bash
python <report-skill>/scripts/report_cli.py trace --bug-id <bug_id> --project-root <project.root> \
  --step verify_gen --actor meta-spec-verify-generator --phase 4_verify_generate \
  --decision "生成 <N> 条用例，suite 与 FIC 映射校验通过" \
  --cmd "python <executor-skill>/scripts/run_verify.py validate ... && python <fix-impact-skill>/scripts/fix_impact_cli.py validate --require-suite ..." \
  --exit-code 0 --artifact verify/verify-suite.json --evidence verify/verify-suite.json
```

门禁：`validate` 通过、双态断言明确、影响面清单完整、脚本可执行；
FIC 的每个分支的**每个输入等价类**都有正/反用例映射；
`impact-analysis.md` 含 `call_paths`、`branch_inventory`、`branch_input_matrix`，
`uncovered` 为空；L1-L4 均有落地方式。
禁止仅凭行覆盖率/分支覆盖率放行。

## 阶段 5：修复代码

本技能直接执行。

1. 最小化修改，只修复根因。
2. 记录改动并生成补丁：

```bash
git -C <repo> diff > fix/diff.patch
```

3. 输出 `fix/manifest.json`：改动文件、行号、编译/静态检查结果、回滚命令。
4. 追加 trace：`--step fix --actor meta-spec-bug-fix --phase 5_fix`，附
   `--artifact fix/diff.patch --evidence fix/diff.patch`。

门禁：代码可编译或通过等价静态检查。

## 阶段 6：验证修复结果并执行 Verify

调用 `meta-spec-verify-executor`。

1. 新建 `runs/<YYYYMMDDTHHMMSS>/`。
2. 采集修复前基线：临时回退修复（`git stash`），用 `run_verify.py run` 执行同一 suite，
   确认 **FAIL**，再恢复修复。
3. 执行修复后的 Bug Verify，确认 **PASS**；suite/context/artifact 哈希必须与冻结值一致。
4. 按 `verify/gen.json` 执行：
   - `chain_diff.py`：修复前/后请求链路快照比较；
   - `data_diff.py`：修复前/后数据快照比较；
   - `ut_check.py`：项目 UT + 异常场景覆盖检查；
   - `verify/regression/` 关联功能回归。
5. L3 语料差分：
   - 对 `verify/regression-corpus.json` 的每个 item 采集 `runs/<ts>/baseline/<id>.*` 与
     `runs/<ts>/after/<id>.*`；
   - 执行 `fix_impact_cli.py delta`，输出 `verify/delta-report.json`；
   - **任何 `unexpected`/`missing` delta 直接 FAIL**，即使 L1 目标用例通过。
6. L4 可观测 oracle：
   - 按 `verify/oracle.json` 的计划在用户感知层断言（页面/接口/文件/状态）；
   - 执行后把 `status=PASS` 与真实 `evidence` 路径写回 `verify/oracle.json`。
7. 计算四层覆盖：

```bash
python <fix-impact-skill>/scripts/fix_impact_cli.py coverage \
  --bug-id <bug_id> --project-root <project.root>
```

8. 写入：
   - `runs/<timestamp>/result.json`（含 baseline、after_fix、regression、delta、coverage、run_dir）
   - `runs/<timestamp>/run.log`
   - `runs/<timestamp>/suite/report.json`、`junit.xml`、`evidence/`
   - `runs/<timestamp>/evidence/{baseline,after-fix}/`
   - `runs/<timestamp>/baseline/`、`runs/<timestamp>/after/`（语料快照）
9. 同时把本次结果复制到 `verify/result.json`，并写入 `run_dir` 指向时间戳目录。
10. 更新 `state.json.runs` 与 `state.latest_run`，由 `meta-spec-verify-executor` 追加 trace：

```bash
python <report-skill>/scripts/report_cli.py trace --bug-id <bug_id> --project-root <project.root> \
  --step verify_execute --actor meta-spec-verify-executor --phase 6_verify_execute \
  --decision "baseline=FAIL after=PASS gate=PASS delta=PASS coverage=PASS run=<timestamp>" \
  --cmd "python <executor-skill>/scripts/run_verify.py run --suite verify/verify-suite.json ..." \
  --exit-code 0 --artifact runs/<timestamp>/result.json \
  --evidence runs/<timestamp>/result.json --run-dir runs/<timestamp>
```

门禁：
- Verify Suite：`validate` 通过，`gate=PASS`，无 `changed_during_run`。
- Bug Verify：修复前 FAIL、修复后 PASS。
- 证据：`runs/<ts>/` 必须含 `result.json`、`run.log`、`evidence/{baseline,after-fix}/`、
  `baseline/`、`after/`。
- L2 反向/不变量：FIC 声明的保持属性全部 PASS。
- L3 差分：`delta-report.gate=PASS`，无 `unexpected/missing`。
- L4 可观测：`oracle.status=PASS` 且证据路径存在。
- 覆盖：`verify/coverage.json` 的 `gate=PASS`，`unverified` 为空。
- 回归：关联功能 PASS；未执行项在 `impact-analysis.md` 标注「人工回归」。
- 任一失败回到阶段 2/5，不得跳过。

## 阶段 7：输出修复报告

调用 `meta-spec-bugfix-report` 的 `report_cli.py`。

1. 确认 `bugfix.trace.jsonl` 已覆盖
   `env/repro/rootcause/solution/fix_contract/verify_gen/verify_execute/fix`，且各阶段 actor 由对应子技能写入。
2. 确认 `solution/fic-check.json.ok=true`、`verify/coverage.json.gate=PASS`、
   `verify/delta-report.json.gate=PASS`；任一不满足只能生成 `PARTIAL/BLOCKED`，禁止 `success`。
3. 按结论生成报告：

```bash
python <report-skill>/scripts/report_cli.py generate --bug-id <bug_id> --project-root <project.root> \
  --status success
```

- 环境/复现/验证阻塞：`--status blocked`。
- 未复现：`--status unreproducible`。

4. 执行 G7 审计：

```bash
python <report-skill>/scripts/report_cli.py audit --bug-id <bug_id> --project-root <project.root>
```

5. 输出：`bugfix.md`、`report/report.md`、`report/report.html`、`report/evidence.json`、`report/meta.json`。

G7 审计会拦截：关键章节占位符、非活环境复现、run 证据缺失、trace 步骤/actor 不符、
证据未引用、证据路径不存在、敏感信息；success 还要求 FIC、四层覆盖、
delta gate 均通过，并披露未验证项。

门禁：审计通过（退出码 0）；审计不通过时如实返回 `ERR_REPORT_AUDIT_INCOMPLETE`，不得跳过。

## 阶段 8：环境清理（必须执行）

**无论成功、失败还是阻塞，流程结束前都必须停止本次启动的前后端，释放端口。**

1. 优先按 profile 正常停止：

```bash
python <env-skill>/scripts/env_cli.py down --profile sit --project-root <project.root>
```

2. 若返回 `ERR_ENV_STOP_FAILED`，或 `up --attach` / pid 文件丢失导致无法识别受管进程，
   使用强制清理：

```bash
python <env-skill>/scripts/env_cli.py down --profile sit --project-root <project.root> --force
```

3. 复查端口已释放：

```bash
python <env-skill>/scripts/env_cli.py status --profile sit --project-root <project.root>
```

- 期望：`ready=false`，configured 端口无监听。
- 仍有进程时，输出端口与 PID，交由用户确认，**不得直接结束流程**。

4. 写入 `state.cleanup`：

```json
{
  "status": "done",
  "stopped": ["frontend", "backend"],
  "ports_released": true,
  "forced": false,
  "at": "2026-12-10T18:00:00+08:00"
}
```

5. 由 `meta-spec-env` 追加 trace：

```bash
python <report-skill>/scripts/report_cli.py trace --bug-id <bug_id> --project-root <project.root> \
  --step cleanup --actor meta-spec-env --phase 8_cleanup \
  --decision "前后端已停止，端口已释放" \
  --cmd "python <env-skill>/scripts/env_cli.py down --profile sit" \
  --exit-code 0 --artifact env/env.json
```

门禁：前端与后端端口均无监听；未清理不得宣告任务完成。

## Success 的完整定义

只有同时满足以下 6 条才允许 `success`：

1. 目标属性：原缺陷用例修复前 FAIL、修复后 PASS；
2. 保持属性：FIC 声明的既有行为全部 PASS（至少每个分支 1 条反向用例）；
3. 影响边界：所有必选 fix/regression/boundary 用例都映射到变更分支；
4. 语料回归：`delta-report.gate=PASS`，无 unexpected/missing delta；
5. 可观测层：`oracle.status=PASS`，且证据在用户感知层；
6. 报告：`coverage.gate=PASS`，覆盖度与未验证项如实披露。

任一不满足 → 只能是 `PARTIAL` 或 `BLOCKED`，禁止 `success`。

## 状态机与断点续跑

`state.json` 最小结构：

```json
{
  "bug_id": "20261210-login-timeout",
  "status": "IN_PROGRESS",
  "bug_type": "fullstack",
  "repos": {"frontend": {"path": "web", "branch": "sit"}, "backend": {"path": "service", "branch": "sit"}},
  "latest_run": "20261210T095506",
  "runs": ["20261210T095506"],
  "live_verified": true,
  "assumptions": ["items 允许为空"],
  "residual_risks": [],
  "followups": [],
  "phases": {
    "0_env": {"status": "done", "artifacts": ["env/env.json"]},
    "1_reproduce": {"status": "done", "artifacts": ["repro/result.json"]},
    "2_root_cause": {"status": "done", "artifacts": ["rootcause/analysis.md"]},
    "3_solution": {"status": "done", "artifacts": ["solution/plan.md"]},
    "3_5_fix_contract": {"status": "done", "artifacts": ["solution/fix-contract.json", "solution/impact-matrix.json"]},
    "4_verify_generate": {"status": "pending"},
    "5_fix": {"status": "pending"},
    "6_verify_execute": {"status": "pending"},
    "7_report": {"status": "pending"},
    "8_cleanup": {"status": "pending"}
  },
  "cleanup": {
    "status": "pending",
    "stopped": [],
    "ports_released": false
  }
}
```

- 阶段状态：`pending` / `in_progress` / `done` / `blocked` / `failed`。
- 每个 done 阶段应记录 `started_at` / `finished_at` / `actor` / `artifacts`。
- `status` 取值供 `report_cli.py` 判定：`DONE/SUCCESS/FIXED/PASS`、`BLOCKED`、`UNREPRODUCIBLE/NOT_REPRODUCED`。
- `live_verified` 必须为 `true`（或写 `waiver` 说明原因），否则报告审计不通过。
- 阶段 8 必须在流程结束前完成，`cleanup.ports_released=true`；中途失败/阻塞也要先清理再回报。
- 续跑时从第一个非 `done` 阶段继续；若上次未清理，先执行阶段 8。

## 子技能契约

| 子技能 | 输入 | 输出 |
|---|---|---|
| `meta-spec-env` | 项目根、代码仓、SIT 参数 | `env/env.json`、`env/runtime.json` |
| `meta-spec-reproduce` | `repro/page.json`、`request.json`、`steps.json`、`env/env.json` | `repro/result.json`、`frontend.json`、`backend.json`、`evidence.json`、`screenshots/` |
| `meta-spec-fix-impact` | `solution/plan.md`、预期 diff、真实语料 | `solution/fix-contract.json`、`impact-matrix.json`、`fic-check.json`、`verify/{delta-report,coverage,oracle}.json` |
| `meta-spec-verify-generator` | `repro/result.json`、`solution/plan.md`、`fix-contract.json`、自然语言断言 | `verify/gen.json`、`verify/verify-suite.json`、`verify/context.json`、`verify.spec.md`、`impact-analysis.md`、脚本 |
| `meta-spec-verify-executor` | `verify/verify-suite.json`、`verify/gen.json`、修复前/后代码 | `runs/<timestamp>/{result.json,run.log,suite/,evidence/}`、`verify/result.json`（含 `run_dir`） |
| `meta-spec-bugfix-report` | `state.json`、`bugfix.trace.jsonl`、各阶段产物 | `bugfix.md`、`report/report.md`、`report/report.html`、`report/evidence.json` |

通用 CLI 参数：`--project-root`、`--config`、`--pretty`。

## 安全护栏

- **流程结束必须执行阶段 8 清理**，不得让前后端继续占用端口；清理失败要如实报告占用 PID。
- `down --force` 会终止配置端口上的进程，仅在正常 `down` 无法释放端口时使用，并先确认端口属于本次环境。
- 截图、日志、报告中不得出现凭证、密钥、个人敏感数据；输出前统一脱敏。
- 不得擅自写入 SIT 业务数据；构造数据优先用请求拦截或可回滚方案，并先征得用户确认。
- 修复遵循最小化原则，禁止顺手重构或扩大范围。
- Verify 必须真实执行，禁止只生成不执行，禁止伪造通过结果。
- 复现截图必须整屏/全页，禁止局部截图（由 reproduce 技能校验）。
- 本地找不到服务目录时，必须让用户提供代码仓地址和分支。
- 环境未就绪、复现失败、Verify 未通过时如实报告阻塞点，不得跳阶段。

## 示例

**输入**

```text
用户：登录页点击登录后一直转圈，接口返回 504。
截图：repro-login.png
URL：http://&lt;host&gt;:&lt;port&gt;/#/login
复现方式：输入 <test_user> / <password>，点击登录
请求路径：POST /authority-tenant-gw/auth/login
```

**输出**

```text
阶段 0：env/env.json ready=true
阶段 1：repro/result.json actual_status=FAIL, stable=true
阶段 2：rootcause/analysis.md 定位 auth 连接池耗尽
阶段 3：solution/plan.md 已确认
阶段 3.5：fix-contract.json + impact-matrix.json，fic-check.ok=true
阶段 4：verify-suite.json（L1-L4）+ Playwright UI + 语料 + oracle，validate 通过
阶段 5：fix/diff.patch
阶段 6：runs/20261210T095506/result.json baseline=FAIL after=PASS；delta gate=PASS；coverage gate=PASS
阶段 7：bugfix.md + report/report.md，audit 通过
阶段 8：env_cli.py down，前后端端口已释放
```
