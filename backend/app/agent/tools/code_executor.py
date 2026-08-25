from __future__ import annotations
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def execute_python_sandbox(code: str, args: list[str] | None = None) -> dict[str, Any]:
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write(code)
        f.flush()
        try:
            cmd = [sys.executable, f.name] + (args or [])
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=30,
                env={**__import__("os").environ, "PYTHONDONTWRITEBYTECODE": "1"},
            )
            return {
                "success": result.returncode == 0,
                "stdout": result.stdout[-5000:],
                "stderr": result.stderr[-3000:],
                "returncode": result.returncode,
                "language": "python",
            }
        except subprocess.TimeoutExpired:
            return {"success": False, "error": "Execution timed out after 30s", "language": "python"}
        except Exception as e:
            return {"success": False, "error": str(e), "language": "python"}
        finally:
            Path(f.name).unlink(missing_ok=True)


def execute_node_sandbox(code: str) -> dict[str, Any]:
    with tempfile.NamedTemporaryFile(mode="w", suffix=".js", delete=False) as f:
        f.write(code)
        f.flush()
        try:
            result = subprocess.run(
                ["node", f.name], capture_output=True, text=True, timeout=30,
            )
            return {
                "success": result.returncode == 0,
                "stdout": result.stdout[-5000:],
                "stderr": result.stderr[-3000:],
                "returncode": result.returncode,
                "language": "javascript",
            }
        except FileNotFoundError:
            return {"success": False, "error": "Node.js not installed", "language": "javascript"}
        except subprocess.TimeoutExpired:
            return {"success": False, "error": "Execution timed out after 30s", "language": "javascript"}
        except Exception as e:
            return {"success": False, "error": str(e), "language": "javascript"}
        finally:
            Path(f.name).unlink(missing_ok=True)


def test_code(code: str, language: str = "python", test_input: str = "") -> dict[str, Any]:
    if language == "python":
        full_code = code
        if test_input:
            full_code += f"\n\n# Test input\nimport sys\nfrom io import StringIO\nsys.stdin = StringIO('''{test_input}''')\n"
        return execute_python_sandbox(full_code)
    elif language in ("javascript", "typescript"):
        return execute_node_sandbox(code)
    return {"success": False, "error": f"Sandbox execution not available for {language}"}


def get_runtime_error_info(error_message: str) -> dict[str, Any]:
    info = {"message": error_message, "hints": []}

    if "SyntaxError" in error_message:
        info["category"] = "syntax"
        info["hints"].append("Check for missing colons, parentheses, or quotes")
        info["hints"].append("Verify indentation is consistent")
    elif "NameError" in error_message:
        info["category"] = "runtime"
        import re
        match = re.search(r"name '(\w+)' is not defined", error_message)
        if match:
            info["hints"].append(f"Variable '{match.group(1)}' is not defined. Check spelling and scope.")
    elif "TypeError" in error_message:
        info["category"] = "runtime"
        info["hints"].append("Check that you're passing the correct types to functions")
        info["hints"].append("Verify the function signature matches your arguments")
    elif "IndexError" in error_message:
        info["category"] = "runtime"
        info["hints"].append("Check your array index bounds")
        info["hints"].append("Use len(array) to verify size before accessing")
    elif "KeyError" in error_message:
        info["category"] = "runtime"
        info["hints"].append("Check that the dictionary key exists")
        info["hints"].append("Use .get(key, default) instead of direct access")
    elif "ImportError" in error_message or "ModuleNotFoundError" in error_message:
        info["category"] = "import"
        info["hints"].append("Check if the module is installed")
        info["hints"].append("Verify the import path is correct")
    elif "IndentationError" in error_message:
        info["category"] = "syntax"
        info["hints"].append("Use consistent indentation (4 spaces recommended for Python)")
    elif "AttributeError" in error_message:
        info["category"] = "runtime"
        info["hints"].append("Check that the object has the attribute you're trying to access")
        info["hints"].append("Verify the object type")
    elif "RecursionError" in error_message:
        info["category"] = "runtime"
        info["hints"].append("Infinite recursion detected. Add a base case to your recursive function.")
    elif "ConnectionError" in error_message or "TimeoutError" in error_message:
        info["category"] = "network"
        info["hints"].append("Check network connectivity")
        info["hints"].append("Verify the endpoint URL is correct")

    return info


def register_executor_tools(registry):
    from .registry import Tool
    registry.register(Tool(
        name="execute_code",
        description="Execute code in a sandboxed environment. Returns stdout, stderr, and exit code. Use to test if code runs correctly or to reproduce bugs.",
        category="execution",
        parameters={
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Code to execute"},
                "language": {"type": "string", "description": "Language: python or javascript", "default": "python"},
            },
            "required": ["code"],
        },
        function=test_code,
    ))
