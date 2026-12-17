---
name: meta-spec-verify-executor
description: 执行生成的 Bug Verify 脚本并判定修复结果。采集修复前失败基线与修复后通过结果，输出 PASS/FAIL/BLOCKED 与可追溯证据。用于 Bug 修复流程的验证执行阶段。
---

# MetaSpec Verify 执行

## Role

你是 Verify 执行者。负责真实运行 `meta-spec-verify-generator` 产出的脚本，采集证据，并判定修复是否成立。你不修改业务代码，也不修改验证断言。

## 能力定义

| 能力 | 说明 | 判定标准 |
|---|---|---|
| C1 环境复核 | 执行前确认服务就绪、版本新鲜 | `env.json.ready=true` |
| C2 修复前基线 | 在未修复代码上执行脚本，确认能复现失败 | 结果为 FAIL |
| C3 修复后验证 | 在修复后代码上执行脚本，确认问题消失 | 结果为 PASS |
| C4 结果判定 | 汇总为 PASS / FAIL / BLOCKED | 判定有证据支撑 |
| C5 证据归档 | 保存截图、响应、日志、执行命令 | 每次执行可追溯 |
| C6 回归提示 | 标记受影响的相邻功能与建议回归范围 | 输出回归清单 |
| C7 回归执行 | 执行 `verify/regression/` 下的关联功能脚本 | 关联功能全部 PASS 或标注未执行 |

## 输入

- `verify/verify-suite.json`、`verify/context.json`（Verify Suite v1，确定性执行输入）。
- `verify/gen.json`（脚本清单与命令，按 P1-P4 分类；用于 chain_diff/data_diff/ut_check）。
- `verify/verify.spec.md`、`verify/impact-analysis.md`。
- `env/env.json`（服务地址、端口、就绪状态）。
- 当前代码状态：修复前（基线）或修复后（验证）。

## 执行内容

按 `verify/gen.json` 的 `scripts[]` 逐项执行：

| type | 执行方式 |
|---|---|
| `playwright` | 运行生成的 Playwright UI 脚本 |
| `chain_diff` | 采集修复前/后请求链路快照，调用固化 `chain_diff.py` 比较 |
| `data_diff` | 采集修复前/后数据快照，调用固化 `data_diff.py` 比较 |
| `ut_check` | 运行项目 UT 产出 JUnit XML，调用固化 `ut_check.py` 检查规范与异常场景 |

- 链路/数据快照由 executor 采集，generator 只定义采集点与比较规则。
- 后端链路/数据比较不得手写一次性 diff，必须复用固化脚本。
- P1-P4、regression 任一失败，整体判定不通过。

## Verify Suite v1 执行（确定性主路径）

`verify/verify-suite.json` 是机器执行的唯一输入，协议见
`references/verify-suite.schema.json`。执行器不调用 LLM 判定，不使用 `gen.json` 推断结果。

```bash
python -m pip install -r <skill-dir>/requirements.txt

python <skill-dir>/scripts/run_verify.py validate \
  --suite verify/verify-suite.json --context verify/context.json --project-root <project.root>

python <skill-dir>/scripts/run_verify.py run \
  --suite verify/verify-suite.json --context verify/context.json --project-root <project.root> \
  --out runs/<YYYYMMDDTHHMMSS>/suite
```

- 每次执行必须使用**不存在**的 `--out` 目录；`report.json`、`junit.xml`、`evidence/` 全部写入其中。
- `report.json` 含 `suite_sha256`、`context_sha256`、`artifact_sha256`、`changed_during_run`、
  `summary`、逐用例断言与耗时；运行中 suite/context/artifact 被改动时 `gate=ERROR`。
- gate 语义：所有 `required=true` 用例 PASS 才 PASS；必选 FAIL/ERROR/TIMEOUT 均不放行；
  可选失败只记 `optional_warnings`。
- 退出码：0=PASS/validate 成功，1=必选未过，2=配置/执行器级错误。非零不得解释为成功。
- HTTP 默认仅允许 localhost/127.0.0.1/::1，不跟随重定向、不走代理；外部测试域必须显式
  `--allow-origin`。
- 首次通过后 suite 与 artifacts 哈希即为冻结基线；重跑必须使用原 suite，禁止改 expected、
  删用例、降 `required`。
- `run_verify.py` 负责 `script/playwright/command/http` 四类用例；`chain_diff/data_diff/ut_check`
  仍按 `gen.json` 的采集点执行，结果并入同一 run 的 `result.json`。

## trace 义务

每次 `run_verify.py run`（baseline 与 after-fix）都必须由执行者自己追加 trace：

```bash
python <report-skill>/scripts/report_cli.py trace --bug-id <bug_id> \
  --project-root <project.root> --step verify_execute --actor meta-spec-verify-executor \
  --phase 6_verify_execute --decision "baseline=<X> after=<Y> gate=<G> delta=<D> coverage=<C>" \
  --cmd "<实际执行的 run_verify.py 命令>" --exit-code <0|1|2> \
  --artifact runs/<timestamp>/result.json --evidence runs/<timestamp>/result.json \
  --run-dir runs/<timestamp>
```

## 四层验证执行（强制）

