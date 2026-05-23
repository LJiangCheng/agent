## ADDED Requirements

### Requirement: DeepSeek API 端点配置
QwenClient SHALL 默认使用 DeepSeek 云端 API 端点 `https://api.deepseek.com` 作为 base_url，默认模型为 `deepseek-v4-flash`。

#### Scenario: 默认连接 DeepSeek
- **WHEN** 用户未设置 `QWEN_BASE_URL` 和 `QWEN_MODEL_NAME` 环境变量
- **THEN** QwenClient 使用 `https://api.deepseek.com` 作为 base_url，`deepseek-v4-flash` 作为 model

#### Scenario: 环境变量覆盖
- **WHEN** 用户设置了 `QWEN_BASE_URL=https://custom.api.com` 和 `QWEN_MODEL_NAME=custom-model`
- **THEN** QwenClient 使用用户指定的 base_url 和 model

### Requirement: Bearer Token 认证
QwenClient SHALL 在所有 API 请求的 HTTP 头中携带 `Authorization: Bearer <api_key>`，api_key 优先从构造参数读取，其次从 `QWEN_API_KEY` 环境变量读取。

#### Scenario: 携带 API Key 发起请求
- **WHEN** QwenClient 发起 Chat Completions 请求
- **THEN** 请求头包含 `Authorization: Bearer <api_key>`（用户配置的密钥）

#### Scenario: 未配置 API Key
- **WHEN** 未设置 `QWEN_API_KEY` 且未通过构造参数传入 api_key
- **THEN** API 返回 401 错误，客户端以 `QwenAPIError` 形式向上抛出
