# Qwen Agent Demo

一个基于内网 Qwen 大语言模型的轻量级 **Agent 演示项目**，支持多轮对话、对话记忆管理、**流式输出**与**工具调用**。适合新手学习 LLM Agent 的基本架构。

---

## 项目架构

```text
Demo/
├── main.py              # 入口脚本：负责串联所有模块，提供 CLI 交互界面
├── requirements.txt     # Python 依赖列表
├── .env.example         # 环境变量模板
├── .gitignore           # Git 忽略规则
└── src/
    ├── client.py        # Qwen API 客户端：支持普通对话、流式输出、工具调用
    ├── chat_engine.py   # 多轮对话引擎：支持 user/assistant/tool 多种角色
    ├── memory.py        # 记忆管理器：本地 JSON 持久化 + 历史裁剪
    └── tools.py         # 内置工具：当前时间、安全计算器等
```

### 各模块职责

| 模块 | 文件 | 职责说明 |
|---|---|---|
| **入口脚本** | `main.py` | 解析命令行参数 → 加载/创建会话 → 启动交互循环 → 处理内置命令 → 支持流式/工具调用模式切换 |
| **API 客户端** | `src/client.py` | 按照 OpenAI Chat Completions 格式向 Qwen 模型服务发送请求；支持普通对话、SSE 流式、工具调用三种模式 |
| **对话引擎** | `src/chat_engine.py` | 维护消息列表（支持 `user`/`assistant`/`tool` 角色），支持追加消息、工具调用消息、清空历史 |
| **记忆管理** | `src/memory.py` | 将对话历史保存为 `sessions/<session_id>.json`；支持加载已有会话、滑动窗口裁剪、列出所有会话 |
| **内置工具** | `src/tools.py` | 定义 OpenAI function schema 格式的工具声明，实现工具函数与分发执行逻辑 |

### 运行逻辑（数据流）

```
用户输入 ──► main.py ──► ChatEngine.add_user_message()
                              │
                              ▼
                    MemoryManager.truncate()  (裁剪过长的历史)
                              │
                              ▼
         ┌────────────────────┼────────────────────┐
         │                    │                    │
         ▼                    ▼                    ▼
   QwenClient.chat()   QwenClient.chat_stream()  QwenClient.chat_with_tools()
         │                    │                    │
         ▼                    ▼                    ▼
   普通文本回复        SSE 逐 chunk 返回          检测 tool_calls
         │                    │                    │
         ▼                    ▼                    ▼
   打印回复            实时打印（打字机效果）     执行工具 → 回传结果 → 再请求
         │                    │                    │
         └────────────────────┴────────────────────┘
                              │
                              ▼
                    ChatEngine.add_assistant_message()
                              │
                              ▼
                         保存到历史
```

---

## 环境准备

### 1. 安装依赖

```bash
cd Demo
pip install -r requirements.txt
```

依赖说明：
- `requests` — 发送 HTTP 请求到模型服务
- `python-dotenv` — 自动加载 `.env` 文件中的环境变量

### 2. 配置环境变量（可选）

项目内置了默认值，可以直接运行。若需自定义，可复制模板并修改：

```bash
cp .env.example .env
```

`.env` 中可配置的项：

| 变量名 | 默认值 | 说明 |
|---|---|---|
| `QWEN_BASE_URL` | `http://192.168.2.241:8888/v1` | 模型服务地址 |
| `QWEN_MODEL_NAME` | `qwen` | 模型名称 |
| `QWEN_MAX_HISTORY_MESSAGES` | `20` | 保留的最大历史消息条数 |
| `QWEN_TIMEOUT` | `120` | 请求超时时间（秒） |
| `QWEN_ENABLE_STREAMING` | （空，即关闭） | 设为 `true` 开启流式输出 |
| `QWEN_ENABLE_TOOLS` | （空，即关闭） | 设为 `true` 开启工具调用 |