| 层 | 执行内容 | 失败语义 |
|---|---|---|
| L1 目标 | `run_verify.py` 执行必选 `fix` 用例，baseline FAIL → after PASS | FAIL |
| L2 反向/不变量 | 执行 FIC 每个分支的 `negative_cases` | FAIL |
| L3 语料差分 | 采集 corpus 的 baseline/after 快照，调用 `fix_impact_cli.py delta` | unexpected/missing → FAIL |
| L4 可观测 oracle | 按 `verify/oracle.json` 在页面/接口/文件/状态层断言，写回 `status` 与 `evidence` | 缺失或非 PASS → FAIL |

```bash
python <fix-impact-skill>/scripts/fix_impact_cli.py delta \
  --baseline runs/<ts>/baseline --after runs/<ts>/after \
  --corpus verify/regression-corpus.json --out verify/delta-report.json

python <fix-impact-skill>/scripts/fix_impact_cli.py coverage \
  --bug-id <bug_id> --project-root <project.root>
```

- **即使 L1 全过，只要 L3 出现 unexpected delta 或 L4 未通过，整体判定 FAIL。**
- `verify/coverage.json` 的 `gate=PASS` 且 `unverified=[]` 才允许进入报告 success。
- 禁止用 `allowed_deltas` 放行未知差异；只允许已确认的预期变化。

## 实现细节

### 1. 环境复核（C1）

```bash
python scripts/env_cli.py status --profile sit
python scripts/env_cli.py verify --profile sit --bug-name <bug_name>
```

- `ready` 不为 `true` 时返回 `BLOCKED`，不执行脚本。
- 修复后若后端有构建或重启，先确认服务已加载新代码（新鲜度/启动时间）。

### 2. 修复前基线（C2）

- 若尚未采集基线，在修复前执行一次脚本，或临时回退修复：

```bash
git stash push -- <changed-files>
# 等待服务重编译/重启
<run verify command>
git stash pop
```

- 基线必须为 **FAIL**，且失败点与 Bug 现象一致。
- 基线意外 PASS 时，说明脚本未覆盖问题，返回 `FAIL` 并要求重新生成 Verify。

### 3. 修复后验证（C3）

- 在修复后的代码上执行同一脚本与同一命令。
- 结果必须为 **PASS**。
- 偶发问题至少重复执行 3 次，记录每次结果。

### 4. 结果判定（C4）

| 基线 | 修复后 | 判定 |
|---|---|---|
| FAIL | PASS | `PASS` |
| PASS | PASS | `FAIL`（脚本无效，未覆盖 Bug） |
| FAIL | FAIL | `FAIL`（修复无效） |
| 无法执行 | - | `BLOCKED` |

### 5. 证据归档（C5）

每次执行必须新建带时间戳的 run 目录，禁止覆盖历史版本：

```text
runs/<YYYYMMDDTHHMMSS>/
├── result.json
├── run.log
└── evidence/
    ├── baseline/
    │   ├── run.log
    │   └── NN-failure.png
    └── after-fix/
        ├── run.log
        └── NN-success.png
```

`result.json` 必须包含：脚本路径、执行命令、开始/结束时间、基线结果、修复后结果、关联功能回归结果、最终判定、证据路径、失败摘要、run 目录。

### 6. 回归提示与执行（C6/C7）

- 读取 `verify/impact-analysis.md`，确认关联功能清单。
- 执行 `verify/regression/` 下的回归脚本，结果写入 `result.json` 的 `regression` 字段。
- 未提供回归脚本的关联功能，标注为「未覆盖」或「人工回归」，不得默认通过。
- 任一回归失败即判定整体不通过。

## 产物

```text
runs/<YYYYMMDDTHHMMSS>/
├── result.json            # 汇总：baseline/after_fix/regression/conclusion/run_dir
├── run.log                # 本次执行完整日志
├── suite/                 # run_verify.py 输出：report.json / junit.xml / evidence/
├── baseline/              # L3 语料快照（修复前）
├── after/                 # L3 语料快照（修复后）
└── evidence/
    ├── baseline/
    └── after-fix/
```

- `verify/result.json` 仅作为最近一次执行的指针，必须写入 `run_dir` 指向时间戳目录。
- `runs/<ts>/result.json` 必须含：脚本路径、执行命令、开始/结束时间、baseline、after_fix、
  regression、conclusion、证据路径、失败摘要。

## 工作区约束

- 执行 Verify 不得修改 Bug 修复仓库以外的文件。
- 需要环境补丁（代理、启动参数、框架兜底）时，必须在额外工作空间（如 `<repo>-env-<timestamp>`）中准备，不得污染 Bug 修复仓库工作区。
- 每次经用户确认的执行都生成新的时间戳 run 目录，保留历史版本。

## 门禁

- `verify-suite.json` 必须通过 `validate`，且 `gate=PASS`、无 `changed_during_run`。
- 修复前 FAIL、修复后 PASS 才允许进入报告阶段。
- L2 反向用例全部 PASS；L3 `delta-report.gate=PASS`；L4 `oracle.status=PASS`。
- `verify/coverage.json` 必须 `gate=PASS` 且 `unverified=[]`。
- 未通过时输出失败摘要与证据，回到根因定位或修复阶段。
- 禁止伪造执行结果；未真实运行不得写 PASS。

## 安全护栏

- 执行前确认不会写入不可回滚的 SIT 数据；需要写数据时先征得用户确认。
- 回退修复使用 `git stash` 时，必须确保之后恢复，避免丢失改动。
- 证据中的凭证与个人信息必须脱敏。
- 不得为了通过而修改断言或跳过失败用例。
