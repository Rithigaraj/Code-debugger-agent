from __future__ import annotations
import json
import subprocess
import sys
import os
from typing import Any


def run_command(command: str, timeout: int = 30, cwd: str | None = None) -> dict[str, Any]:
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=cwd,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )
        return {
            "success": result.returncode == 0,
            "stdout": result.stdout[-5000:] if result.stdout else "",
            "stderr": result.stderr[-3000:] if result.stderr else "",
            "returncode": result.returncode,
        }
    except subprocess.TimeoutExpired:
        return {"success": False, "error": f"Command timed out after {timeout}s"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def run_python(code: str) -> dict[str, Any]:
    try:
        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=30,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )
        return {
            "success": result.returncode == 0,
            "stdout": result.stdout[-5000:] if result.stdout else "",
            "stderr": result.stderr[-3000:] if result.stderr else "",
            "returncode": result.returncode,
        }
    except subprocess.TimeoutExpired:
        return {"success": False, "error": "Execution timed out after 30s"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def run_node(code: str) -> dict[str, Any]:
    try:
        result = subprocess.run(
            ["node", "-e", code],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return {
            "success": result.returncode == 0,
            "stdout": result.stdout[-5000:] if result.stdout else "",
            "stderr": result.stderr[-3000:] if result.stderr else "",
            "returncode": result.returncode,
        }
    except FileNotFoundError:
        return {"success": False, "error": "Node.js not found. Install Node.js to enable JS execution."}
    except subprocess.TimeoutExpired:
        return {"success": False, "error": "Execution timed out after 30s"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def register_shell_tools(registry):
    from .registry import Tool
    registry.register(Tool(
        name="run_command",
        description="Execute a shell command and return stdout/stderr. Use this to run linters, compilers, package managers, git commands, etc.",
        category="execution",
        parameters={
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "Shell command to execute"},
                "timeout": {"type": "integer", "description": "Timeout in seconds", "default": 30},
                "cwd": {"type": "string", "description": "Working directory"},
            },
            "required": ["command"],
        },
        function=run_command,
    ))
    registry.register(Tool(
        name="run_python",
        description="Execute a Python code snippet and capture output. Use to test fixes or verify behavior.",
        category="execution",
        parameters={
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Python code to execute"},
            },
            "required": ["code"],
        },
        function=run_python,
    ))
    registry.register(Tool(
        name="run_node",
        description="Execute a JavaScript/Node.js code snippet and capture output.",
        category="execution",
        parameters={
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "JavaScript code to execute"},
            },
            "required": ["code"],
        },
        function=run_node,
    ))
