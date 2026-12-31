# 开发交接

`backend-foundation`、`workspace-experience`、`global-model-integration`、`async-data-boundary` 和 `stable-session-csrf` 的 OpenSpec 变更已完成并归档，主规格已同步。认证修复位于 `feature/auth-session-stability`，基于已完成的工作空间、模型接入和异步数据访问提交；合并前应审阅变更和测试结果。

后端已提供 FastAPI、PostgreSQL/Alembic、管理员初始化、登录和会话。Compose 数据库镜像必须使用 `pgvector/pgvector:1.0.0-pg19`；Nginx 使用 `nginx:latest`。旧代码的大量删除是本次工作之前就存在的工作区状态，不要擅自恢复或提交这些删除。

React 工作空间、登录页、移动导航及共享组件已完成基础验证。新版前端 Dockerfile 已在 Windows 环境构建，并通过隔离 Compose 和 Chrome 验证。`frontend/tests` 中的新回归脚本覆盖组件焦点和减少动效、导航、状态及登录；运行条件见 README。较早的 `smoke.mjs` 仍使用 macOS Chrome 路径和临时测试账号，运行时需按环境调整。

认证的多标签页 CSRF 失效问题已修复，并通过真实数据库和浏览器多标签页测试；已有会话的旧 token 在该会话有效期内仍兼容。认证回归和迁移、登录、重启、备份恢复的隔离部署测试已自动化。生产上线前的代理限流、模型连接传输加密及部署秘密等事项见 [安全审查](docs/security-review.md)。

测试 Compose 项目名为 `deepagenix-check`，可能仍有容器和保留的数据卷，包含一次性测试账号和数据；不要将其用于生产。运行步骤见 README。模型管理已支持 OpenAI 兼容连接及 Embedding；知识库和其他模型能力的调用尚未实现。
