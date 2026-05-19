#!/usr/bin/env python3
"""
Qwen Agent Demo —— 入口脚本
============================
本脚本负责把各个模块串联起来，提供一个可交互的命令行界面。

运行方式:
    python main.py                    # 启动新会话（自动生成 UUID）
    python main.py --session-id demo  # 指定会话 ID，可续聊
    python main.py --temperature 0.5  # 调整模型参数

交互命令（在聊天过程中输入）:
    /clear    — 清空当前对话历史
    /save     — 手动保存当前会话
    /sessions — 查看所有已保存的会话
    /exit     — 退出并自动保存
"""

import argparse
import os
import sys
import uuid
from pathlib import Path

from dotenv import load_dotenv

from src.chat_engine import ChatEngine
from src.client import QwenClient, QwenClientError
from src.memory import MemoryManager


def parse_args() -> argparse.Namespace:
    """解析命令行参数，支持会话配置和模型参数覆盖。"""
    parser = argparse.ArgumentParser(description="Qwen Agent Demo CLI")
    parser.add_argument("--session-id", type=str, default=None,
                        help="会话 ID，用于加载已有会话或创建指定名称的新会话")
    parser.add_argument("--temperature", type=float, default=None,
                        help="模型采样温度（越高回答越随机，越低越确定）")
    parser.add_argument("--max-tokens", type=int, default=None,
                        help="模型每次回复的最大 token 数")
    parser.add_argument("--max-history", type=int, default=None,
                        help="保留的最大历史消息条数（超出则裁剪旧消息）")
    return parser.parse_args()


def print_welcome(session_id: str) -> None:
    """打印欢迎信息和可用命令提示。"""
    print(f"\n{'=' * 50}")
    print(f"  Qwen Agent Demo")
    print(f"  当前会话 ID: {session_id}")
    print(f"{'=' * 50}")
    print("  可用命令:")
    print("    /clear    - 清空当前会话历史")
    print("    /save     - 保存当前会话到磁盘")
    print("    /sessions - 列出所有已保存的会话")
    print("    /exit     - 退出并保存会话")
    print(f"{'=' * 50}\n")


def print_error(msg: str) -> None:
    """统一打印错误信息，保持 CLI 输出风格一致。"""
    print(f"[错误] {msg}")


def main() -> int:
    """
    主函数：初始化环境 → 加载/创建会话 → 进入交互循环。

    返回:
        0 表示正常退出。
    """
    # 加载 .env 文件中的环境变量（如果有的话）
    load_dotenv()

    args = parse_args()

    # 若用户未指定 session-id，则自动生成一个 UUID
    session_id = args.session_id or str(uuid.uuid4())

    # 历史消息条数上限：命令行参数 > 环境变量 > 默认值 20
    max_history = args.max_history if args.max_history is not None else int(
        os.getenv("QWEN_MAX_HISTORY_MESSAGES", "20")
    )

    # 初始化记忆管理和对话引擎
    memory = MemoryManager()
    chat_engine = ChatEngine()

    # 尝试加载已有会话
    loaded_messages = memory.load(session_id)
    if loaded_messages:
        chat_engine.messages = loaded_messages
        print(f"已加载历史会话 '{session_id}'，共 {len(loaded_messages)} 条消息。")
    else:
        print(f"新建会话 '{session_id}'。")

    # 初始化模型客户端（参数同样支持命令行覆盖环境变量）
    client = QwenClient(
        temperature=args.temperature,
        max_tokens=args.max_tokens,
    )

    print_welcome(session_id)

    # ============================================================
    # 交互主循环
    # ============================================================
    while True:
        try:
            # 等待用户输入
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            # 用户按 Ctrl+C 或 EOF（Ctrl+D），优雅退出
            print("\n正在退出...")
            memory.save(session_id, chat_engine.messages)
            print(f"会话 '{session_id}' 已保存。")
            break

        if not user_input:
            # 忽略空输入
            continue

        # ------------------- 内置命令处理 -------------------
        if user_input == "/clear":
            chat_engine.clear()
            print("会话历史已清空。")
            continue

        if user_input == "/save":
            memory.save(session_id, chat_engine.messages)
            print(f"会话 '{session_id}' 已保存到磁盘。")
            continue

        if user_input == "/sessions":
            sessions = memory.list_sessions()
            if not sessions:
                print("暂无已保存的会话。")
            else:
                print("已保存的会话:")
                for s in sessions:
                    print(f"  - {s['session_id']} (最后修改: {s['last_modified']})")
            continue

        if user_input in ("/exit", "/quit"):
            memory.save(session_id, chat_engine.messages)
            print(f"会话 '{session_id}' 已保存。再见！")
            break

        # ------------------- 正常对话流程 -------------------
        # 1. 先把用户消息加入历史
        chat_engine.add_user_message(user_input)

        # 2. 对历史进行裁剪，防止超出模型上下文窗口
        messages_for_api = MemoryManager.truncate(
            chat_engine.get_messages_for_api(), max_history
        )

        # 3. 调用模型获取回复
        try:
            reply = client.chat(messages_for_api)
        except QwenClientError as exc:
            # 网络或服务异常：提示用户，并回滚最后一条用户消息，
            # 这样用户可以重新输入而不会产生重复上下文。
            print_error(str(exc))
            chat_engine.messages.pop()
            continue

        # 4. 打印回复并追加到历史
        print(f"Agent: {reply}")
        chat_engine.add_assistant_message(reply)

    return 0


if __name__ == "__main__":
    # sys.exit 确保 Shell 能拿到正确的退出码
    sys.exit(main())
