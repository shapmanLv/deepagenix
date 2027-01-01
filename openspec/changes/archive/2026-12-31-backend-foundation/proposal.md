# Proposal

## Why

模型管理及未来功能需要共享的服务、数据库和管理员身份基础，也需要开箱可用的本地部署方式。

## What Changes

- 使用 Python、FastAPI 和 PostgreSQL 建立前后端分离的服务基础；使用 Alembic 管理迁移。
- 提供管理员账号密码登录及受保护接口，提供安全的初始管理员配置。
- 以 Docker 部署前后端，使用根目录 docker-compose.yml 启动服务及 PostgreSQL。
- 不包含注册、多租户、计费或知识库业务。

## Capabilities

### New Capabilities
- `admin-authentication`: 管理员身份验证及受保护的服务访问。
- `local-deployment`: 本地容器部署、数据库持久化和迁移。

### Modified Capabilities

无。

## Impact

新增 FastAPI 服务、数据库迁移与容器配置；React 工作空间和模型管理依赖该基础。现有工作区没有应用源码，需从现有空工作区建立基础。
