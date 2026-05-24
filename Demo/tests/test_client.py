"""
Client 层单元测试
"""

import json
import sys
from pathlib import Path
from dataclasses import dataclass

# 确保 demo/src 在 sys.path 中
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from client import (
    QwenClient,
    QwenClientError,
    ChatResponse,
    StreamChunk,
    _process_tool_call_deltas,
)


class TestStreamChunk:
    """测试 StreamChunk dataclass（任务 1.1）"""

    def test_import_streamchunk(self):
        """验证 StreamChunk dataclass 存在于 client 模块中"""
        assert hasattr(StreamChunk, '__dataclass_fields__')

    def test_streamchunk_all_fields_none_by_default(self):
        """StreamChunk 三个字段默认值应为 None"""
        chunk = StreamChunk()
        assert chunk.content is None
        assert chunk.reasoning_content is None
        assert chunk.tool_call is None

    def test_streamchunk_can_set_content(self):
        """可以创建携带 content 的 StreamChunk"""
        chunk = StreamChunk(content="Hello")
        assert chunk.content == "Hello"
        assert chunk.reasoning_content is None
        assert chunk.tool_call is None

    def test_streamchunk_can_set_reasoning_content(self):
        """可以创建携带 reasoning_content 的 StreamChunk"""
        chunk = StreamChunk(reasoning_content="Let me think...")
        assert chunk.reasoning_content == "Let me think..."
        assert chunk.content is None
        assert chunk.tool_call is None

    def test_streamchunk_can_set_tool_call(self):
        """可以创建携带 tool_call（完整 dict）的 StreamChunk"""
        tool_call = {
            "id": "call_abc",
            "function": {"name": "get_current_time", "arguments": "{}"},
        }
        chunk = StreamChunk(tool_call=tool_call)
        assert chunk.tool_call == tool_call
        assert chunk.content is None
        assert chunk.reasoning_content is None


class TestChatResponseWithReasoning:
    """测试 ChatResponse 扩展 reasoning_content 字段（任务 1.7）"""

    def test_chatresponse_has_reasoning_content_field(self):
        """ChatResponse 应包含 reasoning_content 字段，默认 None"""
        resp = ChatResponse(content="hello", tool_calls=None)
        assert resp.reasoning_content is None

    def test_chatresponse_with_reasoning(self):
        """ChatResponse 可携带 reasoning_content"""
        resp = ChatResponse(
            content="answer",
            tool_calls=None,
            reasoning_content="step by step reasoning",
        )
        assert resp.reasoning_content == "step by step reasoning"
        assert resp.content == "answer"
        assert resp.tool_calls is None


