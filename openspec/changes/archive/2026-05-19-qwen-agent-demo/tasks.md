## 1. 项目初始化

- [x] 1.1 创建项目目录结构（`Demo/src/`, `Demo/sessions/`）并初始化 `Demo/requirements.txt`
- [x] 1.2 添加基础依赖：`requests`、`python-dotenv`
- [x] 1.3 创建配置文件/环境变量模板（`QWEN_BASE_URL`、`QWEN_MODEL_NAME`、`QWEN_MAX_HISTORY_MESSAGES`、`QWEN_TIMEOUT`）
- [x] 1.4 创建 `.gitignore`，排除 `sessions/` 中的历史文件与虚拟环境目录

## 2. Qwen API 客户端

- [x] 2.1 实现 `QwenClient` 类，封装 HTTP POST 请求到 `http://192.168.2.241:8888/v1/chat/completions`
- [x] 2.2 支持 OpenAI Chat Completions 格式的消息列表请求体与响应解析
- [x] 2.3 支持可配置的模型参数（model, temperature, max_tokens, timeout），优先从环境变量读取
- [x] 2.4 实现异常处理：连接超时、HTTP 错误、非 200 状态码，抛出带描述信息的自定义异常

## 3. 多轮对话引擎

- [x] 3.1 实现 `ChatEngine` 类，维护内部消息列表（`role`, `content`）
- [x] 3.2 实现 `add_user_message(text)` 方法，将用户输入追加到历史
- [x] 3.3 实现 `add_assistant_message(text)` 方法，将模型回复追加到历史
- [x] 3.4 实现 `get_messages_for_api()` 方法，返回符合 OpenAI 格式的消息数组
- [x] 3.5 实现 `clear()` 方法，清空当前会话的内存历史

## 4. 记忆管理

- [x] 4.1 实现 `MemoryManager` 类，管理 `sessions/` 目录下的 JSON 文件读写
- [x] 4.2 实现 `save(session_id, messages)` 方法，将消息列表持久化到 `sessions/<session_id>.json`
- [x] 4.3 实现 `load(session_id)` 方法，从 JSON 文件恢复消息列表；文件不存在时返回空列表
- [x] 4.4 实现 `truncate(messages, max_limit)` 方法，按最大消息数限制裁剪历史，保留最近消息
- [x] 4.5 实现 `list_sessions()` 方法，扫描 `sessions/` 目录并返回所有 session ID 及最后修改时间

## 5. CLI 交互界面

- [x] 5.1 使用 `argparse` 实现启动参数解析：`--session-id`, `--temperature`, `--max-tokens`, `--max-history`
- [x] 5.2 实现交互式聊天主循环，打印提示符并等待用户输入
- [x] 5.3 集成 `ChatEngine` 与 `QwenClient`，用户输入后调用模型并打印回复
- [x] 5.4 实现内置命令：`/clear` 清空当前会话，`/save` 保存当前会话，`/sessions` 列出所有会话，`/exit` 或 `/quit` 退出并保存
- [x] 5.5 在 CLI 中集成错误捕获，网络或服务异常时打印友好提示并继续循环

## 6. 集成与验证

- [x] 6.1 编写入口脚本 `main.py`，将各模块串联运行
- [x] 6.2 在本地运行 CLI，验证单轮对话、多轮对话、会话保存/加载、历史裁剪功能正常
- [x] 6.3 模拟服务不可达场景，验证错误提示与程序稳定性
