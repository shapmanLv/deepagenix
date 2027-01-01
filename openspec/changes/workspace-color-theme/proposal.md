# Proposal

## Why

用户希望在现有夜间界面之外使用明亮的白天模式，并能按使用场景切换。

## What Changes

- 为登录和工作空间提供白天、夜间两种主题及可访问的切换入口。
- 保存用户的主题选择，刷新或重新访问后恢复；没有保存选择时沿用现有夜间模式。
- 覆盖模型页面、配置弹窗、反馈和窄屏布局，保留现有业务功能。

## Capabilities

### New Capabilities
- `workspace-color-theme`: 提供可持久化选择的白天及夜间工作空间外观。

### Modified Capabilities

无。

## Impact

影响前端主题状态、样式和浏览器测试；不修改后端接口或业务数据。
