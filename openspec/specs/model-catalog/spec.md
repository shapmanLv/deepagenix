# model-catalog Specification

## Purpose

为工作空间提供全局模型目录，统一描述不同服务连接下的模型、输入输出模态及其能力，并支持未来业务引用。

## Requirements

### Requirement: 手动管理模型
系统 SHALL 允许管理员在连接下手动创建、查看、编辑、启用、停用和删除模型，记录模型标识和显示名称。

#### Scenario: 添加模型
- **WHEN** 管理员选择连接并提交有效模型信息
- **THEN** 系统保存模型并在目录中显示，无需自动发现

### Requirement: 能力和模态
系统 SHALL 分别记录模型声明的能力和输入输出模态，并区分已登记能力与系统已实现的调用能力。

#### Scenario: 登记尚不支持调用的能力
- **WHEN** 管理员登记图像等尚未实现调用的能力
- **THEN** 界面显示该能力已登记但当前不可调用

### Requirement: Embedding 配置
系统 SHALL 为 Embedding 模型记录正整数向量维度，并允许业务筛选已启用且可调用的 Embedding 模型。

#### Scenario: 选择模型
- **WHEN** 业务请求可用的 Embedding 模型
- **THEN** 系统仅返回已启用且具备已实现 Embedding 调用能力的模型及其维度

### Requirement: 引用保护
系统 SHALL 阻止删除被业务引用的模型，并在停用或更改影响索引的配置前提示引用影响。

#### Scenario: 删除被引用模型
- **WHEN** 管理员删除已被业务引用的模型
- **THEN** 系统拒绝删除并说明引用关系
