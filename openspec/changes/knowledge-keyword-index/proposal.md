# Proposal

## Why

现有上传任务需要生成可检索的文本索引。

## What Changes

- 后台消费已有和新上传的任务，解析 Markdown 与纯文本，写入 PostgreSQL 关键词索引。

## Capabilities

### New Capabilities

- `knowledge-document-indexing` 解析、切片及任务生命周期。

### Modified Capabilities

## Impact

FastAPI 数据层、Alembic、Compose。
