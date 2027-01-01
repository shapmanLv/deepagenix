# embedding-integration Specification

## Purpose

为知识库等后续业务提供统一的 Embedding 调用能力，通过已配置的模型连接生成向量，并能独立验证具体模型是否可用。

## Requirements

### Requirement: Embedding 调用
系统 SHALL 通过统一入口使用已启用的 OpenAI 兼容 Embedding 模型将输入文本转换为向量，并验证返回维度与配置一致。

#### Scenario: 调用成功
- **WHEN** 业务提交有效文本及可用的 Embedding 模型引用
- **THEN** 系统返回对应向量，且维度与模型配置一致

#### Scenario: 返回维度不匹配
- **WHEN** 服务返回的向量维度与模型配置不同
- **THEN** 系统拒绝该结果并报告维度不匹配

#### Scenario: 模型不可用
- **WHEN** 业务调用已停用或不支持 Embedding 调用的模型
- **THEN** 系统拒绝调用并返回明确错误

### Requirement: 模型调用测试
系统 SHALL 允许管理员使用测试文本单独测试 Embedding 模型，显示成功或不泄露凭据的失败原因。

#### Scenario: 连接可达但模型不可用
- **WHEN** 服务连接可达但指定模型调用失败
- **THEN** 系统报告模型测试失败，不将连接可达视为模型可用
