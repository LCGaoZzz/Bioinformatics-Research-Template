# 生物信息学科研仓库通用模板

这是一个供学生及 GPT、Codex 等 AI 编码助手使用的**全新、无真实研究数据的公共科研仓库模板**。不绑定疾病、物种、组学技术或未发表课题。

[English README](README.md) · [上手教程](docs/GETTING_STARTED.md) · [Agent 规范](AGENTS.md) · [学生提示词](STUDENT_PROMPT.zh-CN.md) · [科研知识系统](knowledge/KNOWLEDGE.md)

## 使用方式

1. 在 GitHub 创建**你自己的私有科研仓库**，复制本模板文件。除非课题负责人批准，**不要把实际研究仓库设为 Public**。
2. 填写 `config/project.yaml`、首页的研究简介、`docs/SCIENTIFIC_DESIGN.md`，并根据授权情况填写 `manifests/` 中的清单。
3. 将实际目标仓库的初始化文件和真实项目元数据先提交一次，再运行 `python scripts/knowledge_manager.py init --project "实际项目名" --mode new`；旧项目无损安装后使用 `--mode migrate` 并逐条编译既有证据。不能把模板 SHA 或其他项目的知识账本当作新项目证据。
4. 让 AI Agent 先阅读 `AGENTS.md`、`phases/PHASE_LIFECYCLE.md`；新课题阶段使用 `python scripts/init_phase.py --id phase-01 --title "Your phase title"`。
5. 按照 `01_design → 02_campaign → 03_returns` 保存设计、执行指令、实际回传证据，不将“设计完成”误写成“已完成分析”。
6. 执行 `python scripts/validate_repo.py` 与 `python -m unittest discover -s tests -v`，通过 Pull Request 提交更新。

## 标准目录

| 目录 | 用途 |
| --- | --- |
| `docs/` | 科学设计、质量门槛、安全管理、维护方法 |
| `config/` | 项目元数据和配置 |
| `manifests/` | 数据来源、样本、软件环境和执行记录索引 |
| `ref-article/` | 文献及方法学索引 |
| `knowledge/` | RSKMS 当前知识、证据账本、修订、图谱、文献与评估 |
| `scripts/` | 可复现代码和仓库维护脚本 |
| `phases/` | 分阶段科研任务、独立轮次及审计归档 |

**科研底线：** 不编造数据和分析结果；不提交原始测序文件、可识别信息、未经授权的数据、密钥或私有路径；不覆盖既有回传记录；技术检查与生物学验证必须分开。

> 本模板本身是公共资料，不代表任何使用者的实际科研数据已经获得公开许可。

## RSKMS 原生科研记忆

新项目以空账本开始，不假设已有样本、实验或结果。Agent 任务前先加载现行知识，任务后追加新增或修订的 claim、证据和限制，更新生成视图与状态；没有知识变化则提交覆盖本次变更路径的独立说明。CI 检查真实证据 Git SHA、原文锚点、旧记录前缀、派生视图及更新门禁。含证据提交的 PR 必须保留 Git 提交历史，避免 squash/rebase 破坏引用。

本地 BM25 核心无需模型；可选 [Embedding / Hybrid、Graphify、QMD、PDF全文文本摄取](knowledge/advanced/README.md) 随模板提供，不自动安装、不默认批准任何数据。仅在授权环境使用，缓存和全文不入 Git。

照旧可以只提供模板链接和目标仓库链接；Agent 必须按 [升级版创建提示词](STUDENT_PROMPT.zh-CN.md) 的契约完成初始化、验证和提交。旧仓库不覆盖历史；无写入/执行能力时如实报告。
