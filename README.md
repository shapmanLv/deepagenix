# Deep Agenix

Deep Agenix 是一个开源项目，目前处于规划阶段。项目目标、功能和使用说明将在确定后补充。

## 本地运行（开发中）

需要 Docker 和 Docker Compose。首次使用时复制 `.env.example` 为 `.env`，替换数据库密码为自行生成的长随机字母数字密码；示例中的密码不可用于真实部署。当前连接 URL 要求密码仅包含字母数字。默认地址是 `http://localhost:8080`，本地 HTTP 设置 `DEEPAGENIX_COOKIE_SECURE=false`；生产 HTTPS 必须设置为 `true`，并将 `DEEPAGENIX_APP_ORIGIN` 设置为实际源。`.env` 仅供本机使用，已加入 Git 忽略规则；`.env.example` 只记录配置项，不包含实际密钥。

运行 `docker compose up --build -d`，Compose 会等待数据库健康并运行一次 Alembic 迁移，再启动后端、索引进程和前端。数据库使用 `pgvector/pgvector:1.0.0-pg19` 和持久卷。工作空间支持手动配置 OpenAI 兼容连接和 Embedding 模型；其他能力可登记，但尚不可调用。详见 [开发交接](HANDOFF.md)。

仅在绑定本机回环地址、数据库为空的隔离测试环境中，从项目根目录用 PowerShell 运行 `Get-Content backend/tests/local_admin.py -Raw | docker compose exec -T backend python -` 初始化本地测试管理员。该脚本不进入部署镜像，不覆盖已有账号。正式部署仍使用 `python -m app.init_admin` 并设置强密码。

浏览器回归测试使用 `frontend/tests` 中的 `accessibility.mjs`、`navigation.mjs`、`states.mjs` 和 `auth.mjs`。先启动隔离的 Compose 测试环境并初始化测试管理员，再在 `frontend` 目录运行 `npm ci`，设置 `CHROME_PATH` 为本机 Chrome 可执行文件路径，逐一运行 `node tests/<文件名>`。默认访问 `http://localhost:8080`，使用本机测试账号 `admin` 和密码 `123`；可通过 `BASE_URL`、`TEST_USERNAME` 和 `TEST_PASSWORD` 覆盖。测试会执行登录和错误操作，只应针对隔离测试环境运行。

界面和主题回归脚本为 `visual-refresh.mjs` 和 `color-theme.mjs`，运行时必须通过 `TEST_USERNAME` 和 `TEST_PASSWORD` 指定测试账号；可用 `BASE_URL` 指定隔离环境地址。

在仓库根目录运行 `python backend/tests/deployment_smoke.py`，可自动创建独立 Compose 项目，验证迁移、健康检查、登录、数据库重启和备份恢复，并在结束时清理该项目。认证的多会话回归见 `backend/tests/session_csrf_integration.py`，需在隔离的测试 Compose 环境中运行。生产部署前的已知事项见 [认证与部署安全审查](docs/security-review.md)。

首次启动后运行 `docker compose exec -it backend python -m app.init_admin`，根据提示输入管理员账号及至少 12 位密码。该命令不会覆盖已有管理员。生产环境应在 HTTPS 反向代理后部署，禁止公开 PostgreSQL，并设置安全的密钥和网络策略。

模型连接凭据使用 `DEEPAGENIX_CREDENTIAL_KEY` 指定的 Fernet 密钥加密；本地测试时在 `.env` 中设置，生产环境由部署环境或秘密管理系统提供，不应提交到仓库。可使用 `python -c "import base64, secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"` 生成新密钥，填入 `.env` 的 `DEEPAGENIX_CREDENTIAL_KEY=` 后面。重启 Compose 服务以应用配置。必须将密钥与数据库备份分别安全保存：丢失密钥将无法解密已有凭据。尚未配置密钥时，保存带凭据的连接会失败。

