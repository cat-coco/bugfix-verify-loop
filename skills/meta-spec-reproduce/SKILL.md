---
name: meta-spec-reproduce
description: 在活环境中复现 Bug：多信号页面定位、登录、前端步骤与整屏截图、后端请求与调用链采集，输出可审计的复现证据与结果。
version: 1.0.0
requires:
  - python>=3.9
aliases:
  - metaspec-spec-ui-loop/repro_cli.py
---

# meta-spec-reproduce

## 定位

负责“在活环境里把 Bug 复现出来并留下证据”：

- 消费 `env/env.json`，确认前后端可用；
- 多信号页面定位，输出 `page_resolution.json`；
- 登录与复现步骤执行；
- 采集整屏截图、网络、控制台、DOM、后端调用链；
- 判定 `FAIL` / `PASS` / `BLOCKED` / `UNKNOWN`；
- 输出 `repro/result.json`。

不负责启停服务、生成 Verify 脚本、执行 Verify、根因定位。

## 截图策略（强制）

**所有截图必须整屏/全页，禁止局部截图。**

```json
{
  "path": "screenshots/1.png",
  "full_page": true,
  "full_screen": true,
  "width": 1920,
  "height": 1080,
  "viewport": {"width": 1920, "height": 1080}
}
```

- `full_page` 与 `full_screen` 必须为 `true`；
- 禁止 `clip`、`selector`、`element` 字段；
- 宽高不得小于视口，否则判定为疑似局部截图；
- 会读取 PNG/JPEG 实际像素尺寸，若小于视口或与记录不一致，判定为局部截图；
- 校验失败会写入 `warnings` 并令 `evidence_complete=false`。

## 执行模型

| 角色 | 职责 |
|---|---|
| LLM agent | 通过 Playwright MCP 执行探索式操作；每步写 `events.jsonl` 与整屏截图 |
| `reproduce_cli.py` | 生成候选、编排、归集证据、校验 schema、统一写 `frontend.json` |
| 确定性 fallback | MCP 不可用时，按 `steps` DSL 执行固定动作 |

`frontend.json` 只由 CLI 写，agent 不直接写契约文件。

## CLI

```bash
# 生成页面候选与复现计划
python scripts/reproduce_cli.py plan --bug-id BUG-001 --page page.json --env env.json

# 页面解析
python scripts/reproduce_cli.py resolve --bug-id BUG-001 --page page.json \
  --observations observations.json

# 前端：没有 steps 时返回 PENDING，指导 agent 执行
python scripts/reproduce_cli.py frontend --bug-id BUG-001 --page page.json --env env.json

# 前端：agent 执行后归集
python scripts/reproduce_cli.py frontend --bug-id BUG-001 --page page.json --env env.json \
  --steps steps.json --expect fail

# 后端
python scripts/reproduce_cli.py backend --bug-id BUG-001 --request request.json \
  --env env.json --expect fail

# 合并结果
python scripts/reproduce_cli.py result --bug-id BUG-001 --expect fail \
  --symptom "TypeError: Cannot read properties of undefined"

# 查看产物
python scripts/reproduce_cli.py status --bug-id BUG-001
```

公共参数：`--config`、`--project-root`、`--pretty`。

补充参数：

- `--allow-unknown-env`：跳过 `env.json` 就绪检查（仅调试用）。
- `--allow-unresolved-page`：有 `steps` 时跳过 `page_resolution.json` 的 RESOLVED 校验（仅调试用）。
- `--expect fail|pass`：直接比较本次结果，不匹配返回 exit 1。
- `--symptom`：`result` 阶段用于匹配 `symptom_signature`。

`frontend` 在没有 `--steps` 时返回 `status=PENDING` 且退出码为 0，表示“等待 agent 执行”，不是复现成功；主编排需读取 `status` 字段。

## 输入

- `env/env.json`：服务地址、端口、日志路径；
- `page.json`：route/menu_path/title/breadcrumb/unique_text/testid/component/api；
- `steps.json`：agent 执行记录，支持 `{steps: [...]}` 或 `{runs: [{steps: [...]}]}`；
  `runs` 数量需不少于 `reproduce.stability_runs`（默认 2），否则 `stable=false` 并返回 `ERR_REPRO_UNSTABLE`；
- `request.json`：method/url/headers/body；
- 配置：`<project.root>/.metaspec/reproduce.json` 或 `--config`。

## 产物

