# Proposal

## Why

Deep Agenix 将逐步汇集知识库、Skill 等能力，需要可共享的模型接入基础。首先支持 Embedding，为知识库提供基础，同时避免将模型管理绑定到单一业务。

## What Changes

- 提供全局服务连接及手动维护的模型目录，优先接入 OpenAI 兼容接口。
- 区分模型能力、输入输出模态和系统实际支持的调用能力，提供工作空间风格的配置体验。
- 提供连接和 Embedding 模型测试，以及供未来业务使用的统一 Embedding 调用入口。
- 安全保存凭据，为引用保护和未来用量计费扩展预留边界。
- 不包含模型自动发现、其他模态调用、知识库实现、调用统计或计费。

## Capabilities

### New Capabilities
- `model-connections`: 管理全局服务连接及其凭据和连接测试。
- `model-catalog`: 手动管理模型、能力、模态、状态及引用保护。
- `embedding-integration`: 测试和调用 OpenAI 兼容 Embedding 模型。

### Modified Capabilities

无。

## Impact

需要新增模型配置持久化、服务接口、凭据保护、OpenAI 兼容适配器和工作空间界面。依赖 `backend-foundation` 的 FastAPI、PostgreSQL、Alembic、管理员认证和部署基础，以及 `workspace-experience` 的 React 工作空间和视觉规范。当前工作区没有可用的应用源码，不假设已删除文件仍为现行架构。
