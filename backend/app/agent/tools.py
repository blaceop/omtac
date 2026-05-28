import ast
import math
import operator
import re
from urllib.parse import quote_plus

import httpx


BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
UNARY_OPERATORS = {ast.UAdd: operator.pos, ast.USub: operator.neg}
ALLOWED_FUNCTIONS = {name: getattr(math, name) for name in dir(math) if not name.startswith("_")}
ALLOWED_FUNCTIONS.update({"abs": abs, "round": round, "min": min, "max": max})


def web_search(query: str) -> str:
    url = f"https://r.jina.ai/http://duckduckgo.com/html/?q={quote_plus(query)}"
    with httpx.Client(timeout=15.0, follow_redirects=True) as client:
        response = client.get(url)
        response.raise_for_status()
    text = re.sub(r"\n{3,}", "\n\n", response.text)
    return text[:6000]


def evaluate_math(node: ast.AST):
    if isinstance(node, ast.Expression):
        return evaluate_math(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in BINARY_OPERATORS:
        return BINARY_OPERATORS[type(node.op)](evaluate_math(node.left), evaluate_math(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in UNARY_OPERATORS:
        return UNARY_OPERATORS[type(node.op)](evaluate_math(node.operand))
    if isinstance(node, ast.Name) and node.id in ALLOWED_FUNCTIONS:
        return ALLOWED_FUNCTIONS[node.id]
    if isinstance(node, ast.Call):
        func = evaluate_math(node.func)
        args = [evaluate_math(arg) for arg in node.args]
        return func(*args)
    raise ValueError("Expression contains unsupported syntax")


def calculator(expression: str) -> str:
    tree = ast.parse(expression, mode="eval")
    return str(evaluate_math(tree))


TOOLS = [
    {
        "name": "web_search",
        "description": "Search the web when current or external facts are needed. Use this before making factual claims not provided in the workflow input.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query"}
            },
            "required": ["query"],
        },
    },
    {
        "name": "calculator",
        "description": "Evaluate a safe math expression for calculations.",
        "input_schema": {
            "type": "object",
            "properties": {
                "expression": {"type": "string", "description": "Math expression, e.g. 12 * (3 + 4)"}
            },
            "required": ["expression"],
        },
    },
]

def openai_compatible_tools() -> list[dict]:
    return [
        {
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool["description"],
                "parameters": tool["input_schema"],
            },
        }
        for tool in TOOLS
    ]


def execute_tool(name: str, tool_input: dict) -> str:
    if name == "web_search":
        return web_search(str(tool_input.get("query", "")))
    if name == "calculator":
        return calculator(str(tool_input.get("expression", "")))
    raise ValueError(f"Unknown tool: {name}")
