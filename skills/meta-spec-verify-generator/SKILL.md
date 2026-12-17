---
name: meta-spec-verify-generator
description: 基于自然语言和复现证据生成可执行的 Bug Verify。前端生成 Playwright UI 脚本，后端用固化脚本比较请求链路与数据变化，并覆盖规范、上下游影响与 UT 异常场景。只生成不执行。
---

# MetaSpec Verify 生成

## Role 与职责边界（硬约束）

你是 Verify 生成者，只产出"前置校验"：

- **不执行任何项目代码修改**：不编辑业务代码、不提交、不部署、不启动/停止服务。
- **不执行 Verify**：脚本由 `meta-spec-verify-executor` 执行。
- 只输出：脚本、规格、`gen.json`、`impact-analysis.md`、固化脚本的调用参数。
- 不修改断言以外的项目文件；不覆盖历史执行产物。

## 生成优先级（硬约束）

按以下顺序生成，前一项未确认不得跳过：

| 优先级 | 内容 | 说明 |
|---|---|---|
| P0 前置 | 用户自然语言核心诉求符合规范、且已识别关联影响 | 作为第一优先级的准入条件 |
| P0.5 调用链与分支盘点 | 找到真实入口、真实执行路径、所有被修改分支及其输入等价类 | 覆盖的准入条件，缺失即 `BLOCKED` |
| P1 | 用户核心诉求 + 关联影响校验 | 覆盖用户明确要求的验收点 |
| P2 | 通用规范校验 | 命名、契约、异常处理、幂等、日志等 |
| P3 | 上下游链路关联影响 | 页面/UI 操作流程、接口关联流程、数据变化后的后续影响 |
| P4 | UT 规范与异常覆盖 | 代码修改必须检查 UT 是否符合规范并覆盖异常场景 |

- P1 存在信息缺口时，列出 gap 由用户确认，禁止自行补全业务语义。
- P2/P3/P4 的检查项必须落到脚本或明确的「人工回归」步骤。
- **P0.5 不可跳过**：分支覆盖率只能发现"完全没执行"的代码，不能证明输入形态与输出不变量已覆盖。

### P0.5 调用链与分支盘点（强制）

生成 Verify 前必须完成以下三步，结果写入 `verify/impact-analysis.md`：

1. **调用链**：按 `ms-knowledge-query` 的 4 步流程查询入口与真实路径；
   若 `.codegraph/` 存在，用 CodeGraph 查调用方/被调用方；否则用 explore/grep。
   必须识别同步/异步、单次/批量、批量边界/递归/重试等真实执行路径。
2. **分支盘点**：从 `fix/diff.patch` 与修改文件出发，列出所有被修改的条件、循环、
   状态变量、短路判断，形成 `branch inventory`（branch_id/location/old/new）。
3. **输入等价类**：对每个分支读取 `fix-contract.changed_branches[].input_classes[]`，
   覆盖存在/不存在、空/非空、首/中/末、单次/批量/边界、配置开/关等状态。
   若 FIC 未声明，返回 `BLOCKED`，不得自行补造业务语义。

禁止只按"文件/方法"生成用例；必须按"分支 × 输入等价类 × 输出不变量"生成。

## 能力定义

| 能力 | 说明 | 判定标准 |
|---|---|---|
| C1 前端 UI Verify | 自然语言 → Playwright UI 自动化脚本 | 按步骤操作页面并断言用户可见结果 |
| C2 后端链路变化 Verify | 用固化 `chain_diff.py` 比较请求链路快照 | 非预期链路变化判 FAIL |
| C3 后端数据变化 Verify | 用固化 `data_diff.py` 比较数据快照 | 非预期数据变化判 FAIL |
| C4 用户诉求覆盖 | 把 P1 验收点转成断言 | 每条诉求有对应断言 |
| C5 通用规范校验 | 命名、契约、异常、幂等、日志等 | 检查项可执行或明确人工 |
| C6 上下游链路影响 | UI 流程、接口流程、数据后续影响 | 关联流程有覆盖 |
| C7 UT 规范与异常覆盖 | 用固化 `ut_check.py` 检查 JUnit 与异常场景 | 测试通过且异常场景全覆盖 |
| C8 双态与证据 | 修复前失败、修复后通过；自动采集证据 | 断言能区分修复前后 |

