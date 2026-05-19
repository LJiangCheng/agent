## Context

内网已部署 Qwen 大语言模型服务，地址为 `192.168.2.241:8888`。当前缺少一个可直接运行的 Agent Demo 来验证模型的多轮对话能力与记忆管理效果。本设计旨在构建一个轻量级、可快速部署的命令行 Agent，用于技术验证与交互体验评估。

## Goals / Non-Goals

**Goals:**
- 提供可运行的 CLI Agent Demo，能正确调用内网 Qwen 模型服务。
- 实现多轮对话上下文传递，确保模型能基于历史对话进行回复。
- 实现对话记忆管理，支持会话级历史存储、加载与上下文窗口裁剪。
- 代码结构清晰，便于后续扩展为 Web 服务或其他客户端。

**Non-Goals:**
- 不实现生产级的高并发、分布式部署或复杂的身份认证。
- 不实现持久化数据库（如 MySQL、PostgreSQL），仅使用本地文件或内存存储。
- 不实现 Function Calling / Tool Use 等高级 Agent 能力。
- 不覆盖模型服务的部署与运维。

## Decisions

- **技术栈：Python + `requests` + 本地 JSON 文件存储**
  - 选择 Python 是因为团队熟悉、生态成熟、AI SDK 支持好。
  - 使用 `requests` 库进行 HTTP 调用，而非重量级 SDK，因为内网模型服务通常提供兼容 OpenAI 的 HTTP API，轻量封装即可。
  - 对话历史使用本地 JSON 文件存储，避免引入数据库依赖，保持 Demo 轻量。

- **API 协议：兼容 OpenAI Chat Completions 格式**
  - 大多数本地部署的 Qwen 模型（如 vLLM、Ollama、Xinference）默认提供 OpenAI-compatible API。
  - 采用该格式可最大化兼容性，若未来切换模型服务也无需大幅改动。
  - 基础 URL 固定为 `http://192.168.2.241:8888/v1`，模型名称默认为 `qwen`（可配置）。

- **记忆管理策略：滑动窗口 + 最大 token 估算裁剪**
  - 由于 Demo 场景不需要复杂记忆算法，采用滑动窗口保留最近 N 轮对话。
  - 同时引入最大消息数限制（如保留最近 20 条消息），防止历史过长导致请求体积过大。
  - 不引入精确 token 计数器，使用消息条数作为简易裁剪指标，保持实现简单。

- **项目目录结构：所有代码放置在 `Demo/` 目录下**
  - 为便于与现有仓库中的其他内容隔离，Demo 项目代码统一放在 `Demo/` 目录下。
  - `Demo/` 下包含 `src/`（源代码）、`sessions/`（会话存储）、`requirements.txt` 和入口脚本等。

- **会话管理：单 CLI 进程即一个会话**
  - 启动 CLI 时支持指定 `--session-id`，不指定则自动生成 UUID。
  - 会话历史保存在 `Demo/sessions/<session_id>.json` 中，进程退出后下次可基于相同 session ID 恢复对话。

## Risks / Trade-offs

- **[Risk] 模型服务 API 格式假设错误** → **Mitigation**: 在 `qwen-api-client` 中封装一层抽象，若实际服务格式不同，仅需调整底层请求/响应解析逻辑，上层无需改动。
- **[Risk] 内网地址不可达或模型服务异常** → **Mitigation**: 在 API 客户端中增加超时、重试与友好的错误提示，CLI 捕获异常后提示用户检查网络与模型服务状态。
- **[Risk] 上下文窗口超出模型限制导致报错** → **Mitigation**: 通过 `memory-management` 的滑动窗口与最大消息数限制进行预裁剪；若仍触发，API 客户端捕获模型返回的错误并提示用户清空历史。
- **[Trade-off] 使用消息条数而非精确 token 数进行裁剪** → 实现更简单，但可能在单条消息极长时仍超出窗口。Demo 阶段可接受，若后续精确控制可引入 `tiktoken`。

## Migration Plan

- 无迁移步骤。本项目为全新 Demo，克隆/下载代码后安装 Python 依赖即可运行。
- 回滚策略：直接删除项目目录与会话历史文件即可。

## Open Questions

- 内网 `192.168.2.241:8888` 的具体 API 文档或 endpoint 路径是否需要确认（如 `/v1/chat/completions` 是否可用）？
- 模型服务是否支持流式输出（SSE）？若支持，CLI 是否默认启用流式展示以提升体验？
