# Proposal

## Why

知识库需要与关键词互补的语义召回。

## What Changes

- 每库绑定已启用的 Embedding 模型，通过后台任务写入 pgvector。

## Capabilities

### New Capabilities

- `knowledge-vector-indexing` 模型绑定、向量索引及重新构建。

### Modified Capabilities

## Impact

依赖 `knowledge-keyword-index`，复用模型目录、凭据和 Embedding 调用。