> 也可以通过 `export QWEN_BASE_URL=...` 或在命令行参数中覆盖。

---

## 如何启动

### 启动新会话

```bash
python main.py
```

程序会自动生成一个 UUID 作为会话 ID。

### 指定会话（续聊）

```bash
python main.py --session-id my-demo
```

如果 `sessions/my-demo.json` 存在，会自动恢复历史对话；否则会新建该会话。

### 调整模型参数

```bash
python main.py --temperature 0.5 --max-tokens 1024 --max-history 10
```

| 参数 | 说明 |
|---|---|
| `--session-id` | 会话 ID |
| `--temperature` | 采样温度（0~1，越高回答越随机） |
| `--max-tokens` | 每次回复的最大 token 数 |
| `--max-history` | 上下文窗口保留的消息条数上限 |

---

## 交互命令

在聊天过程中，可以直接输入以下命令：

| 命令 | 作用 |
|---|---|
| `/clear` | 清空当前会话的内存历史（不删除磁盘文件） |
| `/save` | 手动将当前会话保存到磁盘 |
| `/sessions` | 列出所有已保存的会话及其最后修改时间 |
| `/exit` 或 `/quit` | 退出程序，退出前自动保存当前会话 |

---

## 高级功能

### 流式输出

在 `.env` 中设置 `QWEN_ENABLE_STREAMING=true`，启动后模型回复将**逐字实时显示**，无需等待完整响应：

```bash
# .env
QWEN_ENABLE_STREAMING=true
```

效果：
```
You: 你好
Agent: 你 好 ！ 有 什 么 可 以 帮 你 的 ？
```

- 支持 `Ctrl+C` 中途打断，不会将未完成的内容写入历史
- 流式模式下暂不支持工具调用

### 工具调用

在 `.env` 中设置 `QWEN_ENABLE_TOOLS=true`，Agent 可调用内置工具完成特定任务：

```bash
# .env
QWEN_ENABLE_TOOLS=true
```

当前内置工具：

| 工具名 | 说明 | 示例 |
|---|---|---|
| `get_current_time` | 获取当前本地时间 | "现在几点了？" |
| `calculator` | 安全算术计算 | "1 + 2 * 3 等于多少？" |

工具调用流程：
1. 用户提问 → 模型判断需要调用工具
2. Agent 执行工具 → 将结果回传给模型
3. 模型基于工具结果生成最终回复
4. 最多支持 5 轮工具调用，防止无限循环

---

## 常见问题

**Q: 提示 "无法连接到 Qwen 模型服务" 怎么办？**

A: 请检查：
1. 内网 `192.168.2.241:8888` 是否可达（`ping 192.168.2.241`）
2. 模型服务是否已启动（通常可通过浏览器访问 `http://192.168.2.241:8888` 查看状态）
3. 环境变量 `QWEN_BASE_URL` 是否配置正确

**Q: 会话历史保存在哪里？**

A: 默认保存在 `Demo/sessions/` 目录下，每个会话一个 `.json` 文件。该目录已在 `.gitignore` 中排除，不会提交到 Git。

**Q: 为什么需要裁剪历史消息？**

A: 大模型有上下文长度限制。消息太多会导致请求体积过大甚至直接报错。`--max-history` 参数用于控制保留的最近消息条数，旧消息会被丢弃。

---

## 扩展思路

- **Web 界面**：将 `main.py` 中的交互循环替换为 Gradio / Streamlit 界面
- **更多工具**：在 `src/tools.py` 中扩展自定义工具（如查询数据库、调用外部 API、文件操作等）
- **更精准的记忆**：引入 `tiktoken` 做精确 token 计数，替代目前的消息条数裁剪
- **向量数据库**：将历史对话存入向量库，实现基于语义检索的长期记忆
- **异步支持**：将 `requests` 替换为 `httpx` 或 `aiohttp`，支持并发工具调用