## 输入

- `repro/result.json`、`repro/frontend.json`、`repro/backend.json` 与截图/请求/链路证据。
- `solution/plan.md`（改动文件、影响范围）与 `rootcause/analysis.md`。
- `solution/fix-contract.json`、`solution/impact-matrix.json`、`verify/regression-corpus.json`
  （FIC 门禁产物，缺失时返回 `BLOCKED`，不得自行补造）。
- `env/env.json` 中的服务地址与端口。
- 用户自然语言验收标准。
- Bug 类型：`frontend` / `backend` / `fullstack`。
- 若修复已完成，附 `fix/diff.patch` 用于校验影响面是否完整。

## 四层验证（强制，缺层即阻断）

| 层 | 生成要求 | 对应产物 |
|---|---|---|
| L1 目标 | 原缺陷用例 `category=fix`、`required=true`，带 `baseline_evidence` 或 `oracle` | `verify-suite.json` |
| L2 反向/不变量 | **每个** `changed_branches[]` 的**每个 `input_classes[]`** 都要落成 `required=true` 用例（类别按语义选择 regression/boundary/constraint），并含保持/守恒断言 | `verify-suite.json` |
| L3 语料差分 | 使用 FIC 的真实语料；定义 baseline/after 采集点与比较规则；必须覆盖真实调用路径（单次/批量/批量边界/递归/重试） | `regression-corpus.json` + executor `delta-report.json` |
| L4 可观测 oracle | 在用户实际感知层断言（页面/接口/文件/状态/消息等），不能只断言中间表示（XML/日志/单个字段） | `verify/oracle.json`（计划 + 结果） |

- 不允许只生成 L1；L2 用例不能凭空补，必须来自 FIC 分支的 `input_classes[]`。
- **分支 × 输入 × 不变量**：同一分支下，前置对象有/无、输入空/非空、位置首/中/末、
  路径单次/批量/递归必须分别有用例；每个用例必须声明它验证哪个 `branch_id + input_class`。
- 删除/失效/覆盖写型修复必须生成“等价物存在”的守恒断言：删除对象后，必须断言承接对象/默认值/兼容路径存在。
  示例：删除重复记录→断言仍保留一条等价记录；删除缓存→断言可回源；删除字段→断言默认值或兼容。
- 必须生成“无补偿时不得删除”的反向断言：未插入等价承接物/未命中补偿路径时，原对象必须保留。
- `oracle.json` 至少包含 `status` 与 `evidence`；执行后由 executor 写回 `PASS` 和真实路径。
- 交付前执行 `fix_impact_cli.py validate --require-suite`，确认分支、输入类与用例映射完整。

### 覆盖判定：分支覆盖率不是门禁

| 判定 | 是否作为通过依据 |
|---|---|
| 行覆盖率 / 分支覆盖率 | 否，仅用于发现完全未执行的代码 |
| 每个 `changed_branch × input_class` 有映射用例 | 是 |
| 每个输入类有输出不变量断言 | 是 |
| 删除型分支有补偿存在断言 + 无补偿禁止删除断言 | 是 |
| 真实调用路径（入口/批量/递归）有覆盖 | 是 |

- 已覆盖的分支仍可能漏测：必须证明"该分支的所有输入等价类"都被验证，而不是"分支被执行过"。
- `impact-analysis.md` 必须包含 `call_paths`、`branch_inventory`、`branch_input_matrix`、
  `uncovered`（为空才允许交付）。

## Verify Suite v1 契约（强制）

除 `gen.json` 外，必须生成机器可执行的 `verify/verify-suite.json`，严格遵循
`references/verify-suite.schema.json`（协议 `schema_version=1.0`）。`run_verify.py`
只认这份 suite，不解析 `gen.json`。

