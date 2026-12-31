# Deep Agenix

Deep Agenix 是一个开源项目，目前处于规划阶段。项目目标、功能和使用说明将在确定后补充。

## 本地运行（开发中）

需要 Docker 和 Docker Compose。复制 `.env.example` 为 `.env`，替换数据库密码为自行生成的长随机字母数字密码；示例中的密码不可用于真实部署。当前连接 URL 要求密码仅包含字母数字。默认地址是 `http://localhost:8080`，本地 HTTP 设置 `DEEPAGENIX_COOKIE_SECURE=false`；生产 HTTPS 必须设置为 `true`，并将 `DEEPAGENIX_APP_ORIGIN` 设置为实际源。

运行 `docker compose up --build -d`，Compose 会等待数据库健康并运行一次 Alembic 迁移，再启动后端和前端。数据库使用 `pgvector/pgvector:1.0.0-pg19` 和持久卷。工作空间和多阶段前端镜像已通过基础验证，模型业务功能仍在开发中，详见 [开发交接](HANDOFF.md)。

浏览器回归测试使用 `frontend/tests` 中的 `accessibility.mjs`、`navigation.mjs`、`states.mjs` 和 `auth.mjs`。先启动隔离的 Compose 测试环境并初始化测试管理员，再在 `frontend` 目录运行 `npm ci`，设置 `CHROME_PATH` 为本机 Chrome 可执行文件路径，逐一运行 `node tests/<文件名>`。默认访问 `http://localhost:8080`，使用测试账号 `test-admin` 和密码 `temporary-password-123`；可通过 `BASE_URL`、`TEST_USERNAME` 和 `TEST_PASSWORD` 覆盖。测试会执行登录和错误操作，只应针对隔离测试环境运行。

首次启动后运行 `docker compose exec -it backend python -m app.init_admin`，根据提示输入管理员账号及至少 12 位密码。该命令不会覆盖已有管理员。生产环境应在 HTTPS 反向代理后部署，禁止公开 PostgreSQL，并设置安全的密钥和网络策略。

备份前先确认数据一致性，例如暂停写入后运行 `docker compose exec -T db pg_dump -U deepagenix -d deepagenix > backup.sql` 并妥善保管备份。可先在隔离环境创建空数据库 `docker compose exec -T db createdb -U deepagenix restore_check`，再用 `docker compose exec -T db psql -v ON_ERROR_STOP=1 -U deepagenix -d restore_check < backup.sql` 验证恢复，检查数据后再制定正式恢复方案。不要直接向已有生产库导入。升级前备份，运行 `docker compose run --rm migrate` 应用迁移；需要回滚时先检查数据库版本兼容性，必要时从已验证备份恢复。

## 贡献

欢迎关注和参与项目。协作与分支规范请参阅 [AGENTS.md](AGENTS.md)。

## 许可证

本项目采用 [MIT 许可证](LICENSE)。