```text
systemspec/bugfix/<bug_id>/repro/
├── plan.json
├── page_resolution.json
├── frontend.json
├── backend.json
├── evidence.json
├── result.json
├── logs/                      # 后端原始日志证据（按 trace_id 命名）
│   ├── <trace_id>.log
│   └── <trace_id>.json        # 来源、匹配方式、降级原因、行数
└── screenshots/
```

## trace 义务

`result` 写出 `repro/result.json` 后，执行者必须自己追加 trace：

```bash
python <report-skill>/scripts/report_cli.py trace --bug-id <bug_id> \
  --project-root <project.root> --step repro --actor meta-spec-reproduce --phase 1_reproduce \
  --decision "复现结论：<actual_status>；现象：<symptom>" \
  --cmd "<实际执行的 reproduce_cli.py 命令>" --exit-code <0|1|2> \
  --artifact repro/result.json --evidence repro/result.json
```

- `result.json` 必须包含 `method`（`live-ui` / `live-http`）与 `live_verified`；
  `junit-harness` 不能作为活环境复现依据。
- 失败/阻塞时同样要写 trace，`exit-code` 与实际退出码一致。

## 页面定位

沿用多信号评分：title/heading/breadcrumb/unique_text/testid/route/api/url。

- URL 仅弱信号，权重封顶；描述符只有 URL 时默认拒绝定位（`NOT_FOUND`），
  仅显式配置 `page.identity.allow_legacy_url_only=true` 才沿用旧行为；
- 至少 2 个信号族；
- `min_score=0.75`，`min_margin=0.15`；
- `AMBIGUOUS` 不猜；
- `URL_MISMATCH` 不静默采用；
- 页面定位失败返回 `BLOCKED`，不计业务失败。

## 后端请求

`request.json` 支持：

```json
{
  "method": "GET",
  "url": "http://localhost:8080/api/orders",
  "headers": {"Accept": "application/json"},
  "body": null,
  "trace_id": "可选",
  "expect_status": 500,
  "expect_body_contains": "NullPointerException",
  "expect_body_not_contains": "success"
}
```

- `expect_status` 存在时，状态码必须匹配，否则 `FAIL`；
- `expect_body_contains` / `expect_body_not_contains` 用于断言响应体；
- 未提供 `expect_status` 时，5xx 或响应体异常视为 `FAIL`；
- 未提供 `expect_status` 时，401/403 视为 `BLOCKED`（鉴权/凭证问题，不计缺陷未复现）；
- 连接失败视为 `BLOCKED`。

## 后端调用链

| provider | 说明 |
|---|---|
| `log` | 默认，按 trace id + pattern 解析日志 |
| `otel` | 读取导出的 OTel JSON |
| `agent` | 读取导出的 agent JSON |
| `none` | 不采集，`call_chain_available=false` |

请求自动注入 `X-Metaspec-Trace-Id`。

**日志来源（按优先级合并）**

1. `--log <path>`
2. `backend.trace.log_paths`（字符串或数组，支持 glob）
3. `env.json` 中服务日志：`services.<name>.log_files`（新版本由 env 写入），
   或回退到 `log` + `app_logs`

未显式指定 `backend.trace.log_services` 时优先选择 `role=backend` 或名为 `backend`
的服务；没有匹配时使用全部服务。多个日志文件会一起扫描并在 `call_chain.sources`
中逐个披露（存在性、时间窗字节数、trace 命中数）。

**采集策略**

- 请求前记录每个日志文件的大小；请求后优先只读新增区间（时间窗）。
- 时间窗未命中 trace id 时再扫一次尾部，兼容日志缓冲与提前写入。
- 仍无 trace id 时降级为时间窗原始日志：`call_chain.matched_by=time_window`、
  `degraded=true`，并在 `warnings` 披露；此时 `call_chain_available=false`，
  不得当作完整调用链。
- 命中的原始日志行写入 `repro/logs/<trace_id>.log`，来源与匹配方式写入
  `<trace_id>.json`；`backend.json.log_evidence` 指向该文件。
- 日志轮转（当前大小小于请求前偏移）会回退到尾部并标记 `rotated=true`。

## 退出码

| 退出码 | 含义 |
|---|---|
| 0 | 成功 / 复现结果符合预期 |
| 1 | 未复现或 symptom 不匹配 |
| 2 | BLOCKED：环境、页面、登录、后端连接 |
| 4 | 用法或配置错误 |

## 边界

- Canvas / closed shadow DOM / WebGL 无 testid 时只能 `BLOCKED`；
- SSO 复杂场景需团队提供 storage_state 或 cookie；
- 后端无埋点时明确 `call_chain_available=false`，不得伪造调用链。
