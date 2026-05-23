"""
内置工具模块 (Tools)
====================
本模块定义了 Agent 可用的内置工具集合，以及工具执行的分发逻辑。

设计原则：
  - 工具以 OpenAI function schema 格式声明，供模型理解调用方式
  - 工具实现保持纯函数风格，无副作用（除获取当前时间外）
  - calculator 使用 AST 白名单机制，严格禁止 eval()，防止任意代码执行
"""

import ast
import operator
from datetime import datetime


# ============================================================
# 工具声明（OpenAI Function Schema）
# ============================================================
# 模型通过阅读这些 schema 来决定何时调用哪个工具、传入什么参数。
# 每个工具声明包含：name、description、parameters（JSON Schema 格式）。
# ============================================================

BUILTIN_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_current_time",
            "description": "获取当前的本地日期和时间。当用户询问时间、日期或当前时刻时使用。",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculator",
            "description": "执行简单的算术运算。支持加、减、乘、除和幂运算。当用户需要进行数学计算时使用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "算术表达式，例如 '1 + 2 * 3' 或 '(10 - 3) / 2'",
                    },
                },
                "required": ["expression"],
            },
        },
    },
]


# ============================================================
# 工具实现
# ============================================================

def get_current_time() -> str:
    """返回当前本地时间的 ISO-8601 格式字符串。"""
    return datetime.now().isoformat()


def calculator(expression: str) -> str:
    """
    使用 AST（抽象语法树）白名单机制安全地求值算术表达式。

    安全策略：
      1. 将表达式解析为 AST，而非直接执行字符串
      2. 只允许纯算术运算相关的 AST 节点类型通过
      3. 拒绝任何涉及名称引用（Name）、函数调用（Call）、属性访问（Attribute）的节点
      4. 绝不使用 eval() 或 exec()

    支持的运算：+、-、*、/、**、括号、一元正负号。
    """
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        return f"表达式语法错误: {exc}"

    # 允许通过的 AST 节点类型白名单
    # 仅包含纯算术运算所需节点，拒绝一切可能执行代码的节点
    allowed_nodes = (
        ast.Expression,
        ast.BinOp,
        ast.UnaryOp,
        ast.Constant,
        ast.Num,          # Python < 3.8 中数字字面量的节点类型
        ast.Add,
        ast.Sub,
        ast.Mult,
        ast.Div,
        ast.Pow,
        ast.USub,         # 一元负号（如 -5）
        ast.UAdd,         # 一元正号（如 +5）
        ast.Load,         # 读取上下文标记
        ast.Paren,        # 括号（部分 Python 版本 AST 中可能出现）
    )

    for node in ast.walk(tree):
        if not isinstance(node, allowed_nodes):
            return f"不支持的表达式元素: {type(node).__name__}"

    # 将 AST 节点求值为数值
    def _eval(node: ast.AST):
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float)):
                return node.value
            raise ValueError(f"不支持的常量类型: {type(node.value)}")
        if isinstance(node, ast.Num):  # 兼容旧版本 Python
            return node.n
        if isinstance(node, ast.BinOp):
            left = _eval(node.left)
            right = _eval(node.right)
            op_map = {
                ast.Add: operator.add,
                ast.Sub: operator.sub,
                ast.Mult: operator.mul,
                ast.Div: operator.truediv,
                ast.Pow: operator.pow,
            }
            op_func = op_map.get(type(node.op))
            if op_func is None:
                raise ValueError(f"不支持的二元运算符: {type(node.op)}")
            return op_func(left, right)
        if isinstance(node, ast.UnaryOp):
            operand = _eval(node.operand)
            if isinstance(node.op, ast.UAdd):
                return +operand
            if isinstance(node.op, ast.USub):
                return -operand
            raise ValueError(f"不支持的一元运算符: {type(node.op)}")
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        raise ValueError(f"未处理的节点类型: {type(node)}")

    try:
        result = _eval(tree)
        return str(result)
    except ZeroDivisionError:
        return "错误：除数不能为零"
    except Exception as exc:
        return f"计算错误: {exc}"


# 工具名称到实现函数的映射表
_TOOL_REGISTRY = {
    "get_current_time": get_current_time,
    "calculator": calculator,
}


def execute_tool(name: str, arguments: dict) -> str:
    """
    根据工具名称分发并执行对应的工具函数。

    参数:
        name:      工具名称（必须与 BUILTIN_TOOLS 中声明的 function.name 一致）。
        arguments: 模型传入的参数字典（JSON 对象解析后的 dict）。

    返回:
        工具执行结果的字符串表示。

    异常处理：
        若工具不存在或执行时抛出异常，返回错误描述字符串（而非抛出异常），
        这样可以将错误信息作为 tool 消息回传给模型，让模型有机会向用户解释。
    """
    func = _TOOL_REGISTRY.get(name)
    if func is None:
        return f"错误：未找到工具 '{name}'"

    try:
        return func(**arguments)
    except TypeError as exc:
        return f"工具参数错误 ({name}): {exc}"
    except Exception as exc:
        return f"工具执行失败 ({name}): {exc}"
