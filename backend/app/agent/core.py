from __future__ import annotations
import json
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Generator

from .llm.provider import LLMProvider, LLMMessage
from .tools.registry import ToolRegistry, create_registry
from .memory.store import MemoryStore, SessionMemory

AGENT_SYSTEM_PROMPT = """You are CodeDebug Agent, an autonomous AI debugging agent. You can think, plan, and take actions to debug code across all programming languages.

## Your Capabilities
You have access to these tools:
- **analyze_code**: Static analysis for bugs, security issues, style problems
- **run_pylint**: Deep Python linting
- **run_command**: Execute shell commands (run linters, compilers, etc.)
- **run_python / run_node**: Execute code snippets
- **execute_code**: Sandboxed code execution
- **read_file / write_file**: Read and modify source files
- **list_directory / search_code**: Explore codebases
- **get_runtime_error_info**: Analyze error messages

## How You Work (Agent Loop)
1. **THINK**: Understand the problem. What language? What's the code doing? What might be wrong?
2. **PLAN**: Decide which tool to use first. Think step by step.
3. **ACT**: Call the appropriate tool. You can call multiple tools sequentially.
4. **OBSERVE**: Examine the tool results. What did you find?
5. **ADAPT**: Based on findings, decide next action. Continue until the issue is resolved.
6. **RESPOND**: Give the user a clear summary of findings and fixes.

## Rules
- Always start by analyzing the code when given code to debug
- If you find an error, try to understand the root cause before suggesting fixes
- Execute the code to verify your fix works when possible
- Be thorough but efficient - don't repeat unnecessary steps
- When you find and fix issues, explain what was wrong and why your fix works
- If no LLM API key is available, use the tools directly and report results

## Output Format
When responding to the user:
- Start with a brief summary of what you found
- List issues with line numbers and severity
- Provide fixed code when possible
- Explain the root cause of each issue
- Verify the fix by running the code if applicable
"""


@dataclass
class AgentStep:
    step_number: int
    action: str
    tool_name: str = ""
    tool_args: dict = field(default_factory=dict)
    tool_result: str = ""
    thinking: str = ""
    timestamp: str = ""

    def to_dict(self) -> dict:
        return {
            "step_number": self.step_number,
            "action": self.action,
            "tool_name": self.tool_name,
            "tool_args": self.tool_args,
            "tool_result": self.tool_result[:2000],
            "thinking": self.thinking,
            "timestamp": self.timestamp,
        }


