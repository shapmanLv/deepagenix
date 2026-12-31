# Design

## Context

会话 cookie 随机生成且以哈希形式存储；当前 `/api/auth/me` 重新生成 CSRF token 并覆盖数据库哈希，导致旧标签页失效。

## Goals / Non-Goals

**Goals:** 同一会话重复读取不使其他标签页的 token 失效，保留来源和 token 校验，兼容已有有效会话。

**Non-Goals:** 不改变认证模型、代理限流或实现知识库。

## Decisions

- 使用会话 cookie 作为密钥，结合固定领域标识通过 HMAC-SHA256 生成会话专属 CSRF token；会话 cookie 保持 HttpOnly 且不返回给客户端脚本。
- 登录及会话读取返回相同派生 token。验证同时接受已有会话中原先存储的 token 哈希，直至会话过期；不会因读取而修改数据库中的原有哈希。
- 所有状态修改接口继续检查来源和有效会话；退出使用相同的写操作校验。
- 针对真实数据库测试同会话多标签页、旧 token 兼容、跨会话 token、无效来源、过期和退出行为。

## Risks / Trade-offs

- [旧 token 在现有会话有效期内仍可使用] → 与部署前会话行为保持兼容，退出或会话过期后失效。
- [会话 cookie 泄露] → 会话本身即已泄露；维持 HttpOnly、SameSite 和生产 HTTPS 配置。
