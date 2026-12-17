# 原始文件索引

本目录保留 9 份原始附件的内容和换行格式。按 Skill 名称与脚本依赖恢复目录结构。生成器和执行器都引用相对路径 `references/verify-suite.schema.json`，两处放置同一份 Schema 的副本。

| Skill | 作用 | 其他已提供文件 |
| --- | --- | --- |
| [meta-spec-bug-fix](meta-spec-bug-fix/SKILL.md) | 端到端编排 | — |
| [meta-spec-reproduce](meta-spec-reproduce/SKILL.md) | 在活环境复现与取证 | — |
| [meta-spec-fix-impact](meta-spec-fix-impact/SKILL.md) | 修复影响契约、差分及覆盖 | [fix_impact_cli.py](meta-spec-fix-impact/scripts/fix_impact_cli.py) |
| [meta-spec-verify-generator](meta-spec-verify-generator/SKILL.md) | 验证设计与生成 | [verify-suite.schema.json](meta-spec-verify-generator/references/verify-suite.schema.json) |
| [meta-spec-verify-executor](meta-spec-verify-executor/SKILL.md) | 执行与结果采集 | [run_verify.py](meta-spec-verify-executor/scripts/run_verify.py) · [verify-suite.schema.json](meta-spec-verify-executor/references/verify-suite.schema.json) |
| [meta-spec-bugfix-report](meta-spec-bugfix-report/SKILL.md) | 修复报告 | — |

## 未随附件提供的内容

- `meta-spec-env` 和实际项目的环境配置。
- `meta-spec-fix-impact/contracts/` 中的 `fix-contract.schema.json`、`impact-matrix.schema.json`、`regression-corpus.schema.json`、`oracle.schema.json`。缺少它们时无法完成完整的契约校验。
- 各 Skill 其余脚本、参考文件、配置及示例资源，包括生成器原文引用的 `references/efm01-repro.png`。该图片链接保留原样。

原始文件中的目录与命令按原项目环境编写。对话正文里的 [Generator JSON](../examples/verify-v1-review/example-generator.json) 和 [Executor JSON](../examples/verify-v1-review/example-1.json) 已还原为可解析的示例。新增建议、已知限制与本地实验见[仓库首页](../README.md)。
