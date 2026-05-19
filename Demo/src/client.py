import os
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


class QwenClient:
    """
    与内网 Qwen 模型服务通信的 HTTP 客户端。

    采用 OpenAI 兼容的 Chat Completions API 格式，
    大多数本地部署框架（vLLM、Ollama、Xinference 等）都默认支持该格式。
    """

    def __init__(
        self,
        base_url: str = None,
        model: str = None,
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
        self.base_url = (base_url or os.getenv("QWEN_BASE_URL", "http://192.168.2.241:8888/v1")).rstrip("/")
        self.model = model or os.getenv("QWEN_MODEL_NAME", "qwen")
        self.temperature = temperature if temperature is not None else float(os.getenv("QWEN_TEMPERATURE", "0.7"))
        self.max_tokens = max_tokens if max_tokens is not None else int(os.getenv("QWEN_MAX_TOKENS", "2048"))
        self.timeout = timeout if timeout is not None else int(os.getenv("QWEN_TIMEOUT", "30"))
        # 拼接出完整的 Chat Completions 端点地址
        self.chat_completions_url = f"{self.base_url}/chat/completions"

    def chat(self, messages: list[dict[str, str]]) -> str:
        """
        发送一次对话请求并返回模型的回复文本。

        参数:
            messages: 消息列表，每条消息包含 role（user/assistant）和 content。

        返回:
            模型生成的 assistant 回复内容。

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
        }

        try:
            # 发送 POST 请求，json=... 会自动设置 Content-Type: application/json
            response = requests.post(
                self.chat_completions_url,
                json=payload,
                timeout=self.timeout,
            )
        except requests.exceptions.Timeout as exc:
            # 请求在 timeout 秒内未得到响应
            raise QwenConnectionError(
                f"请求超时（{self.timeout}s），模型服务未能及时响应: {self.chat_completions_url}"
            ) from exc
        except requests.exceptions.ConnectionError as exc:
            # 无法建立 TCP 连接（服务未启动、IP/端口错误、网络不通等）
            raise QwenConnectionError(
                f"无法连接到 Qwen 模型服务: {self.chat_completions_url}，"
                "请确认服务已启动且网络可达。"
            ) from exc
        except requests.exceptions.RequestException as exc:
            # 其他网络层异常（DNS 失败、SSL 错误等）
            raise QwenConnectionError(f"网络异常: {exc}") from exc

        # 检查 HTTP 状态码，非 2xx 均视为错误
        if not response.ok:
            try:
                # 尝试解析模型服务返回的错误详情
                body = response.json()
                error_msg = body.get("error", {}).get("message", response.text)
            except Exception:
                error_msg = response.text
            raise QwenAPIError(
                f"模型服务返回 HTTP {response.status_code}: {error_msg}"
            )

        # 解析成功响应，提取 assistant 的回复文本
        try:
            data = response.json()
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            # 如果返回体格式不符合预期，给出明确的异常提示
            raise QwenAPIError(f"模型服务返回了非预期格式: {exc}") from exc
