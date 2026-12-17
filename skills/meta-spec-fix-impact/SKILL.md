---
name: meta-spec-fix-impact
description: 在 Bug 修复前建立修复影响契约（FIC）、影响矩阵与真实语料回归计划，并在执行后校验四层覆盖与差分门禁。用于防止“只证明症状消失、却引入反向回归”的修复。
version: 1.0.0
requires:
  - python>=3.9
---

# meta-spec-fix-impact

## 定位

把 Bug 修复从“症状检查”升级为**四重证明**：

| 维度 | 含义 |
|---|---|
| 目标属性 | 原缺陷不再出现 |
| 保持属性 | 原本正确的行为不能被破坏 |
| 影响边界 | 改动只影响声明范围，每个 diff 分支都有正/反验证 |
| 可观测一致性 | 用户实际感知层面的结果正确 |

负责：

- 产出并校验 `solution/fix-contract.json`、`solution/impact-matrix.json`；
- 产出 `verify/regression-corpus.json`（代表性真实语料）；
- 执行 `delta` 差分并输出 `verify/delta-report.json`；
- 计算 L1-L4 四层覆盖并输出 `verify/coverage.json`。

不负责：启动环境、复现、生成/执行具体 Verify、修改业务代码。

## 目录约定

`${project.root}/systemspec/bugfix/<bug_id>/`

```text
solution/
├── fix-contract.json      # 修复影响契约
├── impact-matrix.json     # 影响维度与用例矩阵
└── fic-check.json         # validate 输出
verify/
├── regression-corpus.json # 代表性语料与允许差异
├── delta-report.json      # baseline vs after 差分
├── oracle.json            # 可观测层 oracle 结果
└── coverage.json          # L1-L4 覆盖
```

## 阶段 3.5：修复影响契约（G3.5）

在方案确认后、生成 Verify 前必须完成。

### fix-contract.json

> 以下仅为结构示例，不限定业务领域。UI、接口、数据、文件、状态机都使用同一套字段。

```json
{
  "target_property": "目标缺陷不再出现",
  "preservation_properties": ["原有正确行为一条不少", "原有顺序/数量/默认值不变"],
  "call_paths": [
    {
      "id": "P1",
      "entry": "同步接口 / 异步任务 / 导出入口（按项目实际填写）",
      "path": "入口 -> 服务 -> 批处理 -> 递归/重试 -> 输出",
      "source": "ms-knowledge-query / CodeGraph / 源码调用链"
    }
  ],
  "changed_branches": [
    {
      "id": "B1",
      "location": "Service.java:120",
      "old_behavior": "旧分支行为",
      "new_behavior": "新分支行为",
      "risk": "该分支最可能引入的回归",
      "invariant": "该分支必须始终成立的结果",
      "input_classes": [
        {"id": "I1", "description": "前置对象不存在", "preconditions": ["按业务填写"], "expected": "按业务填写"},
        {"id": "I2", "description": "前置对象存在且已处于目标状态", "preconditions": ["按业务填写"], "expected": "按业务填写"}
      ],
      "positive_cases": ["V001"],
      "negative_cases": ["V002"]
    }
  ],
  "impact_dimensions": ["入口", "调用路径", "输入状态", "数据形态", "边界", "可观测结果"],
  "out_of_scope": ["明确不改变的行为"],
  "backport": {"source": "upstream-commit", "local_reverified": true}
}
```

要求：

- **分支盘点**：每个被修改的条件、循环、状态变量、短路判断都要有对应分支；
  不能只按"文件/方法"登记。
- **输入等价类**：每个分支必须声明 `input_classes[]`，覆盖该分支判定所依赖的状态空间：
  存在/不存在、空/非空、首/中/末、单次/批量/批量边界/递归/重试、配置开/关、
  上游成功/失败、前置对象有/无、已处于目标状态/未处于目标状态等。
  等价类按业务语义命名，禁止只写 `normal/abnormal`。
- **分支 × 输入类映射**：只要某输入类会改变该分支的输出，就必须有对应用例；
  每个分支至少 1 条正向 + 1 条反向用例，且映射到具体 `input_class`。
- **保持属性**：`preservation_properties` 必须包含"不丢失/不重复/不反向/不越界"类断言；
  每个分支的 `invariant` 必须能被至少一条断言验证。
