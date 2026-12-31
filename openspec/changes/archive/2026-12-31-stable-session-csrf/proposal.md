# Proposal

## Why

当前会话读取接口每次轮换 CSRF token，导致已打开的其他标签页无法继续执行写操作。需要维持会话保护，同时让多个标签页独立读取会话。

## What Changes

- 为每个会话提供稳定的 CSRF token，允许重复读取及多个标签页并发写入。
- 保留来源校验、会话过期检查和 CSRF 验证，并兼容部署前仍有效的会话。
- 增加针对真实 PostgreSQL、认证与多标签页行为的回归验证。

## Capabilities

### New Capabilities
- `multi-tab-session`: 保持同一管理员会话下多个标签页的安全写操作可用。

### Modified Capabilities

无。

## Impact

影响认证服务及测试；不改变数据库结构、现有接口路径或响应字段。
