# 开发交接

按照 OpenSpec 的顺序，`backend-foundation`、`workspace-experience` 和 `global-model-integration` 的任务已标记完成。模型接入改动位于 `feature/global-model-integration`，基于 `feature/workspace-experience` 和 `feature/backend-foundation` 的提交；归档或合并前应审阅变更和测试结果。

后端已提供 FastAPI、PostgreSQL/Alembic、管理员初始化、登录和会话。Compose 数据库镜像必须使用 `pgvector/pgvector:1.0.0-pg19`；Nginx 使用 `nginx:latest`。旧代码的大量删除是本次工作之前就存在的工作区状态，不要擅自恢复或提交这些删除。

React 工作空间、登录页、移动导航及共享组件已完成基础验证。新版前端 Dockerfile 已在 Windows 环境构建，并通过隔离 Compose 和 Chrome 验证。`frontend/tests` 中的新回归脚本覆盖组件焦点和减少动效、导航、状态及登录；运行条件见 README。较早的 `smoke.mjs` 仍使用 macOS Chrome 路径和临时测试账号，运行时需按环境调整。

后端测试包括两项 pytest，以及在临时 PostgreSQL 容器中手动验证迁移、初始化、登录、会话过期、来源和 CSRF 校验、限流。Compose 测试通过了健康检查、同源 API、数据库容器重建持久化和备份恢复；建议把认证及部署手动验证补成可重复的自动化测试。当前 `GET /api/auth/me` 会更新 CSRF token，多标签页可能使旧 token 失效，后续需评估并修复。生产上线前还需审查认证、代理后客户端限流、部署秘密和安全配置。

测试 Compose 项目名为 `deepagenix-check`，可能仍有容器和保留的数据卷，包含一次性测试账号和数据；不要将其用于生产。运行步骤见 README。模型管理已支持 OpenAI 兼容连接及 Embedding；知识库和其他模型能力的调用尚未实现。
