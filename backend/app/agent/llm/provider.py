from __future__ import annotations
import json
import os
from dataclasses import dataclass, field
from typing import Any

try:
    import openai
except ImportError:
    openai = None


@dataclass
class LLMMessage:
    role: str
    content: str = ""
    tool_calls: list[dict] = field(default_factory=list)
    tool_call_id: str = ""
    name: str = ""

    def to_dict(self) -> dict:
        d = {"role": self.role}
        if self.content:
            d["content"] = self.content
        if self.tool_calls:
            d["tool_calls"] = self.tool_calls
        if self.tool_call_id:
            d["tool_call_id"] = self.tool_call_id
        if self.name:
            d["name"] = self.name
        return d


@dataclass
class LLMToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMToolResult:
    tool_call_id: str
    name: str
    content: str


class LLMProvider:
    def __init__(self, api_key: str | None = None, model: str = "gpt-4o"):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        self.model = model
        self.client = None
        if openai and self.api_key:
            self.client = openai.OpenAI(api_key=self.api_key)

    @property
    def available(self) -> bool:
        return self.client is not None

    def chat(
        self,
        messages: list[LLMMessage],
        tools: list[dict] | None = None,
        temperature: float = 0.1,
        max_tokens: int = 4096,
    ) -> LLMMessage:
        if not self.available:
            return self._fallback_response(messages)

        api_messages = [m.to_dict() for m in messages]
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": api_messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        response = self.client.chat.completions.create(**kwargs)
        choice = response.choices[0]

        if choice.message.tool_calls:
            tool_calls = []
            for tc in choice.message.tool_calls:
                try:
                    args = json.loads(tc.function.arguments)
                except json.JSONDecodeError:
                    args = {"raw": tc.function.arguments}
                tool_calls.append({
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": json.dumps(args),
                    },
                })
            return LLMMessage(
                role="assistant",
                content=choice.message.content or "",
                tool_calls=tool_calls,
            )

        return LLMMessage(
            role="assistant",
            content=choice.message.content or "",
        )

    def _fallback_response(self, messages: list[LLMMessage]) -> LLMMessage:
        last_user = ""
        for m in reversed(messages):
            if m.role == "user":
                last_user = m.content
                break

        return LLMMessage(
            role="assistant",
            content=(
                "**No LLM API key configured.**\n\n"
                "To enable the full agent, set the `OPENAI_API_KEY` environment variable:\n\n"
                "```bash\nexport OPENAI_API_KEY=\"sk-your-key-here\"\n```\n\n"
                "Or pass it when starting the server:\n"
                "```bash\nOPENAI_API_KEY=sk-xxx python run.py\n```\n\n"
                "Without an API key, I can still run static analysis tools on your code, "
                "but I won't be able to reason about issues or suggest intelligent fixes.\n\n"
                f"Your message was: *{last_user[:200]}*"
            ),
        )

    def stream_chat(
        self,
        messages: list[LLMMessage],
        tools: list[dict] | None = None,
        temperature: float = 0.1,
        max_tokens: int = 4096,
    ):
        if not self.available:
            yield self._fallback_response(messages)
            return

        api_messages = [m.to_dict() for m in messages]
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": api_messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        stream = self.client.chat.completions.create(**kwargs)

        collected_content = ""
        collected_tool_calls: dict[int, dict] = {}

        for chunk in stream:
            delta = chunk.choices[0].delta if chunk.choices else None
            if not delta:
                continue

            if delta.content:
                collected_content += delta.content
                yield {"type": "content", "data": delta.content}

            if delta.tool_calls:
                for tc in delta.tool_calls:
                    idx = tc.index
                    if idx not in collected_tool_calls:
                        collected_tool_calls[idx] = {
                            "id": tc.id or "",
                            "name": "",
                            "arguments": "",
                        }
                    if tc.id:
                        collected_tool_calls[idx]["id"] = tc.id
                    if tc.function:
                        if tc.function.name:
                            collected_tool_calls[idx]["name"] = tc.function.name
                        if tc.function.arguments:
                            collected_tool_calls[idx]["arguments"] += tc.function.arguments

        if collected_tool_calls:
            tool_calls = []
            for idx in sorted(collected_tool_calls.keys()):
                tc = collected_tool_calls[idx]
                tool_calls.append({
                    "id": tc["id"],
                    "type": "function",
                    "function": {
                        "name": tc["name"],
                        "arguments": tc["arguments"],
                    },
                })
            yield {
                "type": "tool_calls",
                "data": tool_calls,
                "content": collected_content,
            }
        else:
            yield {"type": "done", "data": collected_content}