class TestToolCallAccumulation:
    """测试 SSE tool_calls 增量累积逻辑（任务 1.4, 1.5, 1.6）"""

    def test_single_chunk_complete_tool_call(self):
        """单 chunk 包含完整 tool_call + stream_ended → 产出"""
        acc = {}
        deltas = [{
            "index": 0,
            "id": "call_abc",
            "type": "function",
            "function": {"name": "get_current_time", "arguments": "{}"},
        }]
        completed = _process_tool_call_deltas(deltas, acc, stream_ended=True)
        assert len(completed) == 1
        chunk = completed[0]
        assert chunk.tool_call is not None
        assert chunk.tool_call["id"] == "call_abc"
        assert chunk.tool_call["type"] == "function"
        assert chunk.tool_call["function"]["name"] == "get_current_time"
        assert chunk.tool_call["function"]["arguments"] == "{}"
        assert chunk.content is None

    def test_multi_chunk_arguments_split(self):
        """arguments 分多个 chunk 到达 → 拼接后由 stream_ended 产出"""
        acc = {}
        # 第一块：id + name + 部分 arguments
        deltas_1 = [{
            "index": 0,
            "id": "call_xyz",
            "function": {"name": "calculator", "arguments": "123 + "},
        }]
        completed_1 = _process_tool_call_deltas(deltas_1, acc)
        assert len(completed_1) == 0  # 同 index 无更高 index，不产出

        # 第二块：剩余的 arguments（仍在同一 index）
        deltas_2 = [{
            "index": 0,
            "function": {"arguments": "456"},
        }]
        completed_2 = _process_tool_call_deltas(deltas_2, acc)
        assert len(completed_2) == 0  # 仍无更高 index

        # 流结束：应产出拼接后的完整 arguments
        completed_3 = _process_tool_call_deltas(None, acc, stream_ended=True)
        assert len(completed_3) == 1
        assert completed_3[0].tool_call["type"] == "function"
        assert completed_3[0].tool_call["function"]["arguments"] == "123 + 456"

    def test_multiple_tool_calls_sequential(self):
        """两个 tool_call（index 0 和 1）→ index 1 出现时产出 index 0"""
        acc = {}
        # index 0 的第一个 chunk
        deltas_0 = [{
            "index": 0,
            "id": "call_0",
            "function": {"name": "get_current_time", "arguments": "{}"},
        }]
        completed_0 = _process_tool_call_deltas(deltas_0, acc)
        assert len(completed_0) == 0  # 唯一 index，无更高 index

        # index 1 出现 → 触发 index 0 产出
        deltas_1 = [{
            "index": 1,
            "id": "call_1",
            "function": {"name": "calculator", "arguments": "{\"expression\": \"1+1\"}"},
        }]
        completed_1 = _process_tool_call_deltas(deltas_1, acc)
        assert len(completed_1) == 1
        assert completed_1[0].tool_call["id"] == "call_0"
        assert completed_1[0].tool_call["type"] == "function"

        # 流结束 → 产出 index 1
        completed_final = _process_tool_call_deltas(None, acc, stream_ended=True)
        assert len(completed_final) == 1
        assert completed_final[0].tool_call["id"] == "call_1"
        assert completed_final[0].tool_call["type"] == "function"

    def test_multiple_tool_calls_interleaved(self):
        """两个 tool_call 分别在不同批次到达 → 按规则产出"""
        acc = {}
        # index 0
        deltas_0 = [{
            "index": 0,
            "id": "call_a",
            "function": {"name": "tool_a", "arguments": "arg_a"},
        }]
        completed_0 = _process_tool_call_deltas(deltas_0, acc)
        assert len(completed_0) == 0

        # index 1 → 触发 index 0 产出
        deltas_1 = [{
            "index": 1,
            "id": "call_b",
            "function": {"name": "tool_b", "arguments": "arg_b"},
        }]
        completed_1 = _process_tool_call_deltas(deltas_1, acc)
        assert len(completed_1) == 1
        assert completed_1[0].tool_call["id"] == "call_a"
        assert completed_1[0].tool_call["type"] == "function"

        # 流结束 → 产出 index 1
        completed_final = _process_tool_call_deltas(None, acc, stream_ended=True)
        assert len(completed_final) == 1
        assert completed_final[0].tool_call["id"] == "call_b"
        assert completed_final[0].tool_call["type"] == "function"

    def test_completion_by_new_index(self):
        """新 index 出现时触发旧 index 产出"""
        acc = {}
        # index 0 完整数据
        deltas_0 = [{
            "index": 0,
            "id": "call_old",
            "function": {"name": "old_tool", "arguments": "data"},
        }]
        completed_0 = _process_tool_call_deltas(deltas_0, acc)
        assert len(completed_0) == 0

        # index 1 到达 → 触发 index 0 产出
        deltas_1 = [{
            "index": 1,
            "id": "call_new",
            "function": {"name": "new_tool", "arguments": "{}"},
        }]
        completed_1 = _process_tool_call_deltas(deltas_1, acc)
        assert len(completed_1) == 1
        assert completed_1[0].tool_call["id"] == "call_old"
        assert completed_1[0].tool_call["type"] == "function"

        # 流结束 → 产出 index 1
        completed_final = _process_tool_call_deltas(None, acc, stream_ended=True)
        assert len(completed_final) == 1
        assert completed_final[0].tool_call["id"] == "call_new"
        assert completed_final[0].tool_call["type"] == "function"

    def test_stream_ended_finalizes_pending(self):
        """流结束时产出所有累积完成的 tool_call（允许空 arguments）"""
        acc = {}
        deltas = [{
            "index": 0,
            "id": "call_pending",
            "function": {"name": "pending_tool"},
        }]
        completed = _process_tool_call_deltas(deltas, acc)
        assert len(completed) == 0
        assert 0 in acc

        final = _process_tool_call_deltas(None, acc, stream_ended=True)
        assert len(final) == 1
        assert final[0].tool_call["id"] == "call_pending"
        assert final[0].tool_call["type"] == "function"
        assert final[0].tool_call["function"]["arguments"] == ""

    def test_incomplete_tool_call_skipped_on_finalize(self):
        """累积到不完整的 tool_call（缺 id），流结束时跳过并警告"""
        acc = {}
        deltas = [{
            "index": 0,
            "function": {"name": "no_id_tool", "arguments": "{}"},
        }]
        completed = _process_tool_call_deltas(deltas, acc)
        assert len(completed) == 0

        final = _process_tool_call_deltas(None, acc, stream_ended=True)
        assert len(final) == 0

    def test_delta_no_tool_calls(self):
        """delta 中无 tool_calls 字段 → 返回空"""
        acc = {}
        completed = _process_tool_call_deltas(None, acc)
        assert len(completed) == 0
        completed2 = _process_tool_call_deltas([], acc)
        assert len(completed2) == 0

    def test_delta_tool_calls_partial_fields(self):
        """单个 chunk 只有 index + name，缺 id/arguments → 累积但不产出"""
        acc = {}
        deltas = [{
            "index": 0,
            "function": {"name": "partial_tool"},
        }]
        completed = _process_tool_call_deltas(deltas, acc)
        assert len(completed) == 0
        assert 0 in acc
        assert acc[0]["function_name"] == "partial_tool"
        assert acc[0]["id"] is None


