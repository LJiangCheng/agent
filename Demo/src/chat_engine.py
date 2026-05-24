"""
多轮对话引擎 (ChatEngine)
==========================
本模块负责在内存中维护一段对话的完整上下文。

核心概念：
  - 每条消息都是一个字典，包含 role 和 content 等字段
  - 支持的角色：user、assistant、tool
  - assistant 消息可额外携带 tool_calls（模型声明要调用的工具）
  - tool 消息用于回传工具执行结果，必须携带 tool_call_id
  - 消息按时间顺序追加，形成 message list
  - 该列表可直接送入 QwenClient.chat() 或 QwenClient.chat_with_tools()，作为多轮对话的上下文
"""


class ChatEngine:
    """管理多轮对话的上下文（内存中的消息列表）。"""

    def __init__(self):
        # _messages 是内部存储，每条记录代表一轮对话
        # 类型放宽为 list[dict]，以兼容 tool_calls、tool_call_id 等非字符串字段
        self._messages: list[dict] = []

    def add_user_message(self, text: str) -> None:
        """将用户的输入追加到对话历史。"""
        self._messages.append({"role": "user", "content": text})

    def add_assistant_message(self, text: str, reasoning_content: str | None = None) -> None:
        """将模型（assistant）的纯文本回复追加到对话历史。
        
        DeepSeek V4 thinking 模式下会返回 reasoning_content，必须回传以保持对话连续性。
        """
        msg: dict = {"role": "assistant", "content": text}
        if reasoning_content:
            msg["reasoning_content"] = reasoning_content
        self._messages.append(msg)

    def add_assistant_message_with_tool_calls(self, tool_calls: list[dict], content: str | None = None, reasoning_content: str | None = None) -> None:
        """
        将模型声明的工具调用请求追加到对话历史。

        OpenAI 格式要求：当 assistant 要调用工具时，其消息必须包含 tool_calls 列表，
        content 通常为 null。后续请求中必须保留此消息，否则模型无法正确关联 tool 结果。

        DeepSeek V4 thinking 模式下，reasoning_content 必须一并回传，否则 API 报 400 错误。
        """
        msg: dict = {"role": "assistant", "content": content, "tool_calls": tool_calls}
        if reasoning_content:
            msg["reasoning_content"] = reasoning_content
        self._messages.append(msg)

    def add_tool_message(self, tool_call_id: str, content: str) -> None:
        """
        将工具执行结果以 tool 角色追加到对话历史。

        OpenAI 格式要求：tool 消息必须携带 tool_call_id，与 assistant 消息中的 tool_calls[i].id 一一对应，
        这样模型才能知道该结果是针对哪一次工具调用的响应。
        """
        self._messages.append({"role": "tool", "tool_call_id": tool_call_id, "content": content})

    def get_messages_for_api(self) -> list[dict]:
        """
        返回符合 OpenAI Chat Completions 格式的消息数组。

        注意：这里返回的是列表的拷贝（list(self._messages)），
        避免外部代码意外修改内部状态。
        """
        return list(self._messages)

    def clear(self) -> None:
        """清空当前内存中的全部对话历史，相当于开启一次新对话。"""
        self._messages.clear()

    @property
    def messages(self) -> list[dict]:
        """
        直接访问内部消息列表（供 MemoryManager 读写使用）。

        使用 property 而不是直接暴露变量，可以在未来需要时
        轻松加入校验逻辑（例如检查消息格式）。
        """
        return self._messages

    @messages.setter
    def messages(self, value: list[dict]) -> None:
        """批量替换内部消息列表（用于从磁盘恢复历史对话）。"""
        self._messages = list(value)
