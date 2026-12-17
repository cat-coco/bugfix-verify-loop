# Bugfix Verify Loop · 对话记录

> 按对话顺序收录 14 轮问答。第 1–12 轮未能找回助手答复原文，各轮分别标明可核实的记录、文档摘录或整理内容。第 13 轮保留答复原文，第 14 轮记录本次归档。
>
> 用户提问保留原措辞。粘贴的 JSON 和用例调整了排版，人员编号、内部 URI 和需求关联编号已隐去。9 个附件通过链接指向原始提交。

<details>
<summary>按轮次跳转</summary>

- [01　设置云环境](#turn-01)
- [02　创建 README 和 main 分支](#turn-02)
- [03　阅读六个 Skill，理解修复流程](#turn-03)
- [04　怎样判断生成的 Verify 足够完整](#turn-04)
- [05　核对 Schema 和两套 Verify Suite 示例](#turn-05)
- [06　提供 run_verify.py，还需要什么材料](#turn-06)
- [07　修复原问题后又引入了新问题](#turn-07)
- [08　把日常回归来源改为产品功能用例库](#turn-08)
- [09　自然语言的功能用例能转成可执行脚本吗](#turn-09)
- [10　如何从约四万条功能用例里选择回归范围](#turn-10)
- [11　把两条币种追溯用例变成 Verify](#turn-11)
- [12　怎样补齐请求报文、找到真实数据、知道原来的 Currency](#turn-12)
- [13　把原始文件和方案推送到 main](#turn-13)
- [14　在独立的 dev 分支保存聊天问答](#turn-14)

</details>

<a name="turn-01"></a>

## 01　设置云环境

**用户**

```json
{"repositories":[{"repository_id":"github-1500073526","name":"cat-coco/bugfix-verify-loop","ref":"main"}]}
```

使用 $cloud-environment-onboarding:setup 来设置此云环境

**助手 · 原文缺失，附后续记录**

这一轮没有留存可核对的答复原文。后续的仓库提交记录显示，在云环境中可以访问 `cat-coco/bugfix-verify-loop` 并向 GitHub 推送提交。

---

<a name="turn-02"></a>

## 02　创建 README 和 main 分支

**用户**

创建一个readme文件，并创建一个main分支

**助手 · 原文缺失，附提交记录**

`main` 分支的[首次提交](https://github.com/cat-coco/bugfix-verify-loop/blob/7f91f2b293e4b56a902a8d1c0455dd749fb06dbb/README.md)中包含以下 README。

```markdown
# bugfix-verify-loop

本仓库用于记录 Bug 的复现、修复和验证过程。

## 修复流程

1. 记录复现步骤、预期结果和实际结果。
2. 添加能复现问题的回归测试，确认修复前测试失败。
3. 修复问题，重新运行回归测试和相关测试。
4. 记录验证命令和结果，方便其他人复查。
```

---

<a name="turn-03"></a>

## 03　阅读六个 Skill，理解修复流程

**用户**

我把我这个bugfix项目的关键skill内容都发给你了，其中meta-spec-env skill我没有发，因为我本地环境和你不一样，所以我没有发给你。  另外就是每个skill我只发送了skill.md给你，其他一些refrence和scripts config相关的我暂时没有发给你。 你想阅读下改项目。 谈谈你对这个项目的认识。

附件　[meta-spec-bug-fix/SKILL.md](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/skills/meta-spec-bug-fix/SKILL.md) · [meta-spec-reproduce/SKILL.md](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/skills/meta-spec-reproduce/SKILL.md) · [meta-spec-verify-generator/SKILL.md](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/skills/meta-spec-verify-generator/SKILL.md) · [meta-spec-verify-executor/SKILL.md](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/skills/meta-spec-verify-executor/SKILL.md) · [meta-spec-fix-impact/SKILL.md](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/skills/meta-spec-fix-impact/SKILL.md) · [meta-spec-bugfix-report/SKILL.md](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/skills/meta-spec-bugfix-report/SKILL.md)

**助手 · 据资料整理**

这套流程把复现、定位根因、确认方案、设计验证、修改代码、执行验证和报告串起来。修复方案确定后，要先说明允许改变什么、哪些行为必须保持，再准备能在修复前后运行的验证。

其中 `meta-spec-bug-fix` 负责编排，`meta-spec-reproduce` 记录实际故障。`meta-spec-fix-impact` 把可能受影响的行为列出来，`meta-spec-verify-generator` 把它们转成可执行检查，`meta-spec-verify-executor` 收集运行证据。最后由 `meta-spec-bugfix-report` 汇总结果。

这轮提供的是 Skill 说明。环境适配、脚本和契约文件的实际能力还需要单独核对。

资料　[编排 Skill 的阶段总览](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/skills/meta-spec-bug-fix/SKILL.md)

---

<a name="turn-04"></a>

## 04　怎样判断生成的 Verify 足够完整

**用户**

我认为整个项目当前比较核心的是这3个skill，特别是Verify生成的完整不完整，根据影响或者业务知识  或者人工补充的内容生成可执行验证的Verify。你是否可以出具一个可行的标准方法论？

| `meta-spec-fix-impact` | 修复契约设计者 | 定义允许改变什么、必须保持什么 |
| --- | --- | --- |
| `meta-spec-verify-generator` | 验证设计者 | 将业务诉求和修复契约转换为可执行验证 |
| `meta-spec-verify-executor`  在真实环境执行验证并产生结果 | | |

**助手 · 方法文档摘录**

> 评审时先问一句，什么样的错误修复仍可能通过这套 Verify？把答案变成一个反例，再看哪条断言能拦住它。

完整性需要先划定范围。团队应能说清楚本次检查了哪些来源、哪些行为可能受影响、哪些错误实现可以被识别，以及哪些风险仍未知。所有已声明用例都通过，也不能排除契约本身漏掉了业务规则。

**三个 Skill 的交接标准**

| 负责人 | 必须回答的问题 | 交给下一步的材料 |
|---|---|---|
| `meta-spec-fix-impact` | 哪些行为应变，哪些必须保持？哪些规则还没有依据？ | FIC、影响矩阵、来源记录、真实语料与待确认项 |
| `meta-spec-verify-generator` | 哪个具体输入能暴露错误？如何观察和判定？ | 用例、独立预期、可执行断言、追溯关系与未覆盖项 |
| `meta-spec-verify-executor` | 用例是否真正触发了目标路径？结果能否被复查？ | 两个版本的逐断言结果、实际证据、差分与覆盖结论 |

**先分清四个问题**

1. **范围是否充分**　用业务规则、调用路径和人工反例分别盘点，交叉寻找遗漏。
2. **用例是否齐全**　从已确认的验证义务推导应测集合，逐条检查能否找到断言。
3. **断言是否有效**　检查原缺陷能否被准确检出，再尝试几种看似合理的错误修复。
4. **证据是否可信**　检查真实执行、代码版本、输入、断言、观察窗口与当次证据是否一致。

资料　[Verify 生成与完整性验收方法](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/docs/verify-standard.md)

---

<a name="turn-05"></a>

## 05　核对 Schema 和两套 Verify Suite 示例

**用户**

我给你提供一下，现有Verify generator和execute skill内中的一些refrence schema，看是否对方案有帮助。

附件　[verify-suite.schema.json](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/skills/meta-spec-verify-executor/references/verify-suite.schema.json)

<details>
<summary>展开第一份 Verify Suite JSON</summary>

```json
{
  "schema_version": "1.0",
  "suite_id": "BUG-001",
  "description": "示例协议，需替换为真实项目的路径和测试数据",
  "verifies": [
    {
      "id": "V001",
      "name": "报表查询接口修复验证",
      "category": "fix",
      "required": true,
      "timeout_seconds": 30,
      "oracle": "预置测试数据及原始缺陷验收规则",
      "verify": {
        "type": "http",
        "request": {
          "method": "POST",
          "url": "{env.backend_url}/api/report/query",
          "body": {
            "company": "A001",
            "period": "2026-10"
          }
        },
        "pass": [
          {
            "target": "status_code",
            "op": "eq",
            "expected": 200
          },
          {
            "target": "json.code",
            "op": "eq",
            "expected": 0
          },
          {
            "target": "json.data.amount",
            "op": "eq",
            "expected": "{config.expected_amount}"
          }
        ],
        "checks": [
          "接口返回成功",
          "金额与独立 fixture 一致"
        ]
      }
    },
    {
      "id": "V002",
      "name": "报表刷新UI验证",
      "category": "regression",
      "required": true,
      "timeout_seconds": 120,
      "oracle": "预置测试数据及原始缺陷验收规则",
      "verify": {
        "type": "playwright",
        "cmd": [
          "python",
          "examples/report_refresh.example.py",
          "--base-url",
          "{env.frontend_url}"
        ],
        "pass": [
          {
            "target": "exit_code",
            "op": "eq",
            "expected": 0
          }
        ],
        "checks": [
          "查询条件变更后展示新数据",
          "不展示旧数据"
        ],
        "artifacts": [
          "examples/report_refresh.example.py"
        ]
      }
    },
    {
      "id": "V003",
      "name": "代码变更范围检查",
      "category": "constraint",
      "required": true,
      "timeout_seconds": 30,
      "oracle": "项目既有质量检查规则",
      "verify": {
        "type": "script",
        "cmd": [
          "python",
          "examples/check_amount.py"
        ],
        "pass": [
          {
            "target": "exit_code",
            "op": "eq",
            "expected": 0
          }
        ],
        "checks": [
          "改动范围未超过阈值",
          "公共接口未被破坏",
          "没有弱化断言或跳过测试"
        ],
        "artifacts": [
          "examples/check_amount.py"
        ]
      }
    },
    {
      "id": "V004",
      "name": "相关单元测试",
      "category": "regression",
      "required": true,
      "timeout_seconds": 300,
      "oracle": "预置测试数据及原始缺陷验收规则",
      "verify": {
        "type": "command",
        "cmd": [
          "python",
          "-c",
          "print('ut ok')"
        ],
        "pass": [
          {
            "target": "exit_code",
            "op": "eq",
            "expected": 0
          }
        ],
        "checks": [
          "指定 UT 非空且通过"
        ]
      }
    }
  ]
}
```

</details>

Verify generator的example json

<details>
<summary>展开第二份 Verify Suite JSON</summary>

```json
{
  "schema_version": "1.0",
  "suite_id": "BUG-001",
  "description": "示例协议，需替换为真实项目的路径和测试数据",
  "verifies": [
    {
      "id": "V001",
      "name": "报表查询接口修复验证",
      "category": "fix",
      "required": true,
      "timeout_seconds": 30,
      "oracle": "预置测试数据及原始缺陷验收规则",
      "verify": {
        "type": "http",
        "request": {
          "method": "POST",
          "url": "{env.backend_url}/api/report/query",
          "body": {
            "company": "A001",
            "period": "2026-10"
          }
        },
        "pass": [
          {
            "target": "status_code",
            "op": "eq",
            "expected": 200
          },
          {
            "target": "json.code",
            "op": "eq",
            "expected": 0
          },
          {
            "target": "json.data.amount",
            "op": "eq",
            "expected": "{config.expected_amount}"
          }
        ],
        "checks": [
          "接口返回成功",
          "金额与独立 fixture 一致"
        ]
      }
    },
    {
      "id": "V002",
      "name": "报表刷新UI验证",
      "category": "regression",
      "required": true,
      "timeout_seconds": 120,
      "oracle": "预置测试数据及原始缺陷验收规则",
      "verify": {
        "type": "playwright",
        "cmd": [
          "python",
          ".metaspec/verify/BUG-001/scripts/report_refresh.py",
          "--base-url",
          "{env.frontend_url}"
        ],
        "pass": [
          {
            "target": "exit_code",
            "op": "eq",
            "expected": 0
          }
        ],
        "checks": [
          "查询条件变更后展示新数据",
          "不展示旧数据"
        ],
        "artifacts": [
          ".metaspec/verify/BUG-001/scripts/report_refresh.py"
        ]
      }
    },
    {
      "id": "V003",
      "name": "代码变更范围检查",
      "category": "constraint",
      "required": true,
      "timeout_seconds": 30,
      "oracle": "项目既有质量检查规则",
      "verify": {
        "type": "script",
        "cmd": [
          "python",
          ".metaspec/scripts/bugfix_scope_check.py",
          "--baseline",
          "{state.baseline.commit}",
          "--max-files",
          "{config.max_changed_files}"
        ],
        "pass": [
          {
            "target": "exit_code",
            "op": "eq",
            "expected": 0
          }
        ],
        "checks": [
          "改动范围未超过阈值",
          "公共接口未被破坏",
          "没有弱化断言或跳过测试"
        ],
        "artifacts": [
          ".metaspec/scripts/bugfix_scope_check.py"
        ]
      }
    },
    {
      "id": "V004",
      "name": "相关单元测试",
      "category": "regression",
      "required": true,
      "timeout_seconds": 300,
      "oracle": "预置测试数据及原始缺陷验收规则",
      "verify": {
        "type": "command",
        "cmd": [
          "mvn",
          "test",
          "-Dtest=ReportQueryServiceTest",
          "-DfailIfNoTests=true"
        ],
        "pass": [
          {
            "target": "exit_code",
            "op": "eq",
            "expected": 0
          }
        ],
        "checks": [
          "指定 UT 非空且通过"
        ]
      }
    }
  ]
}
```

</details>

**助手 · 协议分析文档摘录**

**结论**　保留现有 v1 执行协议。先从业务规则和影响分析建立独立的应测清单，生成后通过用例 ID 和具体断言核对，再使用本次运行证据确认。Schema 负责结构校验。它本身无法判断原本应该有哪条金额断言。

| 静态变更 | 原始 Schema 结果 | 推荐检查 |
|---|---|---|
| 仅有的必选 fix 变成可选 | 拒绝 | 保留现有 contains |
| HTTP 移除状态码检查、进程将 0 换为 1 | 分别拒绝 | 保留现有类型分流 |
| 用例新增 branch_id、断言新增 assertion_id | 分别拒绝 | 原有 FIC 和外部映射承载扩展字段 |
| 重复用例 ID | 接受 | 建立索引前校验唯一性 |
| 必选 fix 缺少 oracle 和 baseline_evidence | 接受 | 对照 Skill 约定，另检依据有效性及独立性 |
| 只保留状态码存在、或保留金额说明却删除金额断言 | 分别接受 | 按具体场景匹配业务目标、运算符及预期 |
| Playwright 删除 artifacts | 接受 | 确认实际脚本及相关依赖已纳入冻结范围 |
| 增加到 101 条不同 ID 用例 | 拒绝 | 超预算时列明缺口，规划分组与汇总，禁止静默截断 |

这里的“接受”只指原始 JSON Schema。此实验未检查 run_verify.py validate、占位符解析、路径限制、脚本实现与报告格式。执行器可能另有保护。

V002 需证实前后两组数据可区分，触发刷新后新数据出现且旧数据消失。V003 的三项说明分别需要范围、接口兼容、测试约束的证据。V004 的打印命令只是占位示范。Maven 版本应核验当次 JUnit/Surefire 报告、指定测试类、实际执行数、失败和跳过数。exit_code 仅说明进程结果，脚本仍可能已实现充分断言，需要检查脚本和报告后裁定。

资料　[Verify Suite v1 与完整性方法的对接](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/examples/verify-v1-review/README.md)

---

<a name="turn-06"></a>

## 06　提供 run_verify.py，还需要什么材料

**用户**

run_verify.py我也给你提供。你看我还需要提供哪些内容给你，我都可以提供给你，以便你能够更加清晰的了解当前项目，和当前项目正在遇到要攻克的技术难题。

附件　[run_verify.py](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/skills/meta-spec-verify-executor/scripts/run_verify.py)

**助手 · 复盘清单摘录**

选一个最能说明当前难题的案例。直接用原始记录即可，未知处留空，不需要先补齐流程或重新生成用例。若流程卡住，提供卡住前最后的产物即可。

**1　问题与时间线**

- 最希望解决的技术困难（用一句话描述）
- 当时给 Agent 的原始 Bug 描述、复现方式和验收要求
- 当时能够查到的业务规则、输入样本、人工补充，以及 Agent 实际拿到的内容
- 本来应该怎样，实际怎样，工具给出了什么结论
- 第一次漏掉的具体输入或步骤、预期输出、实际输出
- 事后如何发现，后来才获得了什么规则或证据，人工做了哪些调整
- 理想方案将来应该自己发现什么、何时应向业务人员确认、怎样判断它有改善

**2　优先附首次运行的原始产物**

- solution/fix-contract.json、solution/impact-matrix.json
- verify/verify-suite.json、该例引用的验证脚本和脱敏后的预期数据
- fix/diff.patch 或受影响分支对应的最小代码片段
- 基线和修复后各自的 suite/report.json，能标明两者关系的 run ID 或执行命令
- 若有，补 verify/impact-analysis.md、coverage.json、oracle.json、delta-report.json 及对应的 runs/<id>/result.json
- 首次产物和后续人工补测版本请分开。若只能提供当前版本，注明哪些是后来补的。

**3　工具实现与生成方式**

- fix_impact_cli.py 及本地依赖模块，优先 validate、coverage、delta
- Generator 实际使用的模板、references、规则配置、业务知识查询结果样例。若只有 SKILL.md 驱动模型直接生成，说明这一点即可。
- 串联修复前后两次执行、比对冻结摘要、判定失败原因及汇总门禁的代码或操作规程。若由 Agent 手工衔接，提供实际命令和可见输出。

**脱敏与提交**

按原目录压缩或分次粘贴均可。请移除凭据、Cookie、会话状态、真实身份信息及内部地址。脱敏后保留字段类型、相等或不等关系、边界、顺序和跨文件 ID 关联。无需上传环境变量全集、原始数据库或整个业务仓库。

资料　[一次 Verify 漏检或误判的复盘材料](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/docs/case-intake.md)

---

<a name="turn-07"></a>

## 07　修复原问题后又引入了新问题

**用户**

fix_impact_cli.py的代码我已提供。关于真实漏测的案例，由于信息保密，我不能提供代码和产物给你，只能告诉你现象，就是修复后，bug是修复了，但是引入了新的bug。 当前修复没有考虑充分。另外我认为当前最能的是，找到代码问题根因后，怎么生成场景充分的Verify，既能修复bug又不引入新的问题，Verify应该要怎么生成。关于其他的问题我统一回答下① 当前**Verify 是完全依靠 LLM 阅读 SKILL.md 后自由生成** ，加部分提示词约束需要生产的更完整。 我希望是有一个**程序化的生成、规划、覆盖检查机制**  。**项目最终服务于特定企业内部业务系统，但还是希望建设一个相对通用的 Bugfix 框架（后端技术栈是java技术栈）**  。

2. **业务人员不愿意在 Verify 生成阶段参与评审和补充**，但是产品可以提前准备所需要的业务知识或规范。3. **我希望 AI 最终能够自主发现绝大多数验证场景 4、已经有大量历史 Bug 和历史修复记录可以作为评估样本**  **5、既要减少人工介入 又要修复成功率和验证完整度。**

附件　[fix_impact_cli.py](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/skills/meta-spec-fix-impact/scripts/fix_impact_cli.py)

**助手 · Java 设计稿摘录**

**先确定本次允许改变的行为，再系统地寻找最容易受到误伤的相邻行为。** 每条规则至少要回答“哪些输入上应当变化”“哪些看起来很像但必须保持”“如何在最终结果中识别错误”。增加提示词可以帮助列出候选，覆盖分母由独立的程序和可追溯的业务输入建立。

将场景分为三类，执行时分别判定。

| 类别 | 预期依据 | 基线 | 候选修复 |
|---|---|---|---|
| 目标行为 | 有效产品规则、已核准样例及复现签名 | 命中指定业务失败，输入、路径、关键前提同时匹配 | 满足独立预期 |
| 保持行为 | 已确认的规则、不变量或被证实正确的历史行为 | 通过 | 继续通过，禁止额外副作用 |
| 未知行为 | 缺规则、规则冲突、路径或观测点不可用 | 记录，不能计通过 | 报告具体缺口，关键项阻断，不能自动更新期望 |

发现未知业务行为时，优先在内部查同版本规则、已验收案例、相邻接口契约、历史工单和自动化测试。仍无可靠依据时可做只读差分或变形测试，作为风险线索。不能自动将旧实现输出升格为权威答案。按业务域、版本和冲突条件把缺口去重入队，供产品批量维护。可自动验证的部分继续执行，避免每个 Bug 都要实时问产品。原有涉及写数据、授权及方案确认的约束保持独立。

企业普通通道刚好达标时应免手续费。一个补丁同时把企业加急通道也免了。原始 Bug 用例变绿，业务仍然受损。把“只变更加急标志，其他条件不变”编进场景选择程序，就可以自动构造这个反例。

<details>
<summary>展开原版脚本探针和 Java 合成实验记录</summary>

**实际探针。** 原版 CLI 将允许变化的 R1 缺快照判为 PASS，将 R1 费用和归属人同时变化也判为 PASS。另一探针将同一分支、输入类的三个映射排序改变，L2 从 PASS 变为 FAIL。失败项是未单列为 negative 的必选 boundary。该探针故意不提供 L4，整体 coverage 两次都失败。原执行器的必选失败门禁仍有效。未收到 FIC 的 contracts 目录，未实测其完整 validate 或 G7。

样例为合成的手续费业务，计量单位为分。产品规则为企业普通通道满 10000 分免手续费，其他交易收取 60 分。旧代码使用严格大于，刚好达标时出错。示例程序没有接入企业数据。

- 读取故障根因 Fees.fee。用 JDK Compiler Tree API 与符号解析在单个 Java 文件中找出 preview、settle 两个直接调用入口和比较常量 10000。
- 组合两个入口、三个金额边界、两类客户、两种通道，生成 24 条。复现与网格输入相同时合并来源。加入一条历史模拟样本，得到 25 条。核对 HTTP 状态、业务码、费用、净额四个真实响应字段。
- 锁定计划后，通过原版 run_verify.py 对实际启动的本地 Java HTTP 服务执行相同 Suite。四个实现独立编译、启动、停止。第一轮的目标是发现“复现已通过但仍引入回归”的候选版本。

| 实现 | 仅原始复现 | 24 条组合中的失败 | 25 条含历史样本的失败 |
|---|---|---|---|
| 原版本 | 失败 | 2 | 2，V001、V019 |
| 错误修复 A，等于门槛时误免企业加急费用 | 通过 | 2 | 2，V008、V020 |
| 错误修复 B，新增大额无条件减免 | 通过 | 0 | 1，V025 |
| 参考修复 | 通过 | 0 | 0 |

前三个统计列来自同一次 25 条 Suite 中对应子集。每条请求为无状态查询。第二轮从错误修复 B 的语法树识别新增阈值 500000。追加 499999、500000、500001 三个金额下的组合，去重后增加 23 条，原 25 条执行定义不变。新 Suite 重新采集基线。原版本失败 2 条，错误修复 B 失败 12 条，参考修复 48 条全部通过。这里 12 指违反预期的场景数量，同一个错误可影响多个场景。

**适用边界。** 这是一个用于检验设计取舍的样例。Java 扫描只覆盖单文件直接调用和指定形态的整数比较。入口路由、预置规则、初始失败签名、输入域、业务观测和模板由示例预先提供。没有实现通用 Java 全链路分析、企业知识抽取、实库数据构造、历史检索平台或完整 FIC 审计。为使实验可复查，模拟响应使用了 --include-assertion-values；企业数据默认不要记录敏感原值。成功仅说明样例通过，不能证明没有其他回归。

</details>

资料　[从 Java 根因到可执行 Verify](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/docs/java-verify-plan.md)

---

<a name="turn-08"></a>

## 08　把日常回归来源改为产品功能用例库

**用户**

我想和你再次填了下根因找到后，Verify 究竟应该怎么生成？。其中关于你刚才的Step 5：召回历史缺陷场景。 我认为要改下，改成产品侧提供产品功能测试用例库，人工可以指定AI需要回归哪些用例，让AI去挑选出来，而不是根据历史缺陷召回，因为同一个代码，老是出bug的概率不是很高 。你可以出整体方案和思路，我觉得没有问题后，你再输出详细方案和验证。可以不着急验证。

**助手 · 据资料整理**

把第 5 步改为从产品功能用例库选择回归场景。历史缺陷与修复记录保留给离线评估，用来检查新流程能否拦住过去漏掉的错误补丁。

根因确定后，先从代码找出受影响的入口、业务分支和输出，再用产品规则区分应改变和应保持的行为。明确指定的用例全部列入。只指定特性时，让 AI 在该范围内按本次影响选例，逐条说明理由。

功能库可能缺少恰好触发某个条件的边界值。对这些缺口，依据修复影响契约生成反例和对照，再把必测项逐条绑定到脚本和断言。修改代码后，还要检查实际补丁是否引入了计划之外的新条件。

资料　[根因定位后的整体方案](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/docs/solution.md)

---

<a name="turn-09"></a>

## 09　自然语言的功能用例能转成可执行脚本吗

**用户**

1、当前产品功能测试用例库已经有平台在线维护，后期可以调用API获取。 2、我们的用例是按产品功能特性/子特性/前端、后端  权限这种层级方式组织的。每个功能用例用自然语言描述的，我给个示例给你。另外我也想知道这种自然语言的功能测试用例，是否可以转换成可执行验证的Verify脚本。 功能测试用例示例：

<details>
<summary>核算方案 · 前置条件、测试步骤与预期结果</summary>

```text
前置条件:
1.测试环境已部署完毕，核算方案及重分类模板功能正常运行。
2.已拥有具备核算方案配置权限的测试账号。
3.系统已通过lookup配置了集团岛和法人岛的下拉选项数据（集团岛配置：Entity-实体,ICP-往来方 和 Entity-实体,Custom5-自定义维5；法人岛配置：Entity-实体,ICP-往来方）。

测试步骤:
1.使用具备配置权限的账号登录系统，进入核算方案配置页面
2.点击“新增”按钮，进入新增核算方案/重分类模板界面
3.在重分类模板行中，勾选“处理层级”为“共同父级”
4.观察“共同父级判断维度”字段的默认显示值
5.点击“共同父级判断维度”下拉框，查看下拉选项列表及编码+名称联动显示情况
6.不修改默认值，填写其他必填项后保存模板，再次进入该模板编辑页面查看“共同父级判断维度”字段值

预期结果:

1.成功登录系统，正常进入核算方案配置页面
2.成功进入新增重分类模板界面，界面展示相关配置项
3.勾选“共同父级”后，界面成功渲染出“共同父级判断维度”字段
4.“共同父级判断维度”字段正确显示默认值为“Entity-实体,ICP-往来方”
5.下拉框展开正常，若当前为集团岛，选项包含“Entity-实体,ICP-往来方”和“Entity-实体,Custom5-自定义维5”；若当前为法人岛，选项仅包含“Entity-实体,ICP-往来方”；选项均支持编码+名称联动显示
6.保存成功，再次进入编辑页面时，“共同父级判断维度”字段依然正确显示为“Entity-实体,ICP-往来方”
```

</details>

**助手 · 据资料整理**

可以。这个例子里，一条产品用例要生成两组执行条件。集团岛的“包含”和法人岛的“仅包含”对应不同的断言。

将 `Entity-实体,ICP-往来方` 记为选项 A，`Entity-实体,Custom5-自定义维5` 记为选项 B。逗号在单个选项内部，解析时按实际下拉项节点取值。

| 场景 | 必须验证的页面结果 | 保存后的核验 |
| --- | --- | --- |
| 集团岛 | 字段出现并默认选中 A，列表包含 A、B，各自的编码与名称匹配 | 不改默认值，按保存返回的模板 ID 重开，选中值仍为 A |
| 法人岛 | 字段出现并默认选中 A，列表恰好只有 A | 同样按模板 ID 重开，选中值仍为 A |

执行前通过实际会话、权限和 lookup 数据验证所在岛。保存前限定隔离测试空间和清理策略。重新加载页面后还要确认编辑的是同一条记录。如果产品另有“默认值必须持久化”的规则，可增加详情接口或存储断言，避免页面回填掩盖未保存的问题。

此处只描述执行计划。页面定位器、测试账号、测试空间和清理接口未绑定，无法据此签发 UI 通过。

资料　[共同父级判断维度的 Playwright 验证设计](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/examples/product-cases/README.md)

---

<a name="turn-10"></a>

## 10　如何从约四万条功能用例里选择回归范围

**用户**

我给你看一部分我当前功能测试平台的测试用例组织目录，我这个系统大概沉淀了有4万个左右这样的测试用例。以下是图片中的文字内容：

```text
Feature (43457)
├── 01 功能测试 (34268)
│   ├── 报表项方案 (5122)
│   ├── 报告数据监控 (711)
│   ├── 表单扩展层 (715)
│   ├── 多维计算管理 (933) ...
│   ├── 分录管理 (4858)
│   ├── 公共管理 (920)
│   ├── 关联差异报告 (707)
│   └── 核算方案 (2436)
│       ├── AS01-预置核算方案模板 (0)
│       ├── AS02-维护核算方案 (1717)
│       │   ├── AS0202-手工新增核算方案 (198)
│       │   │   ├── AS020201-新增核算方案-基础信息 (132)
│       │   │   │   ├── 后端 (50)
│       │   │   │   └── 前端 (82) ...
│       │   │   ├── AS020202-新增核算方案-判断条件 (30)
│       │   │   └── AS020203-新增核算方案-行信息 (36)
│       │   ├── AS0203-手工更新核算方案 (240)
│       │   └── AS0204-手工删除核算方案 (70)
```

**助手 · 选例方案摘录**

**平时准备**

- 按 API 分页同步稳定 ID、修订号、完整特性路径、端别、权限、前置条件、步骤、预期、等级和自动化限制。增量处理更新、移动和删除。保留原文与解析结果之间的引用。
- 把自然语言拆为可比较的条件、动作、分支和观察量。一条“若集团岛……若法人岛……”用例拆成两个场景。保留“包含”和“仅包含”的区别。建立功能节点、页面操作、接口、Java 符号和规则之间带依据的索引。
- 复用接口请求模板、前置动作、数据查询、断言和清理逻辑。优先转换高频接口族，其余由本次任务按需生成。用例版本、DTO 或规则变化时，重新核对受影响的绑定。

**修复时选取**

| 范围来源 | 选择规则 |
| --- | --- |
| 明确指定用例 ID 或整棵子树全量回归 | 列为必选，逐一登记。即使不能执行也保留阻塞原因 |
| 指定特性，请 AI 选相关用例 | 在指定范围内按具体条件和观察量筛选，输出选入依据与被排除的理由 |
| 未指定范围 | 取受影响入口、共享服务调用者、特性邻接、业务规则和语义检索候选的并集，按风险和新增覆盖排序 |

**用例库没有覆盖的部分**

从 FIC 额外生成条件翻转、阈值上下界、空值、权限、重试、跨入口和副作用场景。先应用业务约束剔除无效组合。直接影响的高风险小范围全部展开，其他组合按风险选择两两覆盖或更高阶覆盖。已知三条件交互必须显式保留。[离线实验](https://github.com/cat-coco/bugfix-verify-loop/tree/90788e1a2fea515391e38f6f3500f117fe498346/examples/verify-toolkit)展示了两两组合全覆盖仍漏掉一个错误实现的情况。

先纳入全部必选项，再按单位执行成本新增的覆盖选择其余项。汇总时保留所有原 ID 和独立断言。缺少脚本或样本也要计入待验证项，预算用尽时报告剩余缺口。

资料　[产品功能用例的同步和选择](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/docs/solution.md)

---

<a name="turn-11"></a>

## 11　把两条币种追溯用例变成 Verify

**用户**

我可以把在线功能用例都导出成这种接口，你有办法帮我把这种用例，变成可执行的Verify么。

<details>
<summary>展开产品平台导出文本 · EXL040203_096 与 EXL040203_097</summary>

```text
## 特性名称: 01 功能测试
-----
## 特性名称: 表单扩展层
-----
## 特性名称: EXL04-运行即席
-----
## 特性名称: EXL0402-数据追溯
-----
## 特性名称: EXL040203-合并数据追溯
-----
## 特性名称: 后端
-----

### 用例名称： 【即席】新增行数据追溯币种转换-入参Currency非DefaultCurrency，追溯的数据不改变Currency值
- 用例名称: 【即席】新增行数据追溯币种转换-入参Currency非DefaultCurrency，追溯的数据不改变Currency值
- 用例编号: EXL040203_096
- 测试阶段: Beta
- 自动化类型: false
- 可自动化用例: false
- 用例等级: level 2
- 前置条件: 1.用户正常登录EFM系统；
2.用户拥有即席管理权限，拥有数据权限；
- 测试步骤: 1、调接口efm/adHocAnalysisService/services/adhocrun/dataTraceFacade/v1/adhoc/cell/trace
2、 "displayType"传"INSERT_ROW",Currency传非DefaultCurrency
- 预期结果: 1、返回的来源数据Currency不需要做处理
- 脚本路径:
- 测试类型: Functional suitability-Function Test
- 测试环境类型:
- 执行平台:
- 约束条件:
- 测试工程:
- 用例标签:
- 自动化测试平台:
- 备注:
- 上次修改时间: 2025-08-20 10:08:48
- 修改时间: 2025-08-06 15:00:27
- 最后执行时间: 2025-08-20 10:08:48
- 安全测试需求:
- 安全测试规则:
- 上次修改人员: [已隐去]
- 创建时间: 2025-08-06 15:00:27
- 关键字:
- 需求/缺陷关联关系: [已隐去]
- 适用市场:
- 测试基数:
- 网络脚本名:
- 用例描述:
- 网络问题ID:
- 接口名:
- 用例uri（存在系统内，用户不可见）: [已隐去]
- 最新结果: Passed
- 检测类型:
- 分析领域:
- 结果说明:
- 执行参数:
- 作者: [已隐去]
- 用例上次执行消耗时间: 0.0
- 用例设计者: [已隐去]
- 最后执行人: [已隐去]
- 场景标识:
- 门槛标识:
- 运营商:
- 健康分值:
- 测试因子编号:
- 测试活动:
- 用户自定义字段1:
- 用户自定义字段2:
- 用户自定义字段3:
- 用户自定义字段4:
- 用户自定义字段5:
- 用户自定义字段6:
- 用户自定义字段7:
- 用户自定义字段8:
- 模式编号:
- 需求/缺陷关联关系(老旧): [已隐去]
- AI辅助标记:
- 是否关联脑图:
- 功能ID列表:
- 功能名称列表:
- 场景ID列表:
- 场景名称列表:
- 特性ID列表:
- 特性名称列表:
- 配对用例编号:

-----

### 用例名称： 【即席】新增sheet页数据追溯币种转换-入参Currency非DefaultCurrency，追溯的数据不改变Currency值
- 用例名称: 【即席】新增sheet页数据追溯币种转换-入参Currency非DefaultCurrency，追溯的数据不改变Currency值
- 用例编号: EXL040203_097
- 测试阶段: Beta
- 自动化类型: false
- 可自动化用例: false
- 用例等级: level 2
- 前置条件: 1.用户正常登录EFM系统；
2.用户拥有即席管理权限，拥有数据权限；
- 测试步骤: 1、调接口efm/adHocAnalysisService/services/adhocrun/dataTraceFacade/v1/adhoc/cell/trace
2、 "displayType"传"NEW_SHEET",Currency传非DefaultCurrency
- 预期结果: 1、返回的来源数据Currency不需要做处理
- 脚本路径:
- 测试类型: Functional suitability-Function Test
- 测试环境类型:
- 执行平台:
- 约束条件:
- 测试工程:
- 用例标签:
- 自动化测试平台:
- 备注:
- 上次修改时间: 2025-08-20 10:11:15
- 修改时间: 2025-08-06 15:00:27
- 最后执行时间: 2025-08-20 10:11:15
- 安全测试需求:
- 安全测试规则:
- 上次修改人员: [已隐去]
- 创建时间: 2025-08-06 15:00:27
- 关键字:
- 需求/缺陷关联关系: [已隐去]
- 适用市场:
- 测试基数:
- 网络脚本名:
- 用例描述:
- 网络问题ID:
- 接口名:
- 用例uri（存在系统内，用户不可见）: [已隐去]
- 最新结果: Passed
- 检测类型:
- 分析领域:
- 结果说明:
- 执行参数:
- 作者: [已隐去]
- 用例上次执行消耗时间: 0.0
- 用例设计者: [已隐去]
- 最后执行人: [已隐去]
- 场景标识:
- 门槛标识:
- 运营商:
- 健康分值:
- 测试因子编号:
- 测试活动:
- 用户自定义字段1:
- 用户自定义字段2:
- 用户自定义字段3:
- 用户自定义字段4:
- 用户自定义字段5:
- 用户自定义字段6:
- 用户自定义字段7:
- 用户自定义字段8:
- 模式编号:
- 需求/缺陷关联关系(老旧): [已隐去]
- AI辅助标记:
- 是否关联脑图:
- 功能ID列表:
- 功能名称列表:
- 场景ID列表:
- 场景名称列表:
- 特性ID列表:
- 特性名称列表:
- 配对用例编号:
```

</details>

**助手 · 离线实验文档摘录**

本例把同一目录下的两条自然语言用例转换为两个独立的 Verify，复用同一个 Python 断言脚本。样例只读取本地 JSON，不接触 EFM、测试平台或登录凭证。运行时直接使用仓库里的[执行器](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/skills/meta-spec-verify-executor/scripts/run_verify.py)和 [Schema](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/skills/meta-spec-verify-executor/references/verify-suite.schema.json)。真实系统的接入思路见[请求、数据与原币种判定](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/docs/request-data-oracle.md)。

| 用例编号 | displayType | 独立判定 |
|---|---|---|
| EXL040203_096 | INSERT_ROW | 检查新增行追溯返回的每条来源币种 |
| EXL040203_097 | NEW_SHEET | 检查新增 sheet 追溯返回的每条来源币种 |

本例假设“Currency 不处理”表示每一条返回的来源记录都保留其原币种。假设测试样本具有稳定唯一键，能取得完整预期来源集合。示意数据用 CNY 作为默认币种，USD 作为非默认请求币种，EUR、JPY 作为两条来源的原币种。实际系统需要确认 DefaultCurrency 是保留字、配置代码还是其他语义，确认返回值是否为每行原币种。若表示应保留请求维度，需替换预期规则。

- 自动化类型和可自动化用例均为 false。只生成候选，不改写平台，不自动开启在线执行。平台曾经 Passed 不复用为本次证据。按平台口径确认是否有禁止自动化的业务约束。
- 生成的 regression-fragment.json 是 `verifies` 数组的合并片段。两条默认均为 regression，需并入已有真实必选 fix 的 Suite。v1 规定独立 Suite 必须有必选 fix。为演示原执行器，demo.py 另设一个纯合成的 INSERT_ROW 覆盖币种缺陷，将 096 仅在演示 Suite 中设为 fix。勿复制此角色到真实任务。

**离线结果**

| 模拟观测 | 096 | 097 |
|---|---|---|
| 来源币种保持不变，顺序翻转 | PASS | PASS |
| 仅新增行中一条记录改成 USD | FAIL | PASS |
| 仅新增 sheet 中一条记录改成 USD | PASS | FAIL |
| 缺少数据权限 | BLOCKED | BLOCKED |

资料　[币种追溯离线示例与执行方法](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/examples/currency-trace/README.md)

---

<a name="turn-12"></a>

## 12　怎样补齐请求报文、找到真实数据、知道原来的 Currency

**用户**

我现在最关心的是，以这两条用例为例，测试步骤里只提供了接口路径和部分入参，AI怎么结合Java代码自动补齐完整的请求报文，找到真实可用的测试数据？另外AI怎么知道来源数据原来的Currency值？我希望这些过程尽量不需要人工介入，先谈谈你的思路。

**助手 · 接入方案摘录**

| 问题 | 程序应交付的结果 | 可信依据 |
| --- | --- | --- |
| 怎么发请求 | 可实例化的请求模板，每个动态参数的来源和校验规则 | Java 入口与 DTO、实际客户端请求、接口契约 |
| 用哪组数据 | 当前身份能访问、满足场景且能区分错误实现的数据集 | 授权测试环境的元数据、业务查询或受控测试数据工厂 |
| 如何知道原 Currency | 与本次请求对应、按稳定业务键保存的原币种快照 | 产品规则定义的来源层，以及独立的明细查询、已知夹具或受控观测 |

**核心约束**是保留每个值的来源。Java 代码提供结构和查找线索。环境提供合法的动态值。独立数据决定断言的预期。下文是企业接入设计，[离线示例](https://github.com/cat-coco/bugfix-verify-loop/tree/90788e1a2fea515391e38f6f3500f117fe498346/examples/currency-trace)已实现固定格式解析、生成 Suite 片段和按键核对合成数据。

**1. 定位请求入口并建立模板**

已知路径为 `efm/adHocAnalysisService/services/adhocrun/dataTraceFacade/v1/adhoc/cell/trace`。先拆出服务、接口版本和业务路径。不要仅因出现 `trace` 就选中同名 Java 方法。

1. **定位路由。** 沿网关转发或前缀重写，查找 Spring 类和方法注解、接口继承、Facade 注册或项目实际使用的路由配置。比对请求方法、版本、媒体类型和服务。匹配到多个入口时，用同版本客户端调用或授权测试链路确认。
2. **还原线上的 JSON。** 递归解析请求 DTO、泛型集合、父类、枚举、Jackson 别名和序列化策略。区分路径、查询、请求体、请求头、登录上下文和服务端补入的字段。提取 Bean Validation 分组、手写校验及下游实际使用的条件。特别查找 `displayType` 分支与 `Currency` 在维度集合中的位置。
3. **用一个真实成功请求校准。** 优先复用同版本集成测试或脱敏的成功请求。必要时在获准的测试环境中，用 Playwright 完成一次有效的即席追溯，只采集目标请求结构与可复用的参数来源。也可以交叉检查客户端组装逻辑和 OpenAPI。两种模式分别确认，保留各自特有的参数。
4. **逐字段绑定。** 用例规定值由用例锁定。动态业务 ID 来自前置查询或本轮创建的对象。鉴权从运行时会话注入。服务端计算字段依契约省略。每个必填字段都应有来源和合法性检查。找不到来源时返回明确缺口，不能靠猜测 HTTP 方法、字段名、常量或空对象补齐。
5. **验证完整性。** 校验类型、关联关系和条件必填项。在允许的只读范围内验证请求可被正确解析并命中目标逻辑。请求成功只说明报文可用，业务断言在后面单独执行。

**2. 自动找到真实可用、能发现问题的数据**

将 Java 校验条件和用例前提转换为查询约束。先用 API 或有权限的只读服务缩小范围，再检查候选。下面是建议的查找顺序，具体查询入口要通过项目代码和运行证据确认。

```text
已登录的测试身份
  → 获准访问的组织和模型
  → 可执行即席分析的报表及页签
  → 带有效维度坐标、允许追溯、有来源明细的单元格
  → 该上下文中合法的非默认币种
  → 能取得完整来源快照、能区分错误覆盖的样本
```

- **保持关联。** 从上一步的返回中选取下一步的 ID，无法独立拼接不同账套、期间或权限范围内的值。对分页、状态、版本及数据权限做显式校验。
- **选择有辨别力的数据。** 若所有来源币种都等于请求币种，把所有行强制改成请求币种的错误实现也会通过。优先选来源币种有差异，且至少一个值与请求值不同、与默认值不同的样本。多条来源有助于检出错行和只改第一行的问题。
- **限制搜索成本。** 先重验上次可用的候选，再按数据丰富度筛选新候选。设置查询次数、时间和候选数预算，记录因权限、缺数据或不满足条件被淘汰的原因。缓存查询方法及非敏感引用，每次运行重新校验。
- **无现成数据时。** 如果测试空间已授权造数，用受控工厂创建已知币种的来源明细，记录唯一标识、版本与清理动作。没有合适数据、授权或清理策略时，报告阻塞。不要把空结果作为通过。

**3. 如何知道来源数据原来的 Currency**

先把自然语言“返回的来源数据 Currency 不需要做处理”转成业务规则。当前样例采用的解释为**每条返回的来源记录保留其原币种**。如果实际规范要求保留请求维度，或展示的是聚合后币种，应调整判定对象。优先查询提前发布的产品规则和字段定义，冲突时按规则版本登记一次缺口。

**选择能独立判定的来源**

| 可用证据 | 取得方法 | 适用边界 |
| --- | --- | --- |
| 已知测试夹具 | 在指定测试空间准备可追溯的明细，记录写入值并回读确认 | 可控且可重复，必须证明这批明细就是追溯来源 |
| 权威明细服务或只读数据快照 | 沿 Java 调用链定位源服务、Repository 或多维数据读取位置，按相同业务坐标查询 | 校验权限、过滤、版本、粒度和分页，避开被修复的换算逻辑 |
| 测试环境中转换前的只读观测 | 在原始来源读取后、可能改写 Currency 之前，复制键和原币种，按本次调用标识关联响应 | 只能证明观测点之后是否改变。若缺陷可能已发生在上游，仍需独立来源 |

观测可分三处。A 是源明细，B 是展示或换算前的对象，C 是序列化后的响应。以产品规则指定的来源层为准，分别对比 A、B、C 可以定位变化发生在哪一段。Java 对象可能被原地修改，必须在修改前保存不可变值，不能事后再次读取同一对象引用。

禁止用待测响应本身生成期望。修复前的响应也可能已经错误。若只能切换展示模式或请求币种进行交叉比较，在确认两次来源集合相同的前提下，可以发现部分不一致。两个模式都返回同一错误常量时仍可能漏检，因此需要披露独立预期缺失。

**按业务键核对，避免按数组顺序比较**

下面使用[独立合成快照](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/examples/currency-trace/examples/oracle/EXL040203_096.json)和[合成返回值](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/examples/currency-trace/examples/preserved/EXL040203_096.json)。示意默认币种为 CNY，请求为 USD。真实系统的键、数据和报文均未假定。

| 来源键 | 独立原币种 | 正常响应，顺序可变 | 错误覆盖后的响应示例 |
| --- | --- | --- | --- |
| src-1 | EUR | EUR | USD |
| src-2 | JPY | JPY | JPY |

1. 核对用例、请求、样本版本和访问权限。确认业务成功、分页完整，且该样本预期有来源数据。
2. 使用不受待测变化影响的稳定键匹配来源，优先使用明细 ID 或经业务确认的复合键。不能把正在断言的币种本身作为唯一匹配依据。
3. 在要求完整明细的场景中，核对缺行、多行和逐键币种。顺序变化可以接受。重复键、聚合或拆分导致对应关系不明时，先定义真实粒度及多重集合规则，禁止用最后一行覆盖前面的记录。
4. 分模式记录判定。数据前提完整且币种被错误改写时，判为 `FAIL`。独立快照缺失、原始数据变化或权限不明为 `BLOCKED`。当最终值保持且证据完整时才能给出 `PASS`。若产品还要求“内部没有调用换算服务”，额外采集关联调用证据，最终值相等不足以证明内部过程。

资料　[请求补全、数据选择和独立判定](https://github.com/cat-coco/bugfix-verify-loop/blob/90788e1a2fea515391e38f6f3500f117fe498346/docs/request-data-oracle.md)

---

<a name="turn-13"></a>

## 13　把原始文件和方案推送到 main

**用户**

帮我把我给你的文件，以及对应的解决方案思路，都推送到github项目的main分支里面。

**助手 · 答复原文**

<details>
<summary>展开这一轮的进度消息</summary>

我会先核对仓库和 `main` 分支的最新状态，再整理你提供的原始文件、讨论形成的方案和可运行示例。推送前会检查敏感信息、文件完整性和文档链接，推送后核对远端提交。

我找到了全部 9 个附件，包括 6 份 `SKILL.md`、2 个 Python 脚本和 1 份 Schema。我会保留原文件内容，把对话里的 JSON 和功能用例整理到示例目录，并省去用例导出中的人员编号和内部 URI。

币种追溯的离线示例已经能分别识别新增行和新增 Sheet 的币种覆盖错误，缺少权限时也会标记为阻塞。Java 实验的两轮验证都符合预期。我会在文档里分清已跑通的实验、尚待接入的企业能力，以及产品用例库取代历史缺陷召回后的方案。

整体方案已写入 `docs/solution.md`，涵盖人工指定回归范围、AI 筛选产品用例、补充代码影响场景和逐项检查覆盖。原版 FIC 脚本在实验中放过了缺失的快照，部分覆盖结果也受用例顺序影响。我保留了原脚本，并把复现方法和修正建议写进文档。

9 个附件已逐字节核对，和暂存到 Git 的内容一致。新增文档的链接都能正常定位。原始生成器文档引用的 `efm01-repro.png` 没有随附件提供，我保留了原链接，并在原件索引里注明。接下来会提交到 `main`，再核对 GitHub 远端的提交号。

</details>

已全部整理并成功推送到 GitHub 的 **`main` 分支**，共变更 78 个文件，已核对远端提交一致。

- **项目地址**：[cat-coco/bugfix-verify-loop](https://github.com/cat-coco/bugfix-verify-loop)
- **本次提交**：[90788e1](https://github.com/cat-coco/bugfix-verify-loop/commit/90788e1a2fea515391e38f6f3500f117fe498346)

### 一、已归档的原始文件

[查看 skills 目录](https://github.com/cat-coco/bugfix-verify-loop/tree/main/skills)

- 6 份原始 `SKILL.md`
- `fix_impact_cli.py`
- `run_verify.py`
- `verify-suite.schema.json`
- 对话中提供的两份 Verify JSON 示例及功能测试用例

9 个原始附件均已逐字节核对，内容保持不变。

### 二、解决方案文档

| 文档 | 主要内容 |
|---|---|
| [Verify 整体解决方案](https://github.com/cat-coco/bugfix-verify-loop/blob/main/docs/solution.md) | 根因定位、影响分析、用例召回、场景规划、覆盖检查 |
| [自动补全请求与寻找测试数据](https://github.com/cat-coco/bugfix-verify-loop/blob/main/docs/request-data-oracle.md) | Java 代码分析、请求构造、真实数据获取、原始 Currency 判定 |
| [Verify 完整性方法论](https://github.com/cat-coco/bugfix-verify-loop/blob/main/docs/verify-standard.md) | 验证生成标准与完整性验收 |
| [Java 技术方案](https://github.com/cat-coco/bugfix-verify-loop/blob/main/docs/java-verify-plan.md) | Java 影响分析、现有脚本问题及改进建议 |

### 三、可执行实验

[查看 examples 目录](https://github.com/cat-coco/bugfix-verify-loop/tree/main/examples)

已包含币种追溯用例转换、Verify Schema 检查、场景覆盖实验、Java 自动规划实验，以及对应的测试结果。

**当前方案已按我们最新的讨论调整**，日常回归优先从产品功能测试用例库选取，历史缺陷用于离线效果评估。

以上实验均已在本地验证。企业真实环境、在线用例平台以及尚未提供的 `meta-spec-env` 等依赖仍待接入。功能用例中的人员编号及内部 URI 已省略。

---

<a name="turn-14"></a>

## 14　在独立的 dev 分支保存聊天问答

**用户**

能不能把我的整个对话，推动到远程，单独新创建一个dev分支，这个分支就一个文档，这个文档内容就是我和你的聊天一问一答内容。

**助手 · 本轮答复**

<details>
<summary>展开这一轮的进度消息</summary>

我会先核对能找回的对话记录，再创建独立的 `dev` 分支。这个分支只保留一份按时间排列的问答文档，`main` 保持不变。

我会用 `cloud-environment:cloud-environment-runtime` 技能检查仓库和可用的历史文件，确认哪些问答能按原文收录。

能找回你这 14 轮的提问和上轮答复原文，但工作区没有前 12 轮的助手答复原文。若你有完整聊天导出，可以直接附上。我会先用当时保存的文档和实验记录补充这些轮次，逐条标明来源，避免把整理内容当成原话。

远端目前只有 `main`，没有同名的 `dev` 分支。我会把两套 JSON、用例目录和测试步骤放进同一份 `README.md`，长内容可以展开查看。9 个附件会链接到 `main` 上已归档的固定版本。

文档已按 14 轮问答排好，前 12 轮缺失的助手原文都已单独标注。推送前我会检查目录跳转、附件链接和 JSON 内容，再确认 `dev` 的提交里只有这一个文件。

</details>

已创建并推送独立的 [`dev` 分支](https://github.com/cat-coco/bugfix-verify-loop/tree/dev)。已核对远端，分支中只有一份 [README.md 问答记录](https://github.com/cat-coco/bugfix-verify-loop/blob/dev/README.md)，`main` 保持不变。

文档按顺序收录了你的 14 轮提问。**前 12 轮的助手答复原文未能找回**，相应位置已标明可核实的记录、资料摘录或整理内容。第 13 轮保留答复原文。用例中的人员编号、内部 URI 和关联编号已隐去。
