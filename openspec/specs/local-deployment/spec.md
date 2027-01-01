# local-deployment Specification

## Purpose

提供可重复的本地启动和数据库升级方式，让贡献者能够使用容器运行前后端与数据库，同时保留数据并安全管理配置。

## Requirements

### Requirement: 本地容器启动
项目 SHALL 提供 Compose 配置启动前端、后端和 PostgreSQL，并说明配置、初始化和访问方法。

#### Scenario: 首次启动
- **WHEN** 操作者按文档准备配置并启动服务
- **THEN** 服务可访问，数据库可连接，且迁移和管理员初始化步骤清楚可执行

### Requirement: 数据库持久化与迁移
系统 SHALL 保持数据库数据跨容器重建持久化，并提供版本化数据库迁移与受控执行方式。

#### Scenario: 重建容器
- **WHEN** 操作者在保留数据卷的情况下重建服务容器
- **THEN** 数据仍然存在且迁移状态可检查

### Requirement: 外部化敏感配置
系统 SHALL 从部署配置获取密钥和数据库凭据，不将真实凭据放入镜像或版本控制。

#### Scenario: 缺少必要配置
- **WHEN** 必需密钥或凭据未提供
- **THEN** 系统明确提示缺失配置且不使用不安全的默认凭据