class TestChatWithThinking:
    """测试 chat() 支持 enable_thinking + 返回 ChatResponse（任务 1.3, 1.8）"""

    def test_chat_returns_chatresponse(self, monkeypatch):
        """chat() 应返回 ChatResponse 而非 str"""
        import requests as req
        from unittest.mock import MagicMock, Mock

        mock_response = Mock()
        mock_response.ok = True
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "Hello", "reasoning_content": None}}]
        }
        mock_post = Mock(return_value=mock_response)
        monkeypatch.setattr(QwenClient, "_post", mock_post)

        client = QwenClient()
        result = client.chat([{"role": "user", "content": "hi"}])
        assert isinstance(result, ChatResponse)
        assert result.content == "Hello"
        assert result.tool_calls is None
        assert result.reasoning_content is None

    def test_chat_payload_thinking_enabled(self, monkeypatch):
        """enable_thinking=True → 请求体包含 thinking: {type: enabled}"""
        from unittest.mock import Mock

        mock_response = Mock()
        mock_response.ok = True
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "ok", "reasoning_content": "I think..."}}]
        }
        mock_post = Mock(return_value=mock_response)
        monkeypatch.setattr(QwenClient, "_post", mock_post)

        client = QwenClient()
        result = client.chat([{"role": "user", "content": "why?"}], enable_thinking=True)

        call_args = mock_post.call_args[0][0]  # payload
        assert call_args["thinking"] == {"type": "enabled"}
        assert result.content == "ok"
        assert result.reasoning_content == "I think..."

    def test_chat_payload_thinking_disabled(self, monkeypatch):
        """enable_thinking=False → 请求体包含 thinking: {type: disabled}"""
        from unittest.mock import Mock

        mock_response = Mock()
        mock_response.ok = True
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "ok", "reasoning_content": None}}]
        }
        mock_post = Mock(return_value=mock_response)
        monkeypatch.setattr(QwenClient, "_post", mock_post)

        client = QwenClient()
        client.chat([{"role": "user", "content": "hi"}], enable_thinking=False)

        call_args = mock_post.call_args[0][0]
        assert call_args["thinking"] == {"type": "disabled"}

    def test_chat_default_thinking_disabled(self, monkeypatch):
        """enable_thinking 默认 False → thinking: disabled"""
        from unittest.mock import Mock

        mock_response = Mock()
        mock_response.ok = True
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "ok"}}]
        }
        mock_post = Mock(return_value=mock_response)
        monkeypatch.setattr(QwenClient, "_post", mock_post)

        client = QwenClient()
        client.chat([{"role": "user", "content": "hi"}])

        call_args = mock_post.call_args[0][0]
        assert call_args["thinking"] == {"type": "disabled"}

    def test_chat_extracts_reasoning_content(self, monkeypatch):
        """当 enable_thinking=True 且响应含 reasoning_content → 提取到 ChatResponse"""
        from unittest.mock import Mock

        mock_response = Mock()
        mock_response.ok = True
        mock_response.json.return_value = {
            "choices": [{
                "message": {
                    "content": "The answer is 42",
                    "reasoning_content": "Step 1: Understand. Step 2: Calculate.",
                }
            }]
        }
        mock_post = Mock(return_value=mock_response)
        monkeypatch.setattr(QwenClient, "_post", mock_post)

        client = QwenClient()
        result = client.chat([{"role": "user", "content": "What is 6*7?"}], enable_thinking=True)
        assert result.reasoning_content == "Step 1: Understand. Step 2: Calculate."
        assert result.content == "The answer is 42"