轮换密钥前先停止后端、索引进程和所有其他使用连接凭据的进程，并备份数据库和旧密钥。保留当前 `DEEPAGENIX_CREDENTIAL_KEY`，通过安全的运行环境设置新的 `DEEPAGENIX_NEW_CREDENTIAL_KEY`，运行 `docker compose run --rm --no-deps -e DEEPAGENIX_NEW_CREDENTIAL_KEY backend python -m app.rotate_credentials`。轮换在单个数据库事务中进行；成功后将部署环境中的 `DEEPAGENIX_CREDENTIAL_KEY` 更新为新密钥，再重新启动后端。失败时保留旧密钥并排查错误；恢复旧数据库备份时也必须使用与该备份对应的密钥。

模型服务请求默认只允许公共地址，并拒绝重定向、回环、链路本地和保留地址。确需访问内网模型服务时，可将 `DEEPAGENIX_MODEL_ALLOWED_PRIVATE_CIDRS` 设为以逗号分隔的明确 CIDR 白名单；应仅配置受信任的最小网段，并配合部署网络出口策略。DNS 返回多个地址时，所有地址都必须符合策略，实际连接使用已验证的地址。

业务代码通过模型的稳定 ID 调用 Embedding：

```python
from app.embedding import embed
from app.provider_http import ProviderError

try:
    vectors = embed(model_id="已登记的模型 ID", inputs=["需要向量化的文本"])
    # vectors 按输入顺序返回，每项为与模型维度一致的数值列表。
except ProviderError as error:
    # error.code 是不包含服务凭据的错误类型，例如 model_unavailable、
    # timeout、authentication_failed、invalid_response 或 dimension_mismatch。
    handle_error(error.code)
```

调用入口只接受已启用、支持 Embedding 且具有有效维度的模型；单次输入为 1 至 100 条非空文本，每条不超过 8192 个字符。连接测试和模型测试是独立操作。新增协议或能力时应在统一入口增加适配器与能力检查，不应让业务直接读取连接凭据或绕过目标地址策略。

异步业务可使用 `AsyncSessionLocal` 创建会话，并通过 `async_embed` 调用 Embedding。并发任务必须分别创建会话，不能共享同一个 `AsyncSession`；事务和提交由调用方明确管理，退出会话时未提交的事务会回滚：

```python
import asyncio
from sqlalchemy import text
from app.db import AsyncSessionLocal
from app.embedding import async_embed

async def read_independently(query):
    async with AsyncSessionLocal() as session:
        return (await session.execute(query)).all()

async def example(model_id):
    # 示例仅演示会话隔离，实际检索 SQL 由未来的知识库功能提供。
    first, second = await asyncio.gather(
        read_independently(text("SELECT 1")),
        read_independently(text("SELECT 2")),
    )
    vectors = await async_embed(model_id, ["需要向量化的文本"])
    return first, second, vectors
```

同步和异步引擎使用独立连接池，分别通过 `DEEPAGENIX_DB_POOL_SIZE` / `DEEPAGENIX_DB_MAX_OVERFLOW` 和 `DEEPAGENIX_ASYNC_DB_POOL_SIZE` / `DEEPAGENIX_ASYNC_DB_MAX_OVERFLOW` 配置，默认各为 5 / 10。最大连接预算需按每个进程中两个池的 `pool_size + max_overflow` 相加，再考虑进程数量、迁移及其他数据库客户端。应用关闭时会释放异步连接池；独立脚本在结束前应执行 `await async_engine.dispose()`。

`async_embed` 将现有同步实现放在线程中运行，继续使用同样的目标地址校验和错误处理；取消等待不会强制停止已开始的线程或外部请求。应结合实际负载控制调用并发，并通过查询计划和负载测试评估检索性能。