class Agent:
    def __init__(self, api_key: str | None = None, model: str = "gpt-4o", max_steps: int = 15):
        self.llm = LLMProvider(api_key=api_key, model=model)
        self.tools = create_registry()
        self.memory_store = MemoryStore()
        self.max_steps = max_steps

    def run(self, user_message: str, session: SessionMemory, code: str | None = None,
            language: str = "auto", file_name: str | None = None) -> Generator[dict, None, None]:
        step_count = 0

        if code:
            session.update_context(current_code=code, current_language=language, current_file=file_name)

        session.add_message("user", user_message)

        system_msg = self._build_system_message(session)
        messages = [LLMMessage(role="system", content=system_msg)]
        messages.extend(self._history_to_messages(session))

        yield {"type": "status", "data": "Agent thinking..."}

        while step_count < self.max_steps:
            step_count += 1
            yield {"type": "step_start", "data": {"step": step_count, "max_steps": self.max_steps}}

            if self.llm.available:
                response = self.llm.chat(messages, tools=self.tools.get_schemas())
            else:
                response = self._tool_fallback(user_message, session, code, language)

            if response.tool_calls:
                for tc in response.tool_calls:
                    tool_name = tc["function"]["name"]
                    try:
                        tool_args = json.loads(tc["function"]["arguments"])
                    except json.JSONDecodeError:
                        tool_args = {"raw": tc["function"]["arguments"]}

                    yield {
                        "type": "tool_call",
                        "data": {
                            "step": step_count,
                            "tool": tool_name,
                            "arguments": tool_args,
                        },
                    }

                    result_str = self.tools.execute(tool_name, tool_args)
                    try:
                        result_data = json.loads(result_str)
                    except json.JSONDecodeError:
                        result_data = {"output": result_str}

                    session.add_tool_call(tool_name, tool_args, result_data)

                    yield {
                        "type": "tool_result",
                        "data": {
                            "step": step_count,
                            "tool": tool_name,
                            "result": result_data,
                        },
                    }

                    if tool_name == "analyze_code" and isinstance(result_data, dict):
                        issues = result_data.get("issues", [])
                        session.update_context(
                            issues_found=session.context["issues_found"] + issues,
                            current_language=result_data.get("language", session.context["current_language"]),
                        )
                        if issues:
                            self.memory_store.record_pattern(
                                result_data.get("language", "unknown"),
                                issues[0].get("category", "unknown"),
                                issues[0].get("message", ""),
                            )

                    if tool_name == "execute_code" and isinstance(result_data, dict):
                        if not result_data.get("success") and result_data.get("stderr"):
                            self.memory_store.record_pattern(
                                session.context["current_language"],
                                "runtime_error",
                                result_data["stderr"][:200],
                            )

                    messages.append(LLMMessage(role="assistant", content=response.content, tool_calls=[tc]))
                    messages.append(LLMMessage(
                        role="tool",
                        content=result_str[:8000],
                        tool_call_id=tc["id"],
                        name=tool_name,
                    ))

                if not response.content:
                    continue
            else:
                final_reply = response.content
                session.add_message("assistant", final_reply)

                yield {
                    "type": "final",
                    "data": {
                        "reply": final_reply,
                        "steps": step_count,
                        "context": session.get_context_summary(),
                        "total_issues": len(session.context["issues_found"]),
                        "fixes_applied": len(session.context["fixes_applied"]),
                    },
                }

                self.memory_store.save_session(session)
                return

        yield {
            "type": "final",
            "data": {
                "reply": (
                    f"Reached maximum steps ({self.max_steps}). Here's what I found so far:\n\n"
                    f"- Issues found: {len(session.context['issues_found'])}\n"
                    f"- Fixes applied: {len(session.context['fixes_applied'])}\n"
                    f"- Context: {session.get_context_summary()}\n\n"
                    "Please provide more details or ask me to focus on a specific issue."
                ),
                "steps": step_count,
                "context": session.get_context_summary(),
                "total_issues": len(session.context["issues_found"]),
                "fixes_applied": len(session.context["fixes_applied"]),
            },
        }
        self.memory_store.save_session(session)

    def run_sync(self, user_message: str, session: SessionMemory, code: str | None = None,
                 language: str = "auto", file_name: str | None = None) -> dict[str, Any]:
        steps = []
        final = None
        for event in self.run(user_message, session, code, language, file_name):
            if event["type"] == "tool_call":
                steps.append(AgentStep(
                    step_number=event["data"]["step"],
                    action="tool_call",
                    tool_name=event["data"]["tool"],
                    tool_args=event["data"]["arguments"],
                    timestamp=datetime.utcnow().isoformat(),
                ))
            elif event["type"] == "tool_result":
                if steps:
                    steps[-1].tool_result = json.dumps(event["data"]["result"])[:2000]
            elif event["type"] == "final":
                final = event["data"]

        return {
            "reply": final["reply"] if final else "Agent could not complete the task.",
            "steps": [s.to_dict() for s in steps],
            "context": session.get_context_summary(),
            "session_id": session.session_id,
            "total_issues": final.get("total_issues", 0) if final else 0,
            "fixes_applied": final.get("fixes_applied", 0) if final else 0,
        }

    def _build_system_message(self, session: SessionMemory) -> str:
        parts = [AGENT_SYSTEM_PROMPT]

        if session.context["current_code"]:
            lang = session.context["current_language"]
            parts.append(f"\n## Current Context\nLanguage: {lang}")
            if session.context["current_file"]:
                parts.append(f"File: {session.context['current_file']}")
            parts.append(f"Code:\n```\n{session.context['current_code'][:10000]}\n```")

        patterns = self.memory_store.get_patterns(session.context["current_language"], limit=5)
        if patterns:
            parts.append("\n## Known Patterns (from past debugging)")
            for p in patterns:
                parts.append(f"- {p['error_type']}: {p['fix_pattern'][:100]} (seen {p['occupation_count']} times)")

        return "\n".join(parts)

    def _history_to_messages(self, session: SessionMemory) -> list[LLMMessage]:
        messages = []
        for msg in session.messages[-20:]:
            messages.append(LLMMessage(role=msg["role"], content=msg["content"]))
        return messages

    def _tool_fallback(self, user_message: str, session: SessionMemory,
                       code: str | None, language: str) -> LLMMessage:
        if code:
            analyze_result = self.tools.execute("analyze_code", {
                "code": code, "language": language, "file_name": session.context.get("current_file"),
            })
            result_data = json.loads(analyze_result)
            issues = result_data.get("issues", [])
            session.update_context(issues_found=issues, current_language=result_data.get("language", language))

            reply = f"## Analysis Complete ({result_data.get('language', 'unknown')})\n\n"
            reply += f"Found **{len(issues)} issues**:\n\n"
            for issue in issues:
                severity = issue.get("severity", "info").upper()
                reply += f"- **Line {issue.get('line', '?')}** [{severity}] {issue.get('message', 'Unknown issue')}\n"
                if issue.get("suggestion"):
                    reply += f"  Suggestion: {issue['suggestion']}\n"
                reply += "\n"

            metrics = result_data.get("metrics", {})
            reply += f"\n**Metrics**: Errors: {metrics.get('errors', 0)} | Warnings: {metrics.get('warnings', 0)} | Info: {metrics.get('info', 0)}"
            return LLMMessage(role="assistant", content=reply)

        return LLMMessage(
            role="assistant",
            content=(
                "I'm ready to debug your code! Please provide:\n"
                "1. The code you want me to analyze\n"
                "2. The programming language (or I can auto-detect)\n"
                "3. Any error messages you're seeing\n\n"
                "I'll autonomously analyze, find issues, and suggest fixes."
            ),
        )
