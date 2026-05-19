"""
记忆管理模块 (MemoryManager)
============================
本模块负责将对话历史持久化到本地磁盘，实现"关机后仍能续聊"。

存储策略：
  - 每个会话对应一个 JSON 文件：sessions/<session_id>.json
  - JSON 内部直接保存 OpenAI 格式的消息列表
  - 目录不存在时自动创建（mkdir(parents=True, exist_ok=True)）
"""

import json
import os
from datetime import datetime
from pathlib import Path


class MemoryManager:
    """使用本地 JSON 文件持久化对话历史。"""

    def __init__(self, sessions_dir: str = None):
        """
        初始化记忆管理器。

        参数:
            sessions_dir: 会话文件存放目录。
                          默认读取环境变量 QWEN_SESSIONS_DIR，
                          若未设置则使用当前目录下的 sessions/ 文件夹。
        """
        self.sessions_dir = Path(sessions_dir or os.getenv("QWEN_SESSIONS_DIR", "sessions"))
        # 自动创建目录（包括上级目录），若已存在则不报错
        self.sessions_dir.mkdir(parents=True, exist_ok=True)

    def _session_path(self, session_id: str) -> Path:
        """根据 session_id 生成对应的磁盘文件路径。"""
        return self.sessions_dir / f"{session_id}.json"

    def save(self, session_id: str, messages: list[dict[str, str]]) -> None:
        """
        将对话历史保存到磁盘。

        参数:
            session_id: 会话唯一标识（文件名前缀）。
            messages:   要保存的消息列表。
        """
        path = self._session_path(session_id)
        with open(path, "w", encoding="utf-8") as f:
            # ensure_ascii=False 保证中文不会被转义成 \uXXXX
            json.dump(messages, f, ensure_ascii=False, indent=2)

    def load(self, session_id: str) -> list[dict[str, str]]:
        """
        从磁盘加载对话历史。

        返回:
            消息列表。如果文件不存在，返回空列表（表示新会话）。
        """
        path = self._session_path(session_id)
        if not path.exists():
            return []
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    @staticmethod
    def truncate(messages: list[dict[str, str]], max_limit: int) -> list[dict[str, str]]:
        """
        滑动窗口裁剪：仅保留最近 max_limit 条消息。

        为什么需要裁剪？
          大模型有上下文长度限制（token 上限）。如果历史消息太多，
          请求会过大甚至直接报错。通过限制消息数量，
          可以简单有效地控制每次请求的规模。

        参数:
            messages:   原始完整消息列表。
            max_limit:  允许保留的最大消息条数。

        返回:
            裁剪后的消息列表（最近的消息在尾部）。
        """
        if len(messages) <= max_limit:
            return list(messages)
        # 取列表后段，保留最近的消息
        return messages[-max_limit:]

    def list_sessions(self) -> list[dict]:
        """
        扫描 sessions/ 目录，列出所有已保存的会话。

        返回:
            包含 session_id 和 last_modified（最后修改时间）的字典列表，
            按时间倒序排列（最新的在前面）。
        """
        sessions = []
        for file_path in self.sessions_dir.glob("*.json"):
            stat = file_path.stat()
            sessions.append({
                "session_id": file_path.stem,  # 去掉 .json 后缀
                "last_modified": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            })
        return sorted(sessions, key=lambda s: s["last_modified"], reverse=True)
