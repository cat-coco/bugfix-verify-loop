# Java Verify 场景规划实验

本实验用合成的 Java 手续费服务演示了独立规则、直接调用者分析、边界展开、历史输入、实际补丁复查和冻结的 Verify Suite v1。所有样本均为教学构造。脚本和 Schema 直接取自 [skills](../../skills/)。本实验保留早期的历史输入对照。当前方案使用[在线产品功能用例库](../../docs/solution.md)选取日常回归场景。

## 阅读路径

1. [设计稿](../../docs/java-verify-plan.md)或 [PDF](../../docs/java-verify-plan.pdf) 给出设计、原有代码的诊断、运行边界与内网历史盲测方法。
2. model/issue.json 是已知根因和复现条件。business.json 是产品维护的有限决策表。prior.json 是一条模拟的既往历史样本。
3. java/Fees.java 是旧实现。Scan.java 用 JDK 的语法树与符号分析提取直接调用者和比较阈值。Serve.java 为固定两个入口提供真实本机 HTTP 接口。variants/ 只包含替换表达式。
4. planner.py 把有限输入模型、代码事实和已知样本编译为独立义务与 Suite。run_demo.py 负责编译隔离版本、启动服务、调用原版执行器、核对逐断言结果与摘要。程序只适配目录内样例，不要用它直接执行不受信任的项目或输入。
5. 下方命令生成 trial-1/ 和 trial-2/。依次看 summary.json、obligations.json、verify-suite.json 和各版本 suite/report.json。trial-2/impact-change.json 记录新阈值。两轮对应规划修订号 v1、v2，Suite schema_version 始终为 1.0。
6. check_impact.py 使用独立合成夹具探查原版差分和覆盖命令，结果以 JSON 写到标准输出。没有附带未收到的 FIC contracts，不能据此运行完整生产 validate。

## 运行结果节选

- [第一轮的 25 项验证](evidence/v1/summary.json)和[第二轮的 48 项验证](evidence/v2/summary.json)均使用原执行器。
- [补丁前后语法树的阈值差异](evidence/v2/impact-change.json)显示新增阈值 500000。
- [原版 FIC 探针](evidence/impact.json)保留了允许差异的样本缺快照和映射顺序影响 L2 的观测。

这里只收录合成实验摘要。完整基线和每次调用记录可按下方命令重新生成。

## 复现

实测 Linux、Python 3.12、jsonschema 4.26.0、OpenJDK 21。需支持 Draft 2020-12 的 jsonschema，JDK 需包含 jdk.compiler 与 jdk.httpserver 模块。使用 Python 3.10+ 和 JDK 21，在本目录执行以下命令。执行期间只需本机环回网络，无需连接企业环境。

~~~bash
python3 -B test_planner.py -v
python3 -B check_impact.py
python3 -B run_demo.py --out trial-1
python3 -B run_demo.py --out trial-2 --expand
~~~

输出目录必须尚未存在。每轮独立编译并启动各个版本，在同一轮内保持 Suite 和上下文相同。第二轮从固定示例补丁 large 重新规划，检查第一轮的 25 条定义保持不变，重新采集基线。每次进程退出 0 表示复现了预期的对照结果，其中包含故意触发的业务断言失败。不同机器的端口、耗时、摘要可能不同。

## 限制

此原型没有自动识别未知 Java 项目的全部路径。规则输入、业务适配器、入口到 URL 的映射和目标失败签名预先定义。实验固定了预期统计值以检测演示本身的回归。更换业务时应独立适配及测试。目录内 check_impact.py 的断言锁定了所收到原版的行为，修复原代码后需要把断言改成期望的保护行为。所有报告中的业务值仅用于合成示例。