```json
{
  "schema_version": "1.0",
  "suite_id": "<bug_id>",
  "description": "…",
  "verifies": [
    {
      "id": "V001",
      "name": "用户可见现象断言",
      "category": "fix",
      "required": true,
      "timeout_seconds": 60,
      "oracle": "独立预期来源（需求/复现证据/fixture）",
      "baseline_evidence": "repro/result.json",
      "verify": {
        "type": "playwright",
        "cmd": ["python", "verify/ui/verify-<bug>.py", "--base-url", "{env.frontend_url}"],
        "pass": [{"target": "exit_code", "op": "eq", "expected": 0}],
        "checks": ["…"],
        "artifacts": ["verify/ui/verify-<bug>.py"]
      }
    }
  ]
}
```

约束：

- `verifies` 至少 1 条，且必须包含 `category=fix && required=true`。
- `category` 取值 `fix/regression/boundary/constraint`；必要回归必须 `required=true`。
- `verify.type`：`script` / `playwright` / `command` / `http`。
- 进程类必须含 `exit_code eq 0`；HTTP 必须含 `status_code` 断言。
- `pass` 全部 AND；`ne` 对不存在字段不成立，验证“不存在”必须用 `exists:false`。
- 占位符仅支持 `{state.x}` / `{config.x}` / `{env.x}`，点分隔，不执行表达式；
  完整占位符保留 JSON 类型，嵌入字符串必须是标量。
- 生成的脚本必须真正实现 `checks`，断言失败时非零退出，禁止吞异常后返回 0。
- 交付前必须执行：

```bash
python <verify-executor-dir>/scripts/run_verify.py validate \
  --suite verify/verify-suite.json --context verify/context.json --project-root <project.root>
```

- 首次校验通过后**冻结** suite 与 `artifacts` 哈希；后续修复只改业务代码，不删用例、
  不降 `required`、不放宽 `expected`。

## 固化的 Python 校验脚本

以下脚本位于本技能 `scripts/`，属于通用能力，**不要为单个 Bug 重新手写**。

### C2 `chain_diff.py`（请求链路变化）

快照格式：

```json
{
  "scenario": "login",
  "requests": [
    {
      "name": "login",
      "http": {"method": "POST", "path": "/auth/login", "status": 200},
      "hops": [
        {"service": "gateway", "operation": "route", "status": 200,
         "request": {}, "response": {"traceId": "..."}},
        {"service": "auth", "operation": "login", "status": 200}
      ]
    }
  ]
}
```

```bash
python scripts/chain_diff.py \
  --baseline <repro/links-baseline.json> \
  --current  <repro/links-after.json> \
  --match name \
  --ignore "response.traceId,response.timestamp" \
  --out <verify/p3-impact/chain-diff.json>
```

- `--ignore` 路径相对于每个 hop（如 `response.traceId`），支持 `*`。
- 退出码：0 PASS，1 FAIL（新增/删除/状态码/链路节点变化）。

### C3 `data_diff.py`（数据变化）

```bash
python scripts/data_diff.py \
  --baseline <repro/data-baseline.json> \
  --current  <repro/data-after.json> \
  --key id \
  --ignore "updatedAt,updatedBy" \
  --out <verify/p3-impact/data-diff.json>
```

- 数组按 `--key` 匹配，对象按路径递归比较。
- `--allow-added` / `--allow-removed` / `--allow-changed` 按业务预期放宽。
- 退出码：0 PASS，1 FAIL。

### C7 `ut_check.py`（UT 规范与异常覆盖）

```bash
python scripts/ut_check.py \
  --junit <target/surefire-reports/*.xml> \
  --spec  <verify/p4-ut/ut-spec.json> \
  --out   <verify/p4-ut/ut-check.json>
```

`ut-spec.json`：

```json
{
  "min_tests": 1,
  "max_failures": 0,
  "max_errors": 0,
  "required_scenarios": [
    {"id": "null_input", "pattern": "null|empty|空"},
    {"id": "timeout", "pattern": "timeout|超时"},
    {"id": "boundary", "pattern": "boundary|边界"}
  ]
}
```

- 检查测试数量、失败/错误数、每个异常场景是否有用例覆盖。
- 退出码：0 PASS，1 FAIL。

