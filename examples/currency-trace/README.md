# EXL040203 ｜两条币种追溯用例的 Verify 离线样例

本例把同一目录下的两条自然语言用例转换为两个独立的 Verify，复用同一个 Python 断言脚本。样例只读取本地 JSON，不接触 EFM、测试平台或登录凭证。运行时直接使用仓库里的[执行器](../../skills/meta-spec-verify-executor/scripts/run_verify.py)和 [Schema](../../skills/meta-spec-verify-executor/references/verify-suite.schema.json)。真实系统的接入思路见[请求、数据与原币种判定](../../docs/request-data-oracle.md)。

## 快速运行

需要 Python 3.10+ 和支持 Draft 2020-12 的 jsonschema。实测 Python 3.12 和 jsonschema 4.26.0。进入本目录，运行以下命令。指定的输出目录要尚未创建。

~~~bash
python3 demo.py result-01
python3 test_sample.py -v
python3 convert.py cases.md --out my-plan
~~~

- demo.py 从精简后的 cases.md 生成场景，再用原始 run_verify.py 对四组合成观测执行 validate 和 run。总命令退出 0 代表对照实验符合预期，包含特意触发的失败。结果在 result-01/summary.json，各组证据在对应的 suite/evidence/<用例ID>/currency-check.json。
- test_sample.py 检查空结果、行丢失、币种互换、重复键、请求前提、导出格式等十项行为。
- convert.py 导入单个叶目录，输出 case-plan.json 和两个回归条目的 regression-fragment.json。未匹配的表述标为 REVIEW，返回 2。本例只实现这两条用例所属的固定措辞模板，其他用例不能据此批量判定通过。

## 两条用例与业务假设

| 用例编号 | displayType | 独立判定 |
|---|---|---|
| EXL040203_096 | INSERT_ROW | 检查新增行追溯返回的每条来源币种 |
| EXL040203_097 | NEW_SHEET | 检查新增 sheet 追溯返回的每条来源币种 |

本例假设“Currency 不处理”表示每一条返回的来源记录都保留其原币种。假设测试样本具有稳定唯一键，能取得完整预期来源集合。示意数据用 CNY 作为默认币种，USD 作为非默认请求币种，EUR、JPY 作为两条来源的原币种。实际系统需要确认 DefaultCurrency 是保留字、配置代码还是其他语义，确认返回值是否为每行原币种。若表示应保留请求维度，需替换预期规则。

独立来源样本在 examples/oracle/，合成观测在其余 examples/ 子目录。source_key、currency、business_success 等均为本例的统一回放字段，没有假设它们就是 EFM 的 JSON 路径。脚本逐键匹配，返回顺序变化允许通过，空行集、缺字段、行丢失或某一行币种错误不能通过。没有取全分页、没有权限、样本不能区分强制覆盖等记录为 BLOCKED。本例的来源集合要求只适用于预先圈定的完整数据集。若实际允许聚合、重复或动态过滤，应先按真实业务确定复合键、行粒度及适用的数据范围。

## 接到企业用例库时的边界

- 自动化类型和可自动化用例均为 false。只生成候选，不改写平台，不自动开启在线执行。平台曾经 Passed 不复用为本次证据。按平台口径确认是否有禁止自动化的业务约束。
- 生成的 regression-fragment.json 是 `verifies` 数组的合并片段。两条默认均为 regression，需并入已有真实必选 fix 的 Suite。v1 规定独立 Suite 必须有必选 fix。为演示原执行器，demo.py 另设一个纯合成的 INSERT_ROW 覆盖币种缺陷，将 096 仅在演示 Suite 中设为 fix。勿复制此角色到真实任务。
- 运行目录应包含 check_currency.py。env.python 为 Python 可执行文件路径，config.fixtures、config.observations 为样本和观测目录相对于项目根的路径。每个目录下按用例编号命名 JSON。回放时每个数据集必须有独立编号。生产环境还应绑定 run、版本、采集时间和证据摘要。
- 断言脚本退出码 0 为通过，1 为行为不符，2 为前提或证据不足。原始执行器把非零退出按断言未通过处理，需从 currency-check.json 区分 FAIL 与 BLOCKED。不同合成观测组使用独立上下文，不能当作实际 Bug 的前后双态签收。
- 要接真实接口，内网侧按一次接口契约绑定请求方法、完整报文、币种取值、权限与会话获取、两种返回结构、分页及来源业务键。独立预期可以来自授权测试数据快照或权威数据查询。不能把待测响应复制到原始币种表。真实认证信息留在内部环境。若要验证“内部没有调用换算路径”，还需附调用链或相关日志，单靠结果相同无法证明。

## 离线结果

| 模拟观测 | 096 | 097 |
|---|---|---|
| 来源币种保持不变，顺序翻转 | PASS | PASS |
| 仅新增行中一条记录改成 USD | FAIL | PASS |
| 仅新增 sheet 中一条记录改成 USD | PASS | FAIL |
| 缺少数据权限 | BLOCKED | BLOCKED |

可先查看 generated/summary.json 和 generated/plan/case-plan.json。cases.md 只保留本例相关字段，省略原始导出中的人员、空白元数据等。通用接入时优先从平台 API 取稳定 ID、全路径、用例内容、版本及自动化约束，避免靠重复标题猜目录层级。