class TestChatStreamWithTools:
    """测试 chat_stream_with_tools() 方法（任务 1.2）"""

    def _make_sse_lines(self, chunks: list[dict]) -> list[str]:
        """将 dict 列表转为 SSE 格式行，末尾自动加 [DONE]"""
        lines = []
        for chunk in chunks:
            lines.append(f"data: {json.dumps(chunk)}")
        lines.append("data: [DONE]")
        return lines

    def test_payload_includes_tools_and_stream(self, monkeypatch):
        """请求体应包含 tools, stream=true, tool_choice=auto"""
        from unittest.mock import Mock

        mock_response = Mock()
        mock_response.ok = True
        mock_response.encoding = "utf-8"
        mock_response.iter_lines.return_value = self._make_sse_lines([
            {"choices": [{"delta": {"content": "Hello"}}]}
        ])
        mock_post = Mock(return_value=mock_response)
        monkeypatch.setattr(QwenClient, "_post", mock_post)

        client = QwenClient()
        tools = [{"type": "function", "function": {"name": "test"}}]
        list(client.chat_stream_with_tools([{"role": "user", "content": "hi"}], tools))

        call_payload = mock_post.call_args[0][0]
        assert call_payload["stream"] is True
        assert call_payload["tools"] == tools
        assert call_payload["tool_choice"] == "auto"

    def test_text_only_streaming(self, monkeypatch):
        """无工具调用时，应 yield 含 content 的 StreamChunk"""
        from unittest.mock import Mock

        mock_response = Mock()
        mock_response.ok = True
        mock_response.encoding = "utf-8"
        mock_response.iter_lines.return_value = self._make_sse_lines([
            {"choices": [{"delta": {"content": "Hello"}}]},
            {"choices": [{"delta": {"content": " world"}}]},
        ])
        mock_post = Mock(return_value=mock_response)
        monkeypatch.setattr(QwenClient, "_post", mock_post)

        client = QwenClient()
        tools = [{"type": "function", "function": {"name": "test"}}]
        chunks = list(client.chat_stream_with_tools(
            [{"role": "user", "content": "hi"}], tools
        ))

        assert len(chunks) == 2
        assert chunks[0].content == "Hello"
        assert chunks[0].tool_call is None
        assert chunks[1].content == " world"
        assert chunks[1].tool_call is None

    def test_with_tool_call_single_chunk(self, monkeypatch):
        """单 chunk 含完整 tool_call + stream_ended → yield StreamChunk(tool_call=...)"""
        from unittest.mock import Mock

        mock_response = Mock()
        mock_response.ok = True
        mock_response.encoding = "utf-8"
        mock_response.iter_lines.return_value = self._make_sse_lines([
            {"choices": [{"delta": {
                "tool_calls": [{
                    "index": 0,
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": "get_time", "arguments": "{}"},
                }]
            }}]},
        ])
        mock_post = Mock(return_value=mock_response)
        monkeypatch.setattr(QwenClient, "_post", mock_post)

        client = QwenClient()
        tools = [{"type": "function", "function": {"name": "get_time"}}]
        chunks = list(client.chat_stream_with_tools(
            [{"role": "user", "content": "what time?"}], tools
        ))

        assert len(chunks) == 1
        assert chunks[0].tool_call is not None
        assert chunks[0].tool_call["id"] == "call_1"
        assert chunks[0].tool_call["type"] == "function"
        assert chunks[0].tool_call["function"]["name"] == "get_time"
        assert chunks[0].tool_call["function"]["arguments"] == "{}"

    def test_with_reasoning_content(self, monkeypatch):
        """enable_thinking=True → yield StreamChunk 含 reasoning_content"""
        from unittest.mock import Mock

        mock_response = Mock()
        mock_response.ok = True
        mock_response.encoding = "utf-8"
        mock_response.iter_lines.return_value = self._make_sse_lines([
            {"choices": [{"delta": {"reasoning_content": "I think...", "content": ""}}]},
            {"choices": [{"delta": {"content": "Answer"}}]},
        ])
        mock_post = Mock(return_value=mock_response)
        monkeypatch.setattr(QwenClient, "_post", mock_post)

        client = QwenClient()
        tools = [{"type": "function", "function": {"name": "test"}}]
        chunks = list(client.chat_stream_with_tools(
            [{"role": "user", "content": "q"}], tools, enable_thinking=True
        ))

        assert len(chunks) == 2
        assert chunks[0].reasoning_content == "I think..."
        assert chunks[1].content == "Answer"

    def test_text_and_tool_call_mixed(self, monkeypatch):
        """先来文本再来 tool_call → 文本正常 yield，tool_call 在流结束时 yield"""
        from unittest.mock import Mock

        mock_response = Mock()
        mock_response.ok = True
        mock_response.encoding = "utf-8"
        mock_response.iter_lines.return_value = self._make_sse_lines([
            {"choices": [{"delta": {"content": "Let me check..."}}]},
            {"choices": [{"delta": {
                "tool_calls": [{
                    "index": 0,
                    "id": "call_2",
                    "function": {"name": "search", "arguments": '{"q":"test"}'},
                }]
            }}]},
        ])
        mock_post = Mock(return_value=mock_response)
        monkeypatch.setattr(QwenClient, "_post", mock_post)

        client = QwenClient()
        tools = [{"type": "function", "function": {"name": "search"}}]
        chunks = list(client.chat_stream_with_tools(
            [{"role": "user", "content": "find me"}], tools
        ))

        # 文本 chunk 先产出，tool_call 最后
        assert any(c.content == "Let me check..." for c in chunks)
        tool_chunks = [c for c in chunks if c.tool_call is not None]
        assert len(tool_chunks) == 1
        assert tool_chunks[0].tool_call["id"] == "call_2"
        assert tool_chunks[0].tool_call["type"] == "function"

    def test_thinking_disabled_by_default(self, monkeypatch):
        """默认 enable_thinking=False → payload 含 thinking: disabled"""
        from unittest.mock import Mock

        mock_response = Mock()
        mock_response.ok = True
        mock_response.encoding = "utf-8"
        mock_response.iter_lines.return_value = self._make_sse_lines([
            {"choices": [{"delta": {"content": "ok"}}]}
        ])
        mock_post = Mock(return_value=mock_response)
        monkeypatch.setattr(QwenClient, "_post", mock_post)

        client = QwenClient()
        list(client.chat_stream_with_tools(
            [{"role": "user", "content": "hi"}],
            [{"type": "function", "function": {"name": "test"}}],
        ))

        call_payload = mock_post.call_args[0][0]
        assert call_payload["thinking"] == {"type": "disabled"}