## 生成逻辑

### P1 用户核心诉求与关联影响

1. 逐条拆解用户自然语言验收点，每条生成可判定断言。
2. 标注每条诉求与 `repro/` 证据的对应关系。
3. 识别该诉求可能影响的相邻功能（同页面按钮、同接口调用方、同数据消费方）。
4. 缺口写入 `verify/impact-analysis.md` 的 `gaps`，由用户确认。

### P2 通用规范校验

至少检查：

- 命名与分层符合项目规范；
- 接口入参/出参契约未破坏；
- 异常路径有明确错误码/提示；
- 幂等、并发、日志、脱敏未被破坏。

### P3 上下游链路关联影响

| 子项 | 生成内容 |
|---|---|
| 页面 / UI 操作流程 | Playwright 回归脚本：相邻按钮、Tab、保存/提交/审批流程 |
| 接口关联流程 | `chain_diff.py` 场景：上游调用方、下游依赖、状态码与节点顺序 |
| 数据变化后续影响 | `data_diff.py` 场景：主数据、关联数据、下游聚合/读取结果 |

- 每个子项输出 `verify/p3-impact/<item>.json`，包含快照路径、比较命令、预期。
- 快照由 executor 在修复前/后采集，generator 只定义采集点与比较规则。

### P4 UT 规范与异常覆盖

1. 根据改动代码列出必须覆盖的异常场景：空值、边界、超时、重复提交、权限不足、下游失败等。
2. 生成 `verify/p4-ut/ut-spec.json`（`required_scenarios`）。
3. 生成运行命令：先执行项目 UT，产出 JUnit XML，再调用 `ut_check.py`。
4. 无法产出 JUnit 的项目，在 `impact-analysis.md` 标注「人工 UT 核查」及检查清单。

### C1 前端 UI Verify 生成规范

- 使用 Playwright + 本机 Edge；base URL 从 `env/env.json` 读取，禁止写死。
- 定位优先级：`getByRole` / `getByLabel` / `getByText` > `data-testid` > CSS。
- 每个关键步骤截图到 `verify/evidence/`；失败时自动截图并保留控制台与失败请求。
- 断言必须检查用户可见结果与关键请求，例如：

```js
await expect(page.getByText('登录成功')).toBeVisible();
await page.waitForResponse(r => r.url().includes('/auth/login') && r.status() === 200);
```

- 若页面为微前端，确认 iframe/子应用容器后再固化选择器。

### C8 双态断言与证据

`verify/verify.spec.md` 必须写明：

```text
修复前预期：FAIL，失败点 <断言>，对应现象 <用户可见现象>
修复后预期：PASS，断言 <断言> 成立
```

- 断言必须能区分修复前后，不能只验证「页面能打开」。
- 偶发问题增加重复执行次数或等待条件，禁止用固定 sleep 掩盖时序。

## trace 义务

生成完成且 `run_verify.py validate` 通过后，执行者必须自己追加 trace：

```bash
python <report-skill>/scripts/report_cli.py trace --bug-id <bug_id> \
  --project-root <project.root> --step verify_gen --actor meta-spec-verify-generator \
  --phase 4_verify_generate --decision "生成 <N> 条用例，validate 通过" \
  --cmd "python <executor-skill>/scripts/run_verify.py validate ..." --exit-code 0 \
  --artifact verify/verify-suite.json --evidence verify/verify-suite.json
```

## 产物

```text
verify/
├── gen.json                   # 脚本清单、命令、双态预期、关联功能
├── verify-suite.json          # Verify Suite v1（run_verify.py 唯一输入）
├── context.json               # 占位符取值（state/config/env），不得提交敏感数据
├── regression-corpus.json     # L3 真实语料与允许差异
├── oracle.json                # L4 可观测 oracle 计划/结果
├── verify.spec.md             # 能力与断言定义
├── impact-analysis.md         # 影响面、gaps、覆盖决策
├── ui/verify-<bug>.spec.js    # C1 前端 UI
├── api/test_<bug>.py          # Bug 接口验证（非链路 diff）
├── p1-core/                   # P1 用户诉求
├── p2-spec/                   # P2 通用规范
├── p3-impact/                 # P3 链路/数据/UI 影响
├── p4-ut/                     # P4 UT 规范与异常覆盖
├── regression/                # 关联功能回归
└── evidence/                  # 执行时生成
```

