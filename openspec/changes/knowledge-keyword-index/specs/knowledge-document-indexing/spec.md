# Spec Delta

## Purpose

现有上传任务需要生成可检索的文本索引。后台消费已有和新上传的任务，解析 Markdown 与纯文本，写入 PostgreSQL 关键词索引。

## ADDED Requirements

### Requirement: 可检索的文件切片

系统 SHALL 自动处理旧任务和新上传的 UTF-8 Markdown 或纯文本，保存可引用的切片和 PostgreSQL 关键词索引，并反馈处理状态。

#### Scenario: 上传中文 Markdown 或已有等待索引的文件

- **WHEN** 上传中文 Markdown 或已有等待索引的文件
- **THEN** 工作进程可生成带标题和行号的切片，并通过中文词项查到该文件

### Requirement: 任务恢复与清理

系统 SHALL 在删除文件时清除索引，在工作进程重启后恢复过期租约。

#### Scenario: 处理中的文件被删除

- **WHEN** 处理中的文件被删除
- **THEN** 数据库不保留该文件切片，迟到任务不能恢复文件
