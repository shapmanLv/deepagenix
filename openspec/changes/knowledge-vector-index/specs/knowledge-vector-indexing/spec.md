# Spec Delta

## Purpose

知识库需要与关键词互补的语义召回。每库绑定已启用的 Embedding 模型，通过后台任务写入 pgvector。

## ADDED Requirements

### Requirement: 按知识库构建向量

管理员 SHALL 能选择已启用的 Embedding 模型，并查看向量索引的等待、完成或失败状态。

#### Scenario: 关键词索引已完成且绑定了可调用模型

- **WHEN** 关键词索引已完成且绑定了可调用模型
- **THEN** 系统将每个切片的向量存入 PostgreSQL

### Requirement: 模型变更与索引隔离

系统 SHALL 在切换模型或重建向量时隔离旧结果，并保留可用关键词索引。

#### Scenario: 模型地址、名称或维度已改变

- **WHEN** 模型地址、名称或维度已改变
- **THEN** 旧向量不会参与搜索，管理员可重新构建向量索引
