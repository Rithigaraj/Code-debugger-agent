from __future__ import annotations
import json
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    function: Callable
    category: str = "general"

    def to_openai_schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool):
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def execute(self, name: str, arguments: dict[str, Any]) -> str:
        tool = self._tools.get(name)
        if not tool:
            return json.dumps({"error": f"Tool '{name}' not found"})
        try:
            result = tool.function(**arguments)
            if isinstance(result, str):
                return result
            return json.dumps(result, default=str)
        except Exception as e:
            return json.dumps({"error": f"Tool '{name}' failed: {str(e)}"})

    def get_schemas(self) -> list[dict]:
        return [t.to_openai_schema() for t in self._tools.values()]

    def list_tools(self) -> list[dict]:
        return [
            {"name": t.name, "description": t.description, "category": t.category}
            for t in self._tools.values()
        ]


def create_registry() -> ToolRegistry:
    from .code_analyzer import register_analyzer_tools
    from .shell_runner import register_shell_tools
    from .file_ops import register_file_tools
    from .code_executor import register_executor_tools

    registry = ToolRegistry()
    register_analyzer_tools(registry)
    register_shell_tools(registry)
    register_file_tools(registry)
    register_executor_tools(registry)
    return registry