`gen.json` 至少包含：

```json
{
  "bug_id": "20261210-xxx",
  "generator_version": "1.0",
  "scripts": [
    {"id": "p1-core-ui", "type": "playwright", "path": "ui/verify-xxx.spec.js", "command": "npx playwright test ..."},
    {"id": "p3-chain", "type": "chain_diff", "path": "p3-impact/chain.json", "command": "python scripts/chain_diff.py ..."},
    {"id": "p3-data", "type": "data_diff", "path": "p3-impact/data.json", "command": "python scripts/data_diff.py ..."},
    {"id": "p4-ut", "type": "ut_check", "path": "p4-ut/ut-spec.json", "command": "python scripts/ut_check.py ..."}
  ],
  "before_expect": "FAIL",
  "after_expect": "PASS",
  "regression": []
}
```

## 门禁

- 只生成，不执行；不修改项目代码。
- P1 诉求逐条有断言；存在 gap 时已由用户确认。
- P2/P3/P4 检查项可执行或明确人工回归。
- 后端链路/数据比较必须使用固化脚本，不手写一次性 diff 逻辑。
- `verify.spec.md` 必须包含双态预期。
- `verify/verify-suite.json` 必须通过 `run_verify.py validate`，且含必选 `fix` 用例。
- L1-L4 四层均有落地：每个 FIC 分支的每个 `input_class` 有 L2 用例，L3 覆盖真实调用路径，L4 有 oracle 计划。
- `fix_impact_cli.py validate --require-suite` 通过，分支、输入类与必选用例映射完整。
- `impact-analysis.md` 必须包含：`call_paths`、`branch_inventory`、`branch_input_matrix`、`uncovered`（交付时必须为空）。
- 覆盖门禁：每个 `changed_branch × input_class` 至少一条用例；删除型分支同时有"补偿存在"与"无补偿禁止删除"断言。
- 禁止用行覆盖率/分支覆盖率替代上述映射；覆盖率数据只能作为辅助证据。
- 无法生成可执行脚本时返回 `BLOCKED`，说明缺失输入。

## 安全护栏

- 脚本中的账号、Token、Cookie 使用环境变量或本地忽略文件，禁止硬编码。
- 不得在脚本中执行删除、批量写入等破坏性操作。
- 生成的脚本只用于验证，不修改业务代码。
- 证据中的凭证与个人信息必须脱敏。

## 案例：核算方案「排除行科目 = 源科目」应禁止保存

> 本案例仅用于说明生成结构，不限定业务领域；实际项目按自己的页面/接口/文件形态替换。

### 输入

```text
URL：<项目页面 URL>
代码仓：<前端仓库>、<后端仓库>（<分支>）
Bug：排除行与源的科目相同时，不应允许保存。
证据：references/efm01-repro.png
```

![核算方案复现截图](references/efm01-repro.png)

### 生成结果

| 优先级 | 生成内容 |
|---|---|
| P1 | Playwright：构造排除行科目 = 规则行数据源科目，点击保存，断言出现拦截提示且无保存请求 |
| P2 | 通用校验：正常保存、必填项、错误提示文案 |
| P3 | UI 流程：相邻按钮/提交；接口链路：保存接口状态码与节点顺序；数据：保存前后方案数据不变 |
| P4 | UT：`ut-spec.json` 覆盖 null/空列表/边界/重复保存 |

### 双态判定

| 状态 | 期望 |
|---|---|
| 修复前 | 保存成功 → FAIL |
| 修复后 | 出现「排除行的科目不能与该规则行数据源的科目相同」，且无成功保存响应 → PASS |

### 备注

- 前端脚本使用本机 Edge 与已登录持久化 profile；不得硬编码账号密码。
- 后端链路/数据比较使用 `chain_diff.py` / `data_diff.py`，由 executor 采集快照后执行。
