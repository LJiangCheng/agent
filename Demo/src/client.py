import json
import os
import sys
from dataclasses import dataclass

import requests


# ============================================================
# 自定义异常体系
# ============================================================
# 为了让调用方（如 CLI）能区分不同类型的错误，我们定义了三个异常类：
#   QwenClientError      — 所有客户端异常的基类
#   QwenConnectionError  — 网络/连接问题（服务不可达、超时等）
#   QwenAPIError         — 模型服务返回了 HTTP 错误（4xx/5xx）
# ============================================================

class QwenClientError(Exception):
    """所有 QwenClient 异常的基类。"""
    pass


class QwenConnectionError(QwenClientError):
    """当模型服务不可达或请求超时时抛出。"""
    pass


class QwenAPIError(QwenClientError):
    """当模型服务返回 HTTP 错误状态码时抛出。"""
    pass


@dataclass
class StreamChunk:
    """
    流式响应中的单个事件单元，统一承载文本、推理和工具调用事件。

    属性:
        content:           模型生成的文本增量。纯文本时为非 None。
        reasoning_content: 思考链增量（DeepSeek V4 thinking 模式）。非 thinking 模式为 None。
        tool_call:         已累积完成的工具调用（dict）。无工具调用时为 None。
    """
    content: str | None = None
    reasoning_content: str | None = None
    tool_call: dict | None = None


@dataclass
class ChatResponse:
    """
    API 响应的统一返回结构。

    属性:
        content:           模型的文本回复内容。若模型只返回 tool_calls 而无文本，则为 None。
        tool_calls:        模型声明的工具调用列表。若无工具调用，则为 None。
        reasoning_content: 思考链内容（thinking 模式激活时返回）。默认 None。
    """
    content: str | None
    tool_calls: list[dict] | None
    reasoning_content: str | None = None


def _process_tool_call_deltas(
    delta_tool_calls: list[dict] | None,
    acc: dict[int, dict],
    stream_ended: bool = False,
) -> list[StreamChunk]:
    """
    处理 SSE 流中的 tool_calls 增量，累积并产出完整的 tool_call 事件。

    完成检测规则（与 design.md Decision 3 一致）：
      - 当前批次的 delta 中包含比已累积 index 更高的 index → 更低的 index 已完整
      - 流结束 (stream_ended=True) → 所有累积中的 tool_call 都可产出（含空 arguments）

    参数:
        delta_tool_calls: choices[0].delta.tool_calls 中的原始数组。
        acc:              tool_call 累积器：{index: {id, function_name, function_arguments}}
        stream_ended:     SSE 流已结束，强制产出所有可完成的 tool_call。

    返回:
        已完成的 tool_call StreamChunk 列表。
    """
    completed: list[StreamChunk] = []

    max_idx_in_batch: int | None = None

    # 1. 累积增量 + 记录本批次最大 index
    if delta_tool_calls:
        for tc in delta_tool_calls:
            index = tc.get("index")
            if index is None:
                continue
            if max_idx_in_batch is None or index > max_idx_in_batch:
                max_idx_in_batch = index

            if index not in acc:
                acc[index] = {"id": None, "function_name": None, "function_arguments": ""}

            entry = acc[index]
            if tc.get("id"):
                entry["id"] = tc["id"]

            fn = tc.get("function", {})
            if fn.get("name"):
                entry["function_name"] = fn["name"]
            if fn.get("arguments"):
                entry["function_arguments"] += fn["arguments"]

    # 2. 产出所有 index < max_idx_in_batch 的完整 tool_call
    if max_idx_in_batch is not None:
        completed_indices: list[int] = []
        for idx, entry in acc.items():
            if idx < max_idx_in_batch and entry["id"] is not None and entry["function_name"] is not None:
                tool_call_dict: dict = {
                    "id": entry["id"],
                    "type": "function",
                    "function": {
                        "name": entry["function_name"],
                        "arguments": entry["function_arguments"],
                    },
                }
                completed.append(StreamChunk(tool_call=tool_call_dict))
                completed_indices.append(idx)
        for idx in completed_indices:
            del acc[idx]

    # 3. 流结束时产出所有剩余完整 tool_call + 警告不完整的
    if stream_ended:
        for idx, entry in list(acc.items()):
            if entry["id"] is not None and entry["function_name"] is not None:
                tool_call_dict: dict = {
                    "id": entry["id"],
                    "type": "function",
                    "function": {
                        "name": entry["function_name"],
                        "arguments": entry["function_arguments"],
                    },
                }
                completed.append(StreamChunk(tool_call=tool_call_dict))
                del acc[idx]
            else:
                missing = []
                if entry["id"] is None:
                    missing.append("id")
                if entry["function_name"] is None:
                    missing.append("function.name")
                print(
                    f"[警告] 流结束时发现不完整的 tool_call (index={idx})，"
                    f"缺少字段: {', '.join(missing)}，已丢弃",
                    file=sys.stderr,
                )
                del acc[idx]

    return completed