备份前先确认数据一致性，例如暂停写入后运行 `docker compose exec -T db pg_dump -U deepagenix -d deepagenix > backup.sql` 并妥善保管备份。可先在隔离环境创建空数据库 `docker compose exec -T db createdb -U deepagenix restore_check`，再用 `docker compose exec -T db psql -v ON_ERROR_STOP=1 -U deepagenix -d restore_check < backup.sql` 验证恢复，检查数据后再制定正式恢复方案。不要直接向已有生产库导入。升级前备份，运行 `docker compose run --rm migrate` 应用迁移；需要回滚时先检查数据库版本兼容性，必要时从已验证备份恢复。

## 贡献

欢迎关注和参与项目。协作与分支规范请参阅 [AGENTS.md](AGENTS.md)。

## 许可证

本项目采用 [MIT 许可证](LICENSE)。

## 知识库上传

管理员可新建多个独立知识库。把多份文件或整个目录拖到当前区域、文件夹行或面包屑，也可用选择器。拖放支持空目录，目录选择器只能提供含文件的路径。文件和目录在同一级共享名称，区分大小写。重名时修改名称后整批复检，点击“取消上传”可放弃整批。

文件树中的箭头独立展开或收起分支，点击目录名称选择上传位置，点击文件名称查看路径、大小和索引状态。文件、文件夹和知识库均可确认后永久删除，包含子目录、文件和相关索引任务。范围内有未过期的上传预留时拒绝删除。数据库提交后再清理文件，若提示清理失败，请根据后端日志中的 UUID 核对文件卷。

每批最多 10,000 个文件及目录，每个文件最多 1 GiB。每页串行上传，后端每个进程同时写入最多 3 个文件。完成前请保持页面打开。成功预检会创建目录，意外关闭后未完成文件的名称预留在 24 小时后由下次预检回收。已完成上传的文件交由后台索引进程处理。

Compose 默认端口 8080，可通过 DEEPAGENIX_PORT 修改并同步 DEEPAGENIX_APP_ORIGIN。原文件存于 knowledge_data 卷（容器 /app/knowledge-data），按 UUID 命名，不对外提供静态访问。非容器启动时请在后端工作目录创建可写的 knowledge-data 目录。暂停写入后同时备份和恢复数据库与文件卷。异常断电可能留下无引用文件，应核对 knowledge_entries.storage_id 后再处理。

知识库自动索引 UTF-8 Markdown（`.md`、`.markdown`）和纯文本（`.txt`），每份可索引文档最多 512 KiB。打开知识库的「检索测试」可查看索引状态、执行关键词、向量或混合检索，并展开命中片段。关键词使用 PostgreSQL 全文 GIN 索引，向量使用 pgvector 计算库内精确余弦相似度。非容器运行时，在与后端相同的工作目录和环境中启动 `python -m app.knowledge_worker`。

在文件详情打开「查看片段」，或展开检索结果后点「编辑片段」。保存会更新该片段的正文、关键词和已绑定模型的向量。上传原件和原文行号继续作为来源。

要启用向量检索，在「模型」配置并测试启用的 Embedding 模型，然后在「知识库 → 检索测试 → 索引设置」保存模型。文档片段和向量查询会发送到所选模型服务。更改模型配置后可重建向量，原有关键词索引仍可使用。

在隔离环境初始化上述测试账号后，运行 `Get-Content backend/tests/knowledge_integration.py -Raw | docker compose exec -T backend python -` 验证权限、并发预检、落盘和任务。设置 CHROME_PATH 和 BASE_URL 后运行 `node frontend/tests/knowledge-drag.mjs` 和 `node frontend/tests/knowledge-upload.mjs` 检查拖放、取消、改名与串行上传。运行 `node frontend/tests/knowledge-retrieval.mjs` 检查关键词、混合模式降级及窄屏。运行 `node frontend/tests/knowledge-chunk-editing.mjs` 验证片段保存和版本冲突，可用 `KB_TEST_MODEL_ID` 指定该测试库使用的 Embedding 模型。测试会创建资料，请确保 Compose 项目和访问地址均指向隔离环境。
