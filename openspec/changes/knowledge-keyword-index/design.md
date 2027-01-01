# Design

## Context

上传事务已经创建 `waiting_index`，原件以 UUID 落盘。

## Goals / Non-Goals

**Goals:** 后台消费已有和新上传的任务，解析 Markdown 与纯文本，写入 PostgreSQL 关键词索引。

**Non-Goals:** 首期支持 UTF-8 Markdown 与纯文本。PDF、Office、图片和 OCR 留待后续扩展。

## Decisions

用独立 Compose worker 消费任务。先支持 UTF-8 Markdown 和纯文本，按段及标题切片，单文件最多 512 KiB。保存标题和行号供结果引用。中文单字及相邻双字、其他文字词项归一化后进入 PostgreSQL tsvector 和 GIN。

## Risks / Trade-offs

短事务领取租约，超时任务能重新领取。以租约令牌校验提交，切片随任务级联删除。图片和其他格式保留原件并标为不支持。
