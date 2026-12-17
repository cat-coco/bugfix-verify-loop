# bugfix-verify-loop

**定位根因后，怎样自动生成 Verify，同时验证原缺陷并发现修复引入的回归？**

本仓库记录 Bug 的复现、修复和验证过程，并用可复现实验研究这个问题。

建议先读[整体方案](docs/solution.md)，再看[如何从两条自然语言用例补全接口请求、找到可用数据并核对原币种](docs/request-data-oracle.md)。日常回归从产品功能用例库选取，支持人工指定范围。历史缺陷用于离线评估。

## 修复流程

1. 复现问题，记录用户操作、输入、期望和实际失败特征。
2. 从根因、业务规则和调用路径建立修复影响契约，分别列出允许改变与必须保持的行为。
3. 从功能用例库选取回归场景，补充边界、反例与副作用检查。为每项绑定可执行断言和独立预期。
4. 在原版本验证能检出目标缺陷。修复后复查实际改动，发现新增影响时扩充计划并重新采集基线。
5. 在修复版本执行相同计划，逐项检查业务结果、差分与证据，记录缺口及剩余风险。

## 仓库导航

| 内容 | 入口 |
| --- | --- |
| 6 份原始 Skill、两个 Python 脚本及 Verify Suite v1 Schema | [原件索引与缺失依赖](skills/README.md) |
| 从根因到 Verify 的规划和覆盖检查 | [当前方案](docs/solution.md) · [请求、数据与原币种判定](docs/request-data-oracle.md) |
| 功能平台目录、核算方案前端用例与两条追溯后端用例 | [目录与前端](examples/product-cases/) · [后端](examples/currency-trace/cases.md) |
| 对话中提供的两套 Suite JSON | [Executor 示例](examples/verify-v1-review/example-1.json) · [Generator 示例](examples/verify-v1-review/example-generator.json) |
| Verify 完整性方法试行稿 | [Markdown](docs/verify-standard.md) · [PDF](docs/verify-standard.pdf) |
| Java 影响分析、FIC 探针与验证实验 | [早期设计稿](docs/java-verify-plan.md) · [PDF](docs/java-verify-plan.pdf) · [实验代码](examples/java-verify-lab/) |
| 团队模板 | [空白工作簿](docs/templates/review-blank.xlsx) · [填写示例](docs/templates/review-example.xlsx) · [评审清单](docs/templates/skill-review.md) · [漏检复盘](docs/case-intake.md) |

早期设计稿和 Java 实验保留了历史样本参与场景选择的对照。当前选例策略以[整体方案](docs/solution.md)为准。功能平台示例只保留业务相关字段，省略人员编号、内部 URI 等元数据。

## 快速运行

从仓库根目录运行，需要 Python 3.10+。建议使用独立虚拟环境。

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 examples/currency-trace/test_sample.py
python3 examples/currency-trace/demo.py
```

默认使用临时目录。两种展示模式共用断言脚本，分别给出判定。正常数据两条均为 `PASS`，只覆盖某一模式的币种时对应项为 `FAIL`，没有数据权限时两条均为 `BLOCKED`。演示进程退出 0 表示这些预设结果都已复现。

## 实验与限制

| 可复现实验 | 本地结果 | 边界 |
| --- | --- | --- |
| [币种追溯](examples/currency-trace/) | 10 项测试通过，4 组回放符合预期 | 仅支持给定措辞和合成数据，未调用 EFM |
| [Suite v1 静态检查](examples/verify-v1-review/) | 复现 6 类 Schema 可以接受、独立映射能识别的缺口 | 示例 JSON 含占位命令和项目路径，未执行其中的业务命令 |
| [场景选择](examples/verify-toolkit/) | 两两组合检出 7/8 个预设错误实现，补充关键组合后检出 8/8 | 合成模型的结果，不代表实际业务检出率 |
| [Java 场景规划](examples/java-verify-lab/) | 12 项测试通过，两轮计划含 25 和 48 项，均拦截了受测错误修复，参考修复通过 | 需 JDK 21，使用本机临时 HTTP 服务和示例规则 |

当前仓库包含原始资料、设计方案和可复现实验。在线用例平台、企业 Java 项目、授权数据源与真实环境尚未接入，完整的环境准备和 FIC 校验依赖也未提供。请只在可信环境执行经过核查的 Suite，原执行器可以启动本地命令。
