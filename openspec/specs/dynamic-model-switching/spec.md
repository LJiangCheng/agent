## ADDED Requirements

### Requirement: CLI 模型切换命令
系统 SHALL 支持在 CLI 对话中通过 `/model` 命令查看或切换当前使用的模型。

#### Scenario: 查看当前模型
- **WHEN** 用户输入 `/model`（不带参数）
- **THEN** 系统显示当前正在使用的模型名称

#### Scenario: 切换到 flash 模型
- **WHEN** 用户输入 `/model flash` 或 `/model deepseek-v4-flash`
- **THEN** 系统将当前模型切换为 `deepseek-v4-flash` 并显示确认信息

#### Scenario: 切换到 pro 模型
- **WHEN** 用户输入 `/model pro` 或 `/model deepseek-v4-pro`
- **THEN** 系统将当前模型切换为 `deepseek-v4-pro` 并显示确认信息

#### Scenario: 输入无效模型名
- **WHEN** 用户输入 `/model invalid-model`
- **THEN** 系统显示错误提示，列出可用的模型选项（deepseek-v4-flash / deepseek-v4-pro），当前模型不变

### Requirement: 模型列表可扩展
QwenClient SHALL 维护一个支持模型列表，允许调用方查询可用模型。

#### Scenario: 查询可用模型列表
- **WHEN** 调用方访问 `QwenClient.SUPPORTED_MODELS`
- **THEN** 返回包含 `deepseek-v4-flash` 和 `deepseek-v4-pro` 的列表

#### Scenario: 运行时切换模型立即生效
- **WHEN** 用户通过 `/model` 命令切换模型后立即发送新消息
- **THEN** 下一条 API 请求使用新切换的模型名称
