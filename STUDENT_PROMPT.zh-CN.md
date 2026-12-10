# 给 GPT / Codex / Claude Code / Gemini 等 Agent 的项目创建提示词

## 最短提示词

根据 https://github.com/LCGaoZzz/Bioinformatics-Research-Template 的当前 main，为我的目标 GitHub 仓库（填写实际链接）初始化或无损升级生物信息学科研管理体系，并完整集成模板内固定版本的 RSKMS 科研知识与长期记忆系统。严格按本文件的实施与验收契约执行，更新 AGENTS.md，验证后提交；不复制别的课题内容，不虚构科学结果。

## 实施与验收契约（Agent 必须遵守）

1. 先读取目标仓库实际分支、提交、权限、已有文件和原有治理。辨别 NEW（空/新项目）还是 MIGRATE（已有科研资产）。未经授权不创建公开研究仓库、不修改可见性、不删除或覆盖任何既有结果；只在实际可写目标操作。资料缺失用 UNKNOWN。
2. 从模板当前已核实提交复制通用架构，保留真实项目差异。必读 AGENTS.md、科学/数据规则、Phase 生命周期、知识入口与更新协议。带入完整固定 RSKMS engine、engine_lock、空批准清单、空评估题集、初始化器和 CI，不是仅复制几个 Markdown 说明。不要跨项目复制 ledger、原始数据、参考文献全文或评估分数。
3. **新项目**：提交目标仓库的实际框架和已知真实元数据，得到自己的 Git commit SHA。运行 `python scripts/knowledge_manager.py init --project "实际项目名" --mode new` 并提交空账本/状态/生成视图。初始研究状态为 NOT_STARTED；不得生成 Rxxx 实验返回或示例成功数值。**旧项目**：先非破坏性安装缺失的知识基础设施（不覆盖该项目的 AGENTS、Phase schema、科学结果、旧账本），在真实提交后使用 migrate 模式；已有 ledger 则验证并做增量迁移，严禁重复初始化。已有不同目录或清单格式时保留原规范，适配 CI/路径而非覆盖。核对来源、现行与历史修订、证据限制、已知冲突和实际人工审核；空账本明确标记 MIGRATION_REVIEW_REQUIRED，不声称迁移完成。项目原治理规则优先。
4. AGENTS.md 必须指向知识入口、当前状态、证据检索、版本修订、维护协议、验证与 PR 门禁。每次科研任务先检索与核查原始证据；之后将新证据先提交，再追加 ledger 中的 sources/claims/conflicts，生成 wiki/graph、更新项目状态与历史。无知识变化则提交新的具体 NO_DELTA 说明。保留所有源提交，禁止 squash/rebase 证据 PR。
5. 默认启用零第三方依赖核心。将本地多语言 Embedding/Hybrid、Graphify、QMD、PDF 摄取作为可选能力，锁定依赖，显式批准来源和本地运行环境。未明确授权，不下载私人文献、不读取受控资产、不发送私有数据给外部模型。无实际语料或工具时不能声称向量检索、图谱、全文摄取或收益已经验证。
6. 根据实际情况更新研究介绍、config、manifests、文献索引、阶段入口与治理规范。执行 `python scripts/validate_repo.py`、`python -m unittest discover -s tests -v`、RSKMS 核心测试与真实 base commit 的知识门禁。项目已有自己的校验程序则保留并增补，不用通用测试替代。
7. 通过独立分支与 PR 交付；逐项列出新增/修改文件、知识初始化或迁移状态、版本、实际 CI、本地未运行项、需人工审核项、分支/commit/PR 链接。模板工程检查不是科学审核。没有目标仓库写权限或执行环境时提供可审查补丁，不能假称已提交或验证。

## 目标信息（按需，不强制虚构）

目标仓库：实际链接；项目名称：实际名称；科学问题：已明确的问题或 UNKNOWN；数据类型/样本设计：真实记录或 UNKNOWN；可见性：遵循项目现有权限，未发表默认私有。

保留旧工作和实际审核状态。需要进一步科学分析时，必须另有明确的科研任务，不在初始化时擅自执行分析。
