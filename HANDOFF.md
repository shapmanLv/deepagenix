# 开发交接

## 片段查看与编辑

文件详情的「查看片段」可分页浏览，检索结果展开后可直接编辑命中片段。保存只更新该片段的正文、关键词和向量，上传原文与来源行号继续保留。8080 已通过 Chrome 和真实模型验收。

## 知识库索引和检索

合并候选分支为 `feature/knowledge-workspace`，包含工作空间、模型管理、知识库上传、索引、检索和片段编辑。三个变更分别为 [关键词索引](openspec/changes/knowledge-keyword-index/)、[向量索引](openspec/changes/knowledge-vector-index/)和[检索测试](openspec/changes/knowledge-retrieval-testing/)。

Compose 的 `indexer` 处理旧任务和新上传文档。PostgreSQL 持久化全文词项和 pgvector 向量。文件与目录删除会级联清理相关切片与向量。页面入口为「知识库 → 检索测试」，绑定模型和重建向量位于「索引设置」。

本机验收使用原有 `deepagenixlocaltest` 实例，地址为 http://localhost:8080。HowToCook 已导入 395 份 Markdown，并已用该实例的「bge中文」模型（1024 维）建完向量。Chrome 验收中，「红色酸甜的果子和打散的蛋怎么炒成家常菜」的向量检索结果首位为《西红柿炒鸡蛋》。以下保留第一阶段的实现背景。

## 第一阶段代码基线

上传功能由 `feature/knowledge-upload` 实现，基于 `0eaccee` 的新版工作空间和双主题。本地 `master` 仍停留在旧工程。

知识库第一阶段已完成。OpenSpec 变更 `knowledge-file-ingestion` 的 3 项任务均已完成，规格和验收场景在 [变更目录](openspec/changes/knowledge-file-ingestion/)，尚未归档。第二阶段做文档解析、切片和索引，第三阶段做检索，分别单独建立 OpenSpec 变更。

## 第一阶段已交付

- 可创建多个独立知识库。文件树支持展开多个分支、键盘导航、选择上传目标及查看文件详情。
- 多文件和目录可拖到根目录或指定文件夹。目录拖放保留层级与空目录。文件和目录同级共用名称，区分大小写。整批预检通过后才上传内容。同名时可改名复检或取消整批。浏览器队列逐个上传。
- 文件、文件夹和整库均支持确认后删除。递归删除清理子目录、索引任务和原文件，范围内有未过期上传占位时拒绝删除。

| 入口 | 用途 |
| --- | --- |
| [knowledge.py](backend/app/knowledge.py) | FastAPI 路由 `/api/knowledge`，处理浏览、预检、上传和删除。沿用管理员会话、来源校验及 CSRF。 |
| [knowledge_storage.py](backend/app/knowledge_storage.py) | 流式写入原文件，文件名为服务端生成的 UUID。Compose 挂载 `knowledge_data` 至 `/app/knowledge-data`。 |
| [迁移 0005](backend/migrations/versions/0005_knowledge.py) | 新增 `knowledge_bases`、`knowledge_entries`、`knowledge_index_tasks`。 |
| [Knowledge.jsx](frontend/src/knowledge/Knowledge.jsx) 和 [drag.js](frontend/src/knowledge/drag.js) | 文件树、目录拖放、重名弹窗及串行队列。 |

上传成功时，后端在同一数据库事务内写入 `knowledge_entries.storage_id`、清除上传占位并创建 `knowledge_index_tasks`，状态为 `waiting_index`。索引任务的 `file_id` 指向条目 ID。读原文件时使用 `storage_id`，文件归属由条目的 `base_id` 判定。

当前每批最多 10,000 个条目、单文件最大 1 GiB。关闭页面会中断队列。已通过预检的目录会保留，未完成的占位在 24 小时后由后续预检回收。删除先提交数据库，再清理原文件。文件清理失败会返回失败数量并记录日志。

## 第一阶段交接时的后续计划

1. **第二阶段**从已有 `waiting_index` 任务接入处理流程。先定下支持的文档格式、切片策略、任务领取与重试规则，以及知识库如何选择 Embedding 模型。沿用 [异步数据库会话](backend/app/db.py) 和现有 [异步 Embedding 调用](backend/app/embedding.py)。设计索引数据时同步处理文件或整库删除后的清理，以及删除与后台处理并发时的行为。
2. **第三阶段**在知识库范围内做向量和关键词检索。两条复杂查询可以并行，分别用独立的 `AsyncSession`。混合排序、返回字段与引用格式在该阶段的 OpenSpec 中确定。

## 本地运行与验证

第一阶段的本机演示 Compose 项目为 `deepagenixlocaltest`，地址为 `http://localhost:8080`，登录使用 [AGENTS.md](AGENTS.md) 约定的测试账号。左侧「知识库」中有一个可展开的示例库。新环境启动、管理员初始化及 Chrome 配置见 [README](README.md)。本地 `.env` 和原文件卷应与代码分开管理。

- `backend/tests/knowledge_storage_test.py` 覆盖 UUID 文件名、大小限制及取消后的文件清理。
- `backend/tests/knowledge_integration.py` 使用真实 PostgreSQL 验证鉴权、并发预检、任务入库、跨库隔离以及递归删除。
- `frontend/tests/knowledge-drag.mjs` 验证目录遍历，包括分批读取和空目录。
- `frontend/tests/knowledge-upload.mjs` 使用 Chrome 验证真实目录拖放、重名改名和取消、串行上传、文件树、删除、双主题与窄屏。测试会写入数据，仅对隔离测试环境运行。

## 既有模块

FastAPI 管理员认证、多标签页 CSRF、异步数据层、模型管理和 OpenAI 兼容 Embedding 已实现。基础后端、工作空间、模型接入、异步数据层和会话修复的 OpenSpec 变更已归档。主题和视觉调整已实现，对应变更仍在 `openspec/changes/`。部署安全事项见 [安全审查](docs/security-review.md)。