- **删除/失效/覆盖写型变更必须写守恒律**：删除 A 必须断言等价 B 存在、
  默认值生效或兼容路径可用；只验证"A 消失"不通过，必须同时验证"没有缺失"。
- **真实调用路径**：`call_paths[]` 必须来自知识查询/CodeGraph/源码调用链，
  覆盖同步/异步、单次/批量、批量边界/递归、重试等真实执行路径；
  同一分支被多条路径调用时，矩阵必须体现路径维度。
- G3.5 只校验结构与映射声明；用例是否真实存在于 `verify/verify-suite.json`
  在阶段 4 用 `--require-suite` 校验；
- 阶段 4 校验时：所有必选 `fix`（目标）用例必须映射到至少一个分支的输入类；
  全局 regression/boundary 用例可以独立存在，但不得替代分支输入类用例；
- backport 修复必须 `local_reverified=true`。

### impact-matrix.json

```json
{
  "dimensions": {
    "entry_point": ["按项目实际入口填写"],
    "call_path": ["单次", "批量", "批量边界", "递归", "重试"],
    "input_state": ["前置对象不存在", "前置对象存在", "已处于目标状态", "未处于目标状态"],
    "data_shape": ["按业务填写"],
    "boundary": ["none", "first", "middle", "last", "batch_boundary"],
    "observable": ["页面/接口/文件/状态/消息等用户可感知结果"]
  },
  "cases": [
    {"case_id": "M01", "branch_id": "B1", "input_class": "I2",
     "combo": {"entry_point": "按项目实际入口", "call_path": "批量边界", "input_state": "前置对象存在"},
     "expected": "PASS", "verify_id": "V002"}
  ],
  "coverage": {"required": 12, "covered": 12}
}
```

- `entry_point`、`call_path`、`input_state`、`data_shape`、`boundary`、`observable`
  为**建议最小维度**；项目可按业务替换名称，但不得删掉"入口/路径/输入状态/可观测结果"四类。
- `coverage.required` 按"分支 × 会改变输出的输入等价类"计算，不能只按分支数计算；
  `coverage.covered < coverage.required` 直接阻断。
- 属于变更分支的 `case` 必须同时标注 `branch_id` 与 `input_class`；
  无法归属单一分支的全局回归用例标注 `global=true`，不参与分支输入类映射。
- 每个 `changed_branches[].input_classes[]` 至少有一个 `case` 映射；
  阶段 4 会校验映射与 `verify_id` 真实存在。

### 分支 × 输入等价类覆盖（强制）

> **分支执行过 ≠ 输入形态覆盖过 ≠ 输出不变量被验证。**

- 行覆盖率/分支覆盖率只能用于发现"完全没执行"的代码，**不能作为通过依据**；
- 同一分支下，前置对象"有/无"、输入"空/非空"、位置"首/中/末"、
  路径"单次/批量/递归"必须分别建模；
- 对每个输入等价类，至少声明一条"输出不变量"断言；
- 删除/覆盖写/失效类操作必须同时声明"补偿存在"断言与"无补偿时禁止删除"的反向断言。

### regression-corpus.json

```json
{
  "corpus_id": "real-samples-202612",
  "min_items": 10,
  "comparator": "auto",
  "allowed_deltas": ["R07"],
  "items": [
    {"id": "R01", "input": "真实请求样本", "observable": "响应记录集合",
     "comparator": "json"},
    {"id": "R02", "input": "真实导出文件", "observable": "文件哈希/结构",
     "comparator": "binary"}
  ]
}
```

- 必须来自真实语料或脱敏回放，不能只用合成数据；
- `allowed_deltas` 只能列出已确认的预期变化，不能用来放行未知差异。

## CLI

