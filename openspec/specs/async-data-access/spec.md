# async-data-access Specification

## Purpose

为未来需要并发查询的异步业务提供隔离的数据库访问和 Embedding 调用入口。

## Requirements

### Requirement: 异步数据库会话
系统 SHALL 为异步业务提供可独立创建和释放的 PostgreSQL 会话，允许并发任务使用不同会话，并在退出时释放资源。

#### Scenario: 并发读取
- **WHEN** 两个异步任务分别创建会话并查询数据库
- **THEN** 两个查询可并发等待且不共享会话或事务

#### Scenario: 未提交事务退出
- **WHEN** 异步会话在事务未提交时退出或任务取消
- **THEN** 未提交的变更回滚且连接被释放

### Requirement: 异步 Embedding 入口
系统 SHALL 提供不阻塞事件循环的异步 Embedding 入口，保持同步入口的模型检查、出站安全策略、结果与错误语义。

#### Scenario: 异步调用
- **WHEN** 异步业务请求可用的 Embedding 模型
- **THEN** 调用期间事件循环可继续处理其他任务，并返回与同步入口一致的结果

### Requirement: 同步兼容性
系统 SHALL 保留现有同步管理接口和数据库迁移行为。

#### Scenario: 现有同步接口
- **WHEN** 管理员使用现有认证和模型管理接口
- **THEN** 接口继续按现有契约工作
