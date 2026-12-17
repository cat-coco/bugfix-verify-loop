# MetaSpec Verify 方法与离线实验

本实验用合成数据比较四种场景选择策略，只依赖 Python 标准库。

## 阅读顺序

1. 打开 [PDF](../../docs/verify-standard.pdf) 或 [Markdown](../../docs/verify-standard.md) 阅读方法，第 6、7 节为用例选择实验。
2. 查看 [示例工作簿](../../docs/templates/review-example.xlsx)，从 H1 追到 V15、V16 和 V15-A2。用 [空白模板](../../docs/templates/review-blank.xlsx) 登记新 Bug。它们是用于评审的工作表，不自动签发通过结论。
3. 查看 [评审清单](../../docs/templates/skill-review.md)，里面有人工补充卡、分角色操作清单、生成伪代码和一条独立映射记录。
4. 在 demo/ 下复现实验。只需 Python 3.9+，使用标准库。无需登录或安装依赖。

~~~bash
cd demo
python3 experiment.py
python3 experiment.py --case V15 --version M7
python3 experiment.py --case V15 --version reference
python3 experiment.py --out my-first-run
~~~

第二条命令用于展示漏验错误，预期退出码 1。第三条执行参考实现，预期退出码 0。批量实验命令返回 0 表示观察到了预设的对照结果，包含有意触发的失败。--out 必须指向未存在的目录，每次使用新目录名。

## 复核结果

- design.json 给出假设、来源和期望。model.py 模拟保存操作、原始错误、参考实现与八种错误修复。experiment.py 根据限定维度构造输入及对照，逐条执行 A1 提示、A2 请求数、A3 模拟存储值。
- sample/cases.json 是 18 条场景的输入与预期。sample/summary.json 包含分组、各实现的失败断言、程序摘要及幸存的错误实现。sample/evidence.json 包含各组每次观测结果。
- S0 只检查一条冲突场景。S1 用四组两两组合及其合法对照，另加空列表和跨行场景。S1H 在 S1 上加 H1 指定组合与合法对照。S2 在限定子空间内穷举八组组合，并保留对照与边界。
- 试运行 V01 + M5，查看为什么只检查提示与存储状态不够。再运行 V15 + M7 和 V16 + M7，查看一个三条件错误怎么被特定场景检出。

## 边界

本实验的输入均为教学合成数据，错误实现为手工构造。未连接真实项目、SIT、浏览器、下游、数据库或实际 Verify CLI。实验程序有固定的实验预期和自检，只用于演示选择策略与断言强度。适配业务时需要独立的预期依据、真实脱敏回放、用户最终可观测证据，以及对照实际 Schema 的工具集成测试。