class QwenClient:
    """
    与内网 Qwen 模型服务通信的 HTTP 客户端。

    采用 OpenAI 兼容的 Chat Completions API 格式，
    大多数本地部署框架（vLLM、Ollama、Xinference 等）都默认支持该格式。
    """

    # 支持的模型列表，供 /model 命令校验和展示
    SUPPORTED_MODELS = ["deepseek-v4-flash", "deepseek-v4-pro"]

    def __init__(
        self,
        base_url: str = None,
        model: str = None,
        api_key: str = None,
        temperature: float = None,
        max_tokens: int = None,
        timeout: int = None,
    ):
        """
        初始化客户端。

        所有参数都支持“传参 > 环境变量 > 默认值”的优先级：
          1. 调用方直接传入的参数
          2. 环境变量（如 QWEN_BASE_URL）
          3. 代码中的默认值

        这样无需修改代码，仅通过 .env 文件或 export 即可切换配置。
        """
        self.base_url = (base_url or os.getenv("QWEN_BASE_URL", "https://api.deepseek.com")).rstrip("/")
        self.model = model or os.getenv("QWEN_MODEL_NAME", "deepseek-v4-flash")
        self.api_key = api_key or os.getenv("QWEN_API_KEY", "")
        self.temperature = temperature if temperature is not None else float(os.getenv("QWEN_TEMPERATURE", "0.7"))
        self.max_tokens = max_tokens if max_tokens is not None else int(os.getenv("QWEN_MAX_TOKENS", "2048"))
        self.timeout = timeout if timeout is not None else int(os.getenv("QWEN_TIMEOUT", "120"))
        # 拼接出完整的 Chat Completions 端点地址
        self.chat_completions_url = f"{self.base_url}/chat/completions"

    def _post(self, payload: dict, stream: bool = False) -> requests.Response:
        """
        底层 POST 请求封装，统一处理网络异常和 HTTP 错误码。

        参数:
            payload: 请求体字典。
            stream:  是否开启流式响应。

        返回:
            requests.Response 对象。

        异常:
            QwenConnectionError: 连接失败或超时。
            QwenAPIError: 模型服务返回了非 2xx HTTP 状态码。
        """
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        try:
            response = requests.post(
                self.chat_completions_url,
                json=payload,
                headers=headers,
                timeout=self.timeout,
                stream=stream,
            )
        except requests.exceptions.Timeout as exc:
            raise QwenConnectionError(
                f"请求超时（{self.timeout}s），模型服务未能及时响应: {self.chat_completions_url}"
            ) from exc
        except requests.exceptions.ConnectionError as exc:
            raise QwenConnectionError(
                f"无法连接到 Qwen 模型服务: {self.chat_completions_url}，"
                "请确认服务已启动且网络可达。"
            ) from exc
        except requests.exceptions.RequestException as exc:
            raise QwenConnectionError(f"网络异常: {exc}") from exc

        if not response.ok:
            try:
                body = response.json()
                error_msg = body.get("error", {}).get("message", response.text)
            except Exception:
                error_msg = response.text
            raise QwenAPIError(
                f"模型服务返回 HTTP {response.status_code}: {error_msg}"
            )

        return response

    def chat(self, messages: list[dict], enable_thinking: bool = False) -> ChatResponse:
        """
        发送一次对话请求并返回模型的回复。

        参数:
            messages:        消息列表，每条消息包含 role（user/assistant）和 content。
            enable_thinking: 是否开启 DeepSeek 思考模式（thinking），默认关闭。

        返回:
            ChatResponse 对象，包含 content、tool_calls（始终为 None）和 reasoning_content。

        异常:
            QwenConnectionError: 连接失败或超时。
            QwenAPIError: 模型服务返回了非 2xx HTTP 状态码。
        """
        # 构造请求体，严格遵循 OpenAI Chat Completions 格式
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "thinking": {"type": "enabled"} if enable_thinking else {"type": "disabled"},
        }

        response = self._post(payload)

        # 解析成功响应，提取 assistant 的回复内容
        try:
            data = response.json()
            message = data["choices"][0]["message"]
            return ChatResponse(
                content=message.get("content"),
                tool_calls=None,
                reasoning_content=message.get("reasoning_content"),
            )
        except (KeyError, IndexError, TypeError) as exc:
            # 如果返回体格式不符合预期，给出明确的异常提示
            raise QwenAPIError(f"模型服务返回了非预期格式: {exc}") from exc

    def chat_stream(self, messages: list[dict]):
        """
        发送一次流式对话请求，逐 chunk 返回模型生成的内容。

        采用 OpenAI SSE（Server-Sent Events）格式：
          - 服务端返回的每一行以 "data: " 开头
          - 每行内容为一个 JSON 对象，其中 choices[0].delta.content 为当前 chunk 的文本
          - 最后一行为 "data: [DONE]"，表示流结束

        参数:
            messages: 消息列表。

        返回:
            一个生成器，逐次 yield 文本片段（str）。
            调用方可通过 for chunk in client.chat_stream(...): 实时消费。

        异常:
            QwenConnectionError: 连接失败或超时。
            QwenAPIError: 模型服务返回了非 2xx HTTP 状态码，或 SSE 格式异常。
        """
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "stream": True,  # 开启流式模式
            "thinking": {"type": "disabled"},  # 禁用思考链
        }

        response = self._post(payload, stream=True)

        # 强制使用 UTF-8 解码，防止中文乱码
        response.encoding = "utf-8"

        # 逐行读取 SSE 流数据
        for line in response.iter_lines(decode_unicode=True):
            if not line:
                # 跳过空行（SSE 规范中空行用于分隔事件）
                continue

            # SSE 数据行以 "data: " 开头，后面紧跟 JSON 负载
            if not line.startswith("data: "):
                continue

            data_str = line[len("data: "):]

            # "[DONE]" 是 OpenAI SSE 的结束标记
            if data_str.strip() == "[DONE]":
                break

            try:
                data = json.loads(data_str)
            except json.JSONDecodeError as exc:
                raise QwenAPIError(f"SSE 数据行解析失败: {exc} (原始数据: {data_str!r})") from exc

            # 提取当前 chunk 的文本增量
            # 注意：某些 chunk 可能不包含 choices（如流开始时的心跳），需安全访问
            choices = data.get("choices")
            if not choices:
                continue

            delta = choices[0].get("delta", {})
            content_chunk = delta.get("content") or ""
            reasoning_chunk = delta.get("reasoning_content") or ""
            if content_chunk or reasoning_chunk:
                yield (content_chunk, reasoning_chunk)

    def chat_with_tools(self, messages: list[dict], tools: list[dict]) -> ChatResponse:
        """
        发送一次支持工具调用的对话请求。

        与 chat() 的区别：
          1. 请求体中额外携带 tools 字段和 tool_choice="auto"
          2. 返回值是 ChatResponse 结构，可同时包含文本内容和工具调用声明
          3. 当模型返回 tool_calls 时，调用方需要执行工具并将结果回传（以 tool 角色消息追加到历史），
             然后再次调用本方法获取模型的最终回复

        参数:
            messages: 消息列表（可包含 user、assistant、tool 角色）。
            tools:    OpenAI 格式的工具定义列表，每个元素为 {"type": "function", "function": {...}}。

        返回:
            ChatResponse 对象，包含 content 和 tool_calls。

        异常:
            QwenConnectionError: 连接失败或超时。
            QwenAPIError: 模型服务返回了非 2xx HTTP 状态码。
        """
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "tools": tools,
            "tool_choice": "auto",  # 允许模型自行决定是否调用工具
            "thinking": {"type": "disabled"},  # 禁用思考链
        }

        response = self._post(payload)

        try:
            data = response.json()
            message = data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError) as exc:
            raise QwenAPIError(f"模型服务返回了非预期格式: {exc}") from exc

        content = message.get("content")
        tool_calls = message.get("tool_calls")

        # 将空列表统一归一化为 None，简化调用方的判断逻辑
        if tool_calls == []:
            tool_calls = None

        return ChatResponse(content=content, tool_calls=tool_calls)

    def chat_stream_with_tools(
        self,
        messages: list[dict],
        tools: list[dict],
        enable_thinking: bool = False,
    ):
        """
        流式对话 + 工具调用协同工作。

        在流式 SSE 解析中同时提取 delta.content（文本增量）、
        delta.reasoning_content（思考链增量）和 delta.tool_calls（工具调用增量），
        产出统一的 StreamChunk 事件。

        参数:
            messages:        消息列表（可包含 user、assistant、tool 角色）。
            tools:            OpenAI 格式的工具定义列表。
            enable_thinking: 是否开启思考模式，默认关闭。

        返回:
            StreamChunk 生成器，按流到达顺序 yield。

        异常:
            QwenConnectionError / QwenAPIError: 与 cache() 一致。
        """
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "tools": tools,
            "tool_choice": "auto",
            "stream": True,
            "thinking": {"type": "enabled"} if enable_thinking else {"type": "disabled"},
        }

        response = self._post(payload, stream=True)
        response.encoding = "utf-8"

        # tool_calls 累积器，按 index 分组
        acc: dict[int, dict] = {}

        for line in response.iter_lines(decode_unicode=True):
            if not line:
                continue
            if not line.startswith("data: "):
                continue

            data_str = line[len("data: "):]
            if data_str.strip() == "[DONE]":
                break

            try:
                data = json.loads(data_str)
            except json.JSONDecodeError as exc:
                raise QwenAPIError(
                    f"SSE 数据行解析失败: {exc} (原始数据: {data_str!r})"
                ) from exc

            choices = data.get("choices")
            if not choices:
                continue

            delta = choices[0].get("delta", {})
            content_chunk = delta.get("content") or ""
            reasoning_chunk = delta.get("reasoning_content") or ""
            raw_tool_calls = delta.get("tool_calls")

            # 1. 产出 content / reasoning 文本 chunk
            if content_chunk or reasoning_chunk:
                yield StreamChunk(
                    content=content_chunk or None,
                    reasoning_content=reasoning_chunk or None,
                )

            # 2. 处理 tool_calls 增量
            if raw_tool_calls:
                completed = _process_tool_call_deltas(raw_tool_calls, acc)
                yield from completed

        # 3. 流结束：产出所有累积完成的 tool_call
        completed = _process_tool_call_deltas(None, acc, stream_ended=True)
        yield from completed
