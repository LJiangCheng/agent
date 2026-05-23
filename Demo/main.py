#!/usr/bin/env python3
"""
DeepSeek Agent Demo —— 入口脚本
================================
本脚本负责把各个模块串联起来，提供一个可交互的命令行界面。

运行方式:
    python main.py                    # 启动新会话（自动生成 UUID）
    python main.py --session-id demo  # 指定会话 ID，可续聊
    python main.py --temperature 0.5  # 调整模型参数

交互命令（在聊天过程中输入）:
    /model    — 查看或切换模型（/model flash | /model pro）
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
from src.client import QwenClient, QwenClientError, ChatResponse
from src.memory import MemoryManager
from src.tools import BUILTIN_TOOLS, execute_tool

# 工具调用深度上限，防止模型无限循环调用工具
MAX_TOOL_ROUNDS = 5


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


def print_welcome(session_id: str, enable_streaming: bool, enable_tools: bool, model: str) -> None:
    """打印欢迎信息和可用命令提示。"""
    print(f"\n{'=' * 50}")
    print(f"  DeepSeek Agent Demo")
    print(f"  当前会话 ID: {session_id}")
    print(f"  当前模型: {model}")
    print(f"  流式输出: {'开启' if enable_streaming else '关闭'}")
    print(f"  工具调用: {'开启' if enable_tools else '关闭'}")
    print(f"{'=' * 50}")
    print("  可用命令:")
    print("    /model    - 查看或切换模型（/model flash | /model pro）")
    print("    /clear    - 清空当前会话历史")
    print("    /save     - 保存当前会话到磁盘")
    print("    /sessions - 列出所有已保存的会话")
    print("    /exit     - 退出并保存会话")
    print(f"{'=' * 50}\n")


def print_error(msg: str) -> None:
    """统一打印错误信息，保持 CLI 输出风格一致。"""
    print(f"[错误] {msg}")


def handle_turn(
    client: QwenClient,
    chat_engine: ChatEngine,
    user_input: str,
    max_history: int,
    enable_streaming: bool,
    enable_tools: bool,
) -> None:
    """
    处理用户的一轮输入，封装完整的单轮对话逻辑。

    根据配置，可能走以下三条路径之一：
      1. 流式模式（enable_streaming=True）：调用 chat_stream()，逐字打印
      2. 工具调用模式（enable_tools=True）：调用 chat_with_tools()，处理 tool_calls 闭环
      3. 普通模式：调用 chat()，一次性返回文本

    异常处理：
      - 网络或服务异常：回滚最后一条用户消息，让用户可重新输入
      - 流式过程中用户按 Ctrl+C：中断生成，不将未完成内容写入历史
      - 工具调用超限：提示用户并回滚
    """
    # 1. 先把用户消息加入历史
    chat_engine.add_user_message(user_input)

    # 2. 对历史进行裁剪，防止超出模型上下文窗口
    messages_for_api = MemoryManager.truncate(
        chat_engine.get_messages_for_api(), max_history
    )

    # -----------------------------------------------------------
    # 路径 A：流式输出
    # -----------------------------------------------------------
    if enable_streaming:
        full_reply = ""
        full_reasoning = ""
        try:
            print("Agent: ", end="", flush=True)
            for content_chunk, reasoning_chunk in client.chat_stream(messages_for_api):
                if content_chunk:
                    print(content_chunk, end="", flush=True)
                    full_reply += content_chunk
                if reasoning_chunk:
                    full_reasoning += reasoning_chunk
            print()  # 流结束后换行
        except KeyboardInterrupt:
            # 用户按 Ctrl+C 中断流式生成
            print("\n[已中断]")
            # 移除已加入的用户消息，保持历史干净（未完成的不写入）
            chat_engine.messages.pop()
            return
        except QwenClientError as exc:
            print()
            print_error(str(exc))
            chat_engine.messages.pop()
            return

        # 流式成功结束，将完整回复追加到历史（含 reasoning_content）
        chat_engine.add_assistant_message(full_reply, reasoning_content=full_reasoning or None)
        return

    # -----------------------------------------------------------
    # 路径 B：工具调用（非流式）
    # -----------------------------------------------------------
    if enable_tools:
        try:
            # 工具调用可能涉及多轮 back-and-forth（模型请求工具 → 执行 → 回传 → 模型继续）
            for round_idx in range(MAX_TOOL_ROUNDS):
                response: ChatResponse = client.chat_with_tools(
                    messages_for_api, tools=BUILTIN_TOOLS
                )

                # 情况 B1：模型返回了 tool_calls，需要执行工具并将结果回传
                if response.tool_calls:
                    # 第一步：把 assistant 的 tool_calls 声明存入历史
                    # OpenAI 格式要求：assistant 消息必须包含 tool_calls，后续 tool 消息才能与之关联
                    chat_engine.add_assistant_message_with_tool_calls(
                        tool_calls=response.tool_calls,
                        content=response.content,
                    )

                    # 第二步：逐个执行工具，并将结果以 tool 角色追加到历史
                    for call in response.tool_calls:
                        # 提取工具名和参数
                        func_name = call["function"]["name"]
                        # arguments 是 JSON 字符串，需解析为 dict
                        import json
                        try:
                            args = json.loads(call["function"]["arguments"])
                        except json.JSONDecodeError:
                            args = {}

                        # 执行工具并获取结果
                        tool_result = execute_tool(func_name, args)

                        # 将结果回传到对话历史，必须携带 tool_call_id
                        chat_engine.add_tool_message(
                            tool_call_id=call["id"],
                            content=tool_result,
                        )

                    # 第三步：更新 messages_for_api，进入下一轮请求
                    messages_for_api = MemoryManager.truncate(
                        chat_engine.get_messages_for_api(), max_history
                    )
                    # 继续循环，让模型基于工具结果生成最终回复
                    continue

                # 情况 B2：模型返回纯文本，没有 tool_calls，对话结束
                reply_text = response.content or ""
                print(f"Agent: {reply_text}")
                chat_engine.add_assistant_message(reply_text)
                return

            # 如果循环走完 MAX_TOOL_ROUNDS 仍未得到纯文本回复，说明工具调用深度超限
            print_error("工具调用轮次过多，已强制终止。请尝试简化问题。")
            # 回滚本次用户输入，避免脏历史
            chat_engine.messages.pop()
            return

        except QwenClientError as exc:
            print_error(str(exc))
            chat_engine.messages.pop()
            return

    # -----------------------------------------------------------
    # 路径 C：普通非流式对话（原始行为，向后兼容）
    # -----------------------------------------------------------
    try:
        reply = client.chat(messages_for_api)
    except QwenClientError as exc:
        # 网络或服务异常：提示用户，并回滚最后一条用户消息，
        # 这样用户可以重新输入而不会产生重复上下文。
        print_error(str(exc))
        chat_engine.messages.pop()
        return

    # 打印回复并追加到历史
    print(f"Agent: {reply}")
    chat_engine.add_assistant_message(reply)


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

    # 功能开关：环境变量控制是否启用流式输出和工具调用
    enable_streaming = os.getenv("QWEN_ENABLE_STREAMING", "").lower() in ("true", "1", "yes")
    enable_tools = os.getenv("QWEN_ENABLE_TOOLS", "").lower() in ("true", "1", "yes")

    # 流式输出和工具调用互斥：当前实现不支持同时开启
    if enable_streaming and enable_tools:
        print("[错误] QWEN_ENABLE_STREAMING 和 QWEN_ENABLE_TOOLS 不能同时为 true。\n"
              "  工具调用模式：关闭流式  QWEN_ENABLE_STREAMING=false\n"
              "  流式对话模式：关闭工具  QWEN_ENABLE_TOOLS=false")
        return 1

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

    print_welcome(session_id, enable_streaming, enable_tools, client.model)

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

        if user_input.startswith("/model"):
            # 提取参数：去掉 "/model" 后 trim 空白
            arg = user_input[len("/model"):].strip()
            if not arg:
                # 无参数：显示当前模型
                print(f"当前模型: {client.model}")
            else:
                # 支持简写：flash ↔ deepseek-v4-flash, pro ↔ deepseek-v4-pro
                normalized = arg.lower()
                target_model = None
                for m in QwenClient.SUPPORTED_MODELS:
                    if normalized == m.lower() or normalized == m.split("-", 2)[-1]:
                        target_model = m
                        break
                if target_model:
                    old_model = client.model
                    client.model = target_model
                    print(f"模型已切换: {old_model} → {client.model}")
                else:
                    print(f"无效模型名: '{arg}'，可用模型: {', '.join(QwenClient.SUPPORTED_MODELS)}")
            continue

        if user_input in ("/exit", "/quit"):
            memory.save(session_id, chat_engine.messages)
            print(f"会话 '{session_id}' 已保存。再见！")
            break

        # ------------------- 正常对话流程 -------------------
        # 将单轮对话逻辑封装到 handle_turn()，保持主循环简洁
        handle_turn(
            client=client,
            chat_engine=chat_engine,
            user_input=user_input,
            max_history=max_history,
            enable_streaming=enable_streaming,
            enable_tools=enable_tools,
        )

    return 0


if __name__ == "__main__":
    # sys.exit 确保 Shell 能拿到正确的退出码
    sys.exit(main())
