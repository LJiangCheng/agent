## 1. QwenClient 配置迁移 (client.py)

- [x] 1.1 修改默认 `base_url` 为 `https://api.deepseek.com`
- [x] 1.2 修改默认 `model` 为 `deepseek-v4-flash`
- [x] 1.3 新增 `api_key` 构造参数，从 `QWEN_API_KEY` 环境变量读取
- [x] 1.4 在 `_post()` 方法中添加 `Authorization: Bearer <api_key>` 请求头
- [x] 1.5 添加 `SUPPORTED_MODELS` 类级别常量 `["deepseek-v4-flash", "deepseek-v4-pro"]`

## 2. CLI 动态模型切换 (main.py)

- [x] 2.1 新增 `/model` 命令处理逻辑：无参数时显示当前模型，带参数时切换模型
- [x] 2.2 支持简写：`/model flash` → `deepseek-v4-flash`，`/model pro` → `deepseek-v4-pro`
- [x] 2.3 无效模型名时提示可用模型列表，保持当前模型不变
- [x] 2.4 更新 `print_welcome()` 中的标题和帮助信息，移除"Qwen"品牌字样
- [x] 2.5 在 `/model` 切换后打印确认信息，指示新模型名称

## 3. 环境变量更新 (.env.example)

- [x] 3.1 更新 `QWEN_BASE_URL` 为 `https://api.deepseek.com`
- [x] 3.2 更新 `QWEN_MODEL_NAME` 为 `deepseek-v4-flash`
- [x] 3.3 新增 `QWEN_API_KEY` 配置项（包含注释提醒用户使用独立 .env 文件）

## 4. 验证

- [ ] 4.1 运行 `python main.py`，确认默认连接 DeepSeek API 并成功对话
- [ ] 4.2 测试 `/model pro` 切换模型，确认后续对话使用新模型
- [ ] 4.3 测试 `/model flash` 切回 flash 模型
- [ ] 4.4 测试 `/model invalid` 输入无效模型名，确认显示错误提示
- [ ] 4.5 测试流式输出（`QWEN_ENABLE_STREAMING=true`）在 DeepSeek 下正常工作
- [ ] 4.6 测试工具调用（`QWEN_ENABLE_TOOLS=true`）在 DeepSeek 下正常工作
