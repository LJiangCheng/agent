#!/usr/bin/env python3
"""
DeepSeek Agent Demo —— 入口脚本
================================
本脚本负责把各个模块串联起来，提供一个可交互的命令行界面。

运行方式:
    python main.py                    # 启动新会话（自动生成 UUID）
    python main.py --session-id demo  # 指定会话 ID，可续聊
    python main.py --temperature 0.5  # 调整模型参数

环境变量:
    QWEN_AGENT_MODE=normal|agent  — 控制对话模式（normal=纯文本，agent=流式+工具调用）

交互命令（在聊天过程中输入）:
    /model    — 查看或切换模型（/model flash | /model pro）
    /think    — 查看或切换思考模式（/think on | /think off）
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
from src.client import QwenClient, QwenClientError, ChatResponse, StreamChunk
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


def parse_agent_mode() -> str:
    """
    解析 QWEN_AGENT_MODE 环境变量，合法值为 'normal' / 'agent'。
    非法值或不设置时默认返回 'normal'。
    """
    mode = os.getenv("QWEN_AGENT_MODE", "normal").strip().lower()
    if mode in ("normal", "agent"):
        return mode
    return "normal"


def parse_think_command(user_input: str) -> dict:
    """
    解析 /think 命令，返回包含 action 的字典。
    可能的 action: 'status' / 'on' / 'off' / 'invalid' / 'not_command'
    """
    # 精确匹配：必须是 "/think" 或 "/think <arg>"
    if user_input != "/think" and not user_input.startswith("/think "):
        return {"action": "not_command"}

    parts = user_input[len("/think"):].strip().split()
    if not parts:
        return {"action": "status"}

    arg = parts[0].lower()
    if arg == "on":
        return {"action": "on"}
    elif arg == "off":
        return {"action": "off"}
    else:
        return {"action": "invalid", "hint": "用法: /think [on|off]"}


def print_welcome(session_id: str, mode: str, enable_thinking: bool, model: str) -> None:
    """打印欢迎信息和可用命令提示。"""
    mode_text = "Agent (流式 + 工具)" if mode == "agent" else "普通对话"
    thinking_text = "开启" if enable_thinking else "关闭"
    print(f"\n{'=' * 50}")
    print(f"  DeepSeek Agent Demo")
    print(f"  当前会话 ID: {session_id}")
    print(f"  当前模型: {model}")
    print(f"  对话模式: {mode_text}")
    print(f"  思考模式: {thinking_text}")
    print(f"{'=' * 50}")
    print("  可用命令:")
    print("    /model    - 查看或切换模型（/model flash | /model pro）")
    print("    /think    - 查看或切换思考模式（/think on | /think off）")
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
    mode: str,
    enable_thinking: bool,
) -> None:
    """
    处理用户的一轮输入，封装完整的单轮对话逻辑。

    根据 QWEN_AGENT_MODE 走两条路径之一：
      1. normal 模式：调用 chat()，一次性返回文本
      2. agent 模式：调用 chat_stream_with_tools()，流式渲染 + 工具调用闭环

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
    # 路径 A：agent 模式 —— 流式 + 工具调用协同
    # -----------------------------------------------------------
    if mode == "agent":
        try:
            for round_idx in range(MAX_TOOL_ROUNDS):
                is_first_round = (round_idx == 0)
                full_reply = ""
                full_reasoning = ""
                pending_content = ""
                tool_calls_seen: list[dict] = []
                reasoning_printed = False  # 标记 [思考] 前缀是否已打印

                try:
                    print("Agent: ", end="", flush=True)
                    for chunk in client.chat_stream_with_tools(
                        messages_for_api, BUILTIN_TOOLS, enable_thinking=enable_thinking
                    ):
                        # 处理 tool_call
                        if chunk.tool_call is not None:
                            tool_calls_seen.append(chunk.tool_call)
                            continue

                        # 处理 reasoning_content（思考链）
                        if chunk.reasoning_content:
                            full_reasoning += chunk.reasoning_content
                            if enable_thinking:
                                if not reasoning_printed:
                                    print(f"[思考] {chunk.reasoning_content}", end="", flush=True)
                                    reasoning_printed = True
                                else:
                                    print(chunk.reasoning_content, end="", flush=True)

                        # 处理 content（文本）
                        if chunk.content:
                            pending_content += chunk.content
                            # 延迟渲染：先累积不打印

                    # 流结束后的处理
                    if tool_calls_seen:
                        # 有工具调用 → 丢弃 pending_content，执行工具
                        # 先存储 assistant tool_calls 消息
                        chat_engine.add_assistant_message_with_tool_calls(
                            tool_calls=tool_calls_seen,
                            content=pending_content or None,
                            reasoning_content=full_reasoning or None,
                        )

                        # 打印工具调用状态
                        for tc in tool_calls_seen:
                            func_name = tc["function"]["name"]
                            args = tc["function"].get("arguments", "{}")
                            try:
                                import json as _json
                                args_display = _json.dumps(
                                    _json.loads(args), ensure_ascii=False
                                ) if args else "{}"
                            except Exception:
                                args_display = args
                            print(f"\n[调用工具: {func_name} ({args_display})]")

                        # 执行工具并回传结果
                        for tc in tool_calls_seen:
                            func_name = tc["function"]["name"]
                            try:
                                import json as _json
                                args_parsed = _json.loads(tc["function"].get("arguments", "{}"))
                            except Exception:
                                args_parsed = {}
                            tool_result = execute_tool(func_name, args_parsed)
                            chat_engine.add_tool_message(
                                tool_call_id=tc["id"],
                                content=tool_result,
                            )

                        # 更新消息列表，继续下一轮
                        messages_for_api = MemoryManager.truncate(
                            chat_engine.get_messages_for_api(), max_history
                        )
                        continue
                    else:
                        # 无工具调用 → 打印累积的文本
                        if pending_content or not is_first_round:
                            if pending_content:
                                if reasoning_printed:
                                    print()  # 思考内容结束后另起一行
                                print(f"【回答】{pending_content}", end="")
                            print()  # 换行
                        full_reply = pending_content
                        # 写入历史
                        chat_engine.add_assistant_message(
                            full_reply, reasoning_content=full_reasoning or None
                        )
                        return

                except KeyboardInterrupt:
                    print("\n[已中断]")
                    chat_engine.messages.pop()
                    return

            # MAX_TOOL_ROUNDS 超限
            print_error("工具调用轮次过多，已强制终止。请尝试简化问题。")
            chat_engine.messages.pop()
            return

        except QwenClientError as exc:
            print()
            print_error(str(exc))
            chat_engine.messages.pop()
            return

    # -----------------------------------------------------------
    # 路径 B：normal 模式 —— 纯文本对话
    # -----------------------------------------------------------
    try:
        response: ChatResponse = client.chat(messages_for_api, enable_thinking=enable_thinking)
    except QwenClientError as exc:
        print_error(str(exc))
        chat_engine.messages.pop()
        return

    reply_text = response.content or ""
    print(f"Agent: {reply_text}")

    # 如果有推理内容，显示思考链
    if enable_thinking and response.reasoning_content:
        print(f"[思考] {response.reasoning_content}")

    # 写入历史（含 reasoning_content）
    chat_engine.add_assistant_message(reply_text, reasoning_content=response.reasoning_content)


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

    # 对话模式：QWEN_AGENT_MODE 统一控制（normal / agent）
    mode = parse_agent_mode()

    # 思考模式：默认开启，由 /think 命令动态切换
    enable_thinking = True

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

    print_welcome(session_id, mode, enable_thinking, client.model)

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

        # ------------------- /think 命令处理 -------------------
        think_result = parse_think_command(user_input)
        if think_result["action"] == "status":
            status_text = "开启" if enable_thinking else "关闭"
            print(f"思考模式: {status_text}")
            continue
        elif think_result["action"] == "on":
            enable_thinking = True
            print("思考模式已开启")
            continue
        elif think_result["action"] == "off":
            enable_thinking = False
            print("思考模式已关闭")
            continue
        elif think_result["action"] == "invalid":
            print(think_result["hint"])
            continue

        # ------------------- 其他内置命令处理 -------------------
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
            arg = user_input[len("/model"):].strip()
            if not arg:
                print(f"当前模型: {client.model}")
            else:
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
        handle_turn(
            client=client,
            chat_engine=chat_engine,
            user_input=user_input,
            max_history=max_history,
            mode=mode,
            enable_thinking=enable_thinking,
        )

    return 0


if __name__ == "__main__":
    # sys.exit 确保 Shell 能拿到正确的退出码
    sys.exit(main())
