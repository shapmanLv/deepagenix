# Proposal

## Why

资料上传后，管理员需要检查并修正单个切片，同时缩小重索引的影响范围。

## What Changes

- 从文件详情浏览已索引片段，从检索结果打开命中的片段。
- 保存正文后，立即更新该片段的关键词索引，并在已绑定模型时更新该片段的向量。

## Capabilities

### New Capabilities

- `knowledge-chunk-editing` 查看、编辑和重索引单个片段。

### Modified Capabilities

## Impact

FastAPI、PostgreSQL 片段和向量、React 知识库工作空间。
