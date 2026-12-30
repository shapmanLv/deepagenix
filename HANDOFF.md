# 开发交接

当前分支是 `feature/backend-foundation`。按照 OpenSpec 的顺序，`backend-foundation` 任务已标记完成，`workspace-experience` 处于开发中，`global-model-integration` 尚未开始。请先运行 `openspec instructions apply --change workspace-experience --json` 查看待办，再按需继续模型接入。

后端已提供 FastAPI、PostgreSQL/Alembic、管理员初始化、登录和会话。Compose 数据库镜像必须使用 `pgvector/pgvector:1.0.0-pg19`；Nginx 使用 `nginx:latest`。旧代码的大量删除是本次工作之前就存在的工作区状态，不要擅自恢复或提交这些删除。

React 工作空间、登录页、移动导航和共享组件已有初版，但相关 OpenSpec 任务仍未全部核验。`frontend/tests/smoke.mjs` 在本机 Chrome、已运行的 Compose 和测试管理员账号下通过了登录、错误反馈、导航、移动视口及对话框测试；脚本使用测试环境凭据和 macOS Chrome 路径，需要运行者按环境调整。前端 Dockerfile 已改为 Node 构建 React、Nginx 提供静态文件，**该新版镜像尚未构建验证**；此前的 Compose 验证使用了占位前端镜像，再将本地构建产物复制进测试容器。请先重新构建并端到端验证。

后端测试包括两项 pytest，以及在临时 PostgreSQL 容器中手动验证迁移、初始化、登录、会话过期、来源和 CSRF 校验、限流。Compose 测试通过了健康检查、同源 API、数据库容器重建持久化和备份恢复；建议把认证及部署手动验证补成可重复的自动化测试。当前 `GET /api/auth/me` 会更新 CSRF token，多标签页可能使旧 token 失效，后续需评估并修复。生产上线前还需审查认证、代理后客户端限流、部署秘密和安全配置。

测试 Compose 项目名为 `deepagenix-check`，可能仍有容器和保留的数据卷，包含一次性测试账号和数据；不要将其用于生产。运行步骤见 README。当前只完成基础工作，模型管理和知识库尚未实现。
