# Proposal

## Why

未来知识库需要并发执行向量和关键词查询。当前数据库会话与 Embedding 调用均为同步接口，直接在异步业务中使用会阻塞事件循环。

## What Changes

- 提供独立的异步数据库引擎和会话边界，支持并发任务各自持有会话并正确释放资源。
- 为现有 Embedding 调用提供不阻塞事件循环的异步入口，保持现有安全策略和错误行为。
- 保留现有同步管理接口、命令和 Alembic 迁移；验证异步事务、并发和现有行为。
- 不实现知识库、向量检索、关键词检索或结果融合。

## Capabilities

### New Capabilities
- `async-data-access`: 为异步业务提供隔离的数据库会话及非阻塞的 Embedding 调用边界。

### Modified Capabilities

无。

## Impact

影响后端数据库连接、应用生命周期、Embedding 业务接口及测试与部署文档；现有 PostgreSQL、psycopg 和 SQLAlchemy 依赖继续使用。
