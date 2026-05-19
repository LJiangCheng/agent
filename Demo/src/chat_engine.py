"""
多轮对话引擎 (ChatEngine)
==========================
本模块负责在内存中维护一段对话的完整上下文。

核心概念：
  - 每条消息都是一个字典：{"role": "user"|"assistant", "content": "..."}
  - 消息按时间顺序追加，形成 message list
  - 该列表可直接送入 QwenClient.chat()，作为多轮对话的上下文
"""


class ChatEngine:
    """管理多轮对话的上下文（内存中的消息列表）。"""

    def __init__(self):
        # _messages 是内部存储，每条记录代表一轮对话
        self._messages: list[dict[str, str]] = []

    def add_user_message(self, text: str) -> None:
        """将用户的输入追加到对话历史。"""
        self._messages.append({"role": "user", "content": text})

    def add_assistant_message(self, text: str) -> None:
        """将模型（assistant）的回复追加到对话历史。"""
        self._messages.append({"role": "assistant", "content": text})

    def get_messages_for_api(self) -> list[dict[str, str]]:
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
    def messages(self) -> list[dict[str, str]]:
        """
        直接访问内部消息列表（供 MemoryManager 读写使用）。

        使用 property 而不是直接暴露变量，可以在未来需要时
        轻松加入校验逻辑（例如检查消息格式）。
        """
        return self._messages

    @messages.setter
    def messages(self, value: list[dict[str, str]]) -> None:
        """批量替换内部消息列表（用于从磁盘恢复历史对话）。"""
        self._messages = list(value)
