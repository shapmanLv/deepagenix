# multi-tab-session Specification

## Purpose

支持同一管理员会话下的多个工作空间标签页安全操作。

## Requirements

### Requirement: 多标签页 CSRF 稳定性
系统 SHALL 确保同一会话的会话读取不会使其他标签页已获得的有效 CSRF token 失效。

#### Scenario: 多个标签页读取并写入
- **WHEN** 两个标签页使用同一会话读取会话信息
- **THEN** 两个标签页均可使用各自有效 token 执行受保护操作

### Requirement: 会话写操作保护
系统 SHALL 在状态修改时验证有效会话、请求来源和该会话的 CSRF token。

#### Scenario: 使用其他会话的 token
- **WHEN** 客户端提交不同会话的 CSRF token
- **THEN** 系统拒绝该写操作

#### Scenario: 已有会话迁移
- **WHEN** 升级前已登录的会话仍然有效
- **THEN** 原有有效 token 和新读取的会话 token 在该会话存续期间均可使用
