"""
CLI 层单元测试
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from main import parse_think_command, parse_agent_mode


class TestParseAgentMode:
    """测试 QWEN_AGENT_MODE 环境变量解析（任务 2.1）"""

    def test_normal_mode(self, monkeypatch):
        """QWEN_AGENT_MODE=normal → 返回 'normal'"""
        monkeypatch.setenv("QWEN_AGENT_MODE", "normal")
        assert parse_agent_mode() == "normal"

    def test_agent_mode(self, monkeypatch):
        """QWEN_AGENT_MODE=agent → 返回 'agent'"""
        monkeypatch.setenv("QWEN_AGENT_MODE", "agent")
        assert parse_agent_mode() == "agent"

    def test_unset_defaults_to_normal(self, monkeypatch):
        """未设置 → 默认 'normal'"""
        monkeypatch.delenv("QWEN_AGENT_MODE", raising=False)
        assert parse_agent_mode() == "normal"

    def test_invalid_value_defaults_to_normal(self, monkeypatch):
        """非法值 → 按 'normal' 处理"""
        monkeypatch.setenv("QWEN_AGENT_MODE", "invalid_mode")
        assert parse_agent_mode() == "normal"

    def test_whitespace_trimmed(self, monkeypatch):
        """带空格的合法值 → 正常解析"""
        monkeypatch.setenv("QWEN_AGENT_MODE", "  agent  ")
        assert parse_agent_mode() == "agent"


class TestParseThinkCommand:
    """测试 /think 命令解析（任务 2.2）"""

    def test_no_args_shows_status(self):
        """/think 无参数 → 返回 action='status'"""
        result = parse_think_command("/think")
        assert result["action"] == "status"

    def test_on_enables(self):
        """/think on → 返回 action='on'"""
        result = parse_think_command("/think on")
        assert result["action"] == "on"

    def test_off_disables(self):
        """/think off → 返回 action='off'"""
        result = parse_think_command("/think off")
        assert result["action"] == "off"

    def test_invalid_arg(self):
        """/think invalid → 返回 action='invalid', 提示用法"""
        result = parse_think_command("/think abc")
        assert result["action"] == "invalid"
        assert "用法" in result["hint"]

    def test_case_insensitive_on(self):
        """/think ON → 返回 action='on'（大小写不敏感）"""
        result = parse_think_command("/think ON")
        assert result["action"] == "on"

    def test_not_think_command(self):
        """非 /think 命令 → 返回 action='not_command'"""
        result = parse_think_command("hello")
        assert result["action"] == "not_command"

    def test_prefix_only_not_match(self):
        """/thinking 不是 /think 命令 → action='not_command'"""
        result = parse_think_command("/thinking")
        assert result["action"] == "not_command"