```bash
# G3.5：校验契约、矩阵、语料结构（此时 suite 可以尚未生成）
python scripts/fix_impact_cli.py validate --bug-id <bug_id> --project-root <project.root>

# G4：suite 生成后校验分支↔用例映射
python scripts/fix_impact_cli.py validate --bug-id <bug_id> --project-root <project.root> --require-suite

# 阶段 6：baseline vs after 差分（unexpected 即 FAIL）
python scripts/fix_impact_cli.py delta \
  --baseline runs/<ts>/baseline --after runs/<ts>/after \
  --corpus verify/regression-corpus.json --out verify/delta-report.json

# 阶段 6/7：计算 L1-L4 覆盖（读取 verify/result.json → runs/<ts>/suite/report.json）
python scripts/fix_impact_cli.py coverage --bug-id <bug_id> --project-root <project.root>

# 查看产物
python scripts/fix_impact_cli.py status --bug-id <bug_id> --project-root <project.root>
```

退出码：`0` 通过；`1` 门禁失败；`2` 输入阻塞；`4` 用法错误。

## 四层覆盖（coverage）

| 层 | 判定 |
|---|---|
| L1 目标 | 至少 1 条必选 `fix` 用例，有 `baseline_evidence`/`oracle`，且在最近 run 中 PASS |
| L2 反向/不变量 | 每个变更分支的**每个 `input_class`** 都有正/反用例，用例存在、`required=true` 且在最近 run 中 PASS；每个输入类有输出不变量断言 |
| L3 语料差分 | `regression-corpus.json` 存在，覆盖真实调用路径（单次/批量/边界/递归/重试），且 `delta-report.gate=PASS` |
| L4 可观测 oracle | 在用户实际感知层（页面/接口/文件/状态/消息等）断言；`verify/oracle.json.status=PASS` 且 `evidence` 路径真实存在 |

> `coverage` 必须按"分支 × 输入等价类"统计；仅有分支命中、没有输入类映射时 `gate` 不得为 PASS。
> 行覆盖率/分支覆盖率仅作辅助，不能作为 `coverage.gate=PASS` 的依据。

`coverage.gate=PASS` 才允许报告为 `success`；否则只能是 `PARTIAL/BLOCKED`。

## 差分门禁（delta）

- 按 corpus item 的 `id` 匹配 baseline/after 快照；也可用 item 的 `baseline`/`after` 显式指定；
- `comparator` 支持 `auto` / `json` / `text` / `normalized-diff` / `binary` / `sha256`，
  可按 corpus 或单个 item 指定；
- `json` 做键排序规范化；`text` 统一换行并去除行尾空白；`binary` 比较 SHA256；
- 任何未在 `allowed_deltas` 中声明的差异 → `unexpected` → `gate=FAIL`；
- 缺少快照 → `missing` → `gate=FAIL`；
- 即使 L1 目标用例通过，只要 `gate=FAIL` 就不得交付。

## 通用性边界

- 本技能不绑定任何业务对象：UI、HTTP、文件、数据库、消息、状态机都只是
  “输入 + 可观测结果”的不同形态。
- 可观测结果由项目侧适配器落成快照文件；本技能只负责比较与门禁。
- 比较方式通过 `comparator` 选择：`json/text/binary/sha256`；图片感知哈希、DB 行级 diff
  等特殊比较器属于后续适配层，不应写进本技能的业务逻辑。
- 禁止在本技能内出现某类业务对象的专用字段；业务语义只允许出现在
  `fix-contract` 的自由文本与项目自己的语料/脚本中。

## 与其它技能的协作

```text
meta-spec-bug-fix
  ├─ 阶段 3.5 → meta-spec-fix-impact validate（G3.5）
  ├─ 阶段 4   → verify-generator 按 FIC 分支生成 L1-L4
  ├─ 阶段 6   → verify-executor 产出 baseline/after，fix-impact delta + coverage
  └─ 阶段 7   → report 消费 coverage/delta 并披露未验证项
```

## 门禁

- `fix-contract.json` / `impact-matrix.json` 缺失或结构校验失败 → 阻断进入 Verify 生成；
- 阶段 4 `--require-suite` 时：分支无用例映射、用例不存在、覆盖不足 → 阻断；
- 无真实语料或 `delta-report.gate != PASS` → 阻断；
- 无 `oracle.json` 或证据路径不存在 → 阻断；
- 禁止把 `allowed_deltas` 当成“全部差异都允许”。

## 安全护栏

- 语料与快照输出前脱敏，不写入凭证、Token、个人信息；
- 差分只读采集，不修改业务数据；
- 不通过删除用例、放宽 expected、扩大 `allowed_deltas` 来通过门禁。
