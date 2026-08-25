from __future__ import annotations
import ast
import json
import re
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any


def analyze_code(code: str, language: str = "auto", file_name: str | None = None) -> dict[str, Any]:
    if language == "auto":
        language = _detect_language(code, file_name)

    results = {
        "language": language,
        "file_name": file_name,
        "issues": [],
        "metrics": {},
    }

    if language == "python":
        results = _analyze_python(code, results)
    elif language in ("javascript", "typescript"):
        results = _analyze_js(code, results)
    else:
        results = _analyze_generic(code, language, results)

    results["metrics"]["total_issues"] = len(results["issues"])
    results["metrics"]["errors"] = sum(1 for i in results["issues"] if i["severity"] == "error")
    results["metrics"]["warnings"] = sum(1 for i in results["issues"] if i["severity"] == "warning")
    results["metrics"]["info"] = sum(1 for i in results["issues"] if i["severity"] == "info")
    return results


def _detect_language(code: str, file_name: str | None = None) -> str:
    if file_name:
        ext_map = {
            ".py": "python", ".js": "javascript", ".jsx": "javascript",
            ".ts": "typescript", ".tsx": "typescript", ".java": "java",
            ".cpp": "cpp", ".cc": "cpp", ".c": "c", ".h": "c",
            ".go": "go", ".rs": "rust", ".rb": "ruby", ".php": "php",
            ".sh": "shell", ".sql": "sql", ".html": "html", ".css": "css",
        }
        ext = Path(file_name).suffix.lower()
        if ext in ext_map:
            return ext_map[ext]

    scores = {}
    patterns = {
        "python": [r"\bdef\s+\w+\s*\(", r"\bimport\s+\w+", r"\bself\.\w+", r"\bprint\s*\("],
        "javascript": [r"\bfunction\s+\w+\s*\(", r"\bconst\s+\w+\s*=", r"\bconsole\.\w+\(", r"=>\s*\{"],
        "typescript": [r":\s*(string|number|boolean)\b", r"\binterface\s+\w+", r"\benum\s+\w+"],
        "java": [r"\bpublic\s+(class|static|void)\b", r"\bSystem\.out\.print", r"\bimport\s+java\."],
        "go": [r"\bfunc\s+\w+\s*\(", r"\bpackage\s+\w+", r":=\s*", r"\bfmt\.\w+"],
        "rust": [r"\bfn\s+\w+\s*\(", r"\blet\s+mut\s+", r"\bimpl\s+\w+", r"\bpub\s+"],
    }
    for lang, pats in patterns.items():
        scores[lang] = sum(len(re.findall(p, code)) for p in pats)
    return max(scores, key=scores.get) if scores else "unknown"


def _analyze_python(code: str, results: dict) -> dict:
    lines = code.split("\n")
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        results["issues"].append({
            "id": str(uuid.uuid4())[:8],
            "line": e.lineno or 1,
            "column": e.offset or 0,
            "severity": "error",
            "category": "syntax",
            "code": "E999",
            "message": f"SyntaxError: {e.msg}",
            "suggestion": "Fix the syntax error at this location.",
        })
        return results

    for node in ast.walk(tree):
        if isinstance(node, ast.Try):
            for handler in node.handlers:
                if handler.type is None:
                    results["issues"].append({
                        "id": str(uuid.uuid4())[:8],
                        "line": handler.lineno,
                        "severity": "warning",
                        "category": "best_practice",
                        "code": "W0702",
                        "message": "Bare except catches all exceptions",
                        "suggestion": "Use 'except Exception:' or catch specific exceptions.",
                    })

        if isinstance(node, ast.ImportFrom):
            if node.names and any(a.name == "*" for a in node.names):
                results["issues"].append({
                    "id": str(uuid.uuid4())[:8],
                    "line": node.lineno,
                    "severity": "warning",
                    "category": "import",
                    "code": "W0401",
                    "message": f"Wildcard import from '{node.module}'",
                    "suggestion": f"Import specific names: from {node.module} import name1, name2",
                })

        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            total_args = len(node.args.args) + len(node.args.posonlyargs) + len(node.args.kwonlyargs)
            if total_args > 5:
                results["issues"].append({
                    "id": str(uuid.uuid4())[:8],
                    "line": node.lineno,
                    "severity": "warning",
                    "category": "best_practice",
                    "code": "R0913",
                    "message": f"Function '{node.name}' has {total_args} arguments",
                    "suggestion": "Use a dataclass or dict to group parameters.",
                })

    security_patterns = [
        (r"\beval\s*\(", "error", "security", "S307", "Use of eval() - potential code injection"),
        (r"\bexec\s*\(", "error", "security", "S102", "Use of exec() - potential code execution"),
        (r"password\s*=\s*[\"'][^\"']+[\"']", "warning", "security", "S105", "Hardcoded password"),
    ]
    for i, line in enumerate(lines, 1):
        for pattern, sev, cat, code, msg in security_patterns:
            if re.search(pattern, line, re.IGNORECASE):
                results["issues"].append({
                    "id": str(uuid.uuid4())[:8],
                    "line": i,
                    "severity": sev,
                    "category": cat,
                    "code": code,
                    "message": msg,
                    "suggestion": "Review and fix this security issue.",
                })

    for i, line in enumerate(lines, 1):
        if len(line) > 120:
            results["issues"].append({
                "id": str(uuid.uuid4())[:8],
                "line": i,
                "severity": "info",
                "category": "style",
                "code": "E501",
                "message": f"Line too long ({len(line)} > 120)",
                "suggestion": "Break the line into shorter segments.",
            })

    complexity = sum(1 for node in ast.walk(tree) if isinstance(node, (ast.If, ast.For, ast.While, ast.With, ast.Try)))
    results["metrics"]["complexity"] = complexity + 1
    return results


def _analyze_js(code: str, results: dict) -> dict:
    lines = code.split("\n")

    if code.count("{") != code.count("}"):
        results["issues"].append({
            "id": str(uuid.uuid4())[:8], "line": 1, "severity": "error",
            "category": "syntax", "code": "E001",
            "message": f"Mismatched braces: {code.count('{')} open vs {code.count('}')} close",
            "suggestion": "Check for missing or extra braces.",
        })
    if code.count("(") != code.count(")"):
        results["issues"].append({
            "id": str(uuid.uuid4())[:8], "line": 1, "severity": "error",
            "category": "syntax", "code": "E002",
            "message": f"Mismatched parentheses: {code.count('(')} open vs {code.count(')')} close",
            "suggestion": "Check for missing or extra parentheses.",
        })

    patterns = [
        (r"==(?!=)", "warning", "logic", "eqeqeq", "Use === instead of ==", "Replace == with ==="),
        (r"\bvar\s+", "warning", "best_practice", "no-var", "var used instead of let/const", "Use const or let"),
        (r"\beval\s*\(", "error", "security", "no-eval", "eval() - code injection risk", "Avoid eval()"),
        (r"\binnerHTML\s*=", "error", "security", "no-inner-html", "innerHTML - XSS risk", "Use textContent"),
        (r"console\.(log|warn|error)\(", "info", "best_practice", "no-console", "Console statement in code", "Remove before production"),
    ]

    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith("//") or stripped.startswith("/*"):
            continue
        for pattern, sev, cat, code_id, msg, sug in patterns:
            if re.search(pattern, stripped):
                results["issues"].append({
                    "id": str(uuid.uuid4())[:8], "line": i, "severity": sev,
                    "category": cat, "code": code_id, "message": msg, "suggestion": sug,
                })

    return results


def _analyze_generic(code: str, language: str, results: dict) -> dict:
    lines = code.split("\n")
    lang_patterns = {
        "java": [
            (r"System\.out\.print", "warning", "SYSOUT", "System.out.println used"),
            (r"\bcatch\s*\(\s*Exception", "warning", "EX001", "Catching generic Exception"),
        ],
        "cpp": [
            (r"\bgets\s*\(", "error", "gets", "gets() - buffer overflow"),
            (r"\bsprintf\s*\(", "warning", "sprintf", "sprintf() - buffer overflow risk"),
        ],
        "go": [
            (r"\bfmt\.Print", "info", "PRINT", "fmt.Print used"),
        ],
        "rust": [
            (r"\bunwrap\(\)", "warning", "unwrap", "unwrap() can panic"),
            (r"\bpanic!\s*\(", "warning", "panic", "Explicit panic"),
        ],
        "ruby": [
            (r"\beval\s*\(", "error", "eval", "eval() - code injection"),
        ],
        "php": [
            (r"\beval\s*\(", "error", "eval", "eval() - code injection"),
            (r"\$_(GET|POST|REQUEST)", "warning", "superglobal", "Direct superglobal use"),
        ],
    }

    patterns = lang_patterns.get(language, [])
    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        for pattern, sev, code_id, msg in patterns:
            if re.search(pattern, stripped):
                results["issues"].append({
                    "id": str(uuid.uuid4())[:8], "line": i, "severity": sev,
                    "category": "best_practice", "code": code_id, "message": msg,
                    "suggestion": "Review and fix this issue.",
                })

    for i, line in enumerate(lines, 1):
        if len(line) > 120 and language not in ("html", "css", "json", "yaml"):
            results["issues"].append({
                "id": str(uuid.uuid4())[:8], "line": i, "severity": "info",
                "category": "style", "code": "line-length",
                "message": f"Line too long ({len(line)} > 120)",
                "suggestion": "Break the line.",
            })

    return results


def run_pylint(code: str) -> dict[str, Any]:
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write(code)
            f.flush()
            result = subprocess.run(
                [sys.executable, "-m", "pylint", "--output-format=json", f.name],
                capture_output=True, text=True, timeout=30,
            )
            Path(f.name).unlink(missing_ok=True)
            if result.stdout.strip():
                issues = json.loads(result.stdout)
                return {"success": True, "issues": issues, "raw": result.stdout}
            return {"success": True, "issues": [], "raw": result.stderr or "No issues found"}
    except FileNotFoundError:
        return {"success": False, "error": "pylint not installed. Run: pip install pylint"}
    except subprocess.TimeoutExpired:
        return {"success": False, "error": "pylint timed out after 30s"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def run_eslint(code: str, file_name: str = "test.js") -> dict[str, Any]:
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".js", delete=False) as f:
            f.write(code)
            f.flush()
            result = subprocess.run(
                ["npx", "eslint", "--format=json", f.name],
                capture_output=True, text=True, timeout=30,
            )
            Path(f.name).unlink(missing_ok=True)
            if result.stdout.strip():
                return {"success": True, "issues": json.loads(result.stdout), "raw": result.stdout}
            return {"success": True, "issues": [], "raw": result.stderr or "No issues found"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def register_analyzer_tools(registry):
    from .registry import Tool
    from .code_executor import get_runtime_error_info as _get_runtime_error_info
    registry.register(Tool(
        name="analyze_code",
        description="Analyze code for bugs, security issues, style problems, and logic errors. Supports Python, JavaScript, TypeScript, Java, C/C++, Go, Rust, Ruby, PHP, and more. Returns a structured list of issues with line numbers, severity, and suggestions.",
        category="analysis",
        parameters={
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "The source code to analyze"},
                "language": {"type": "string", "description": "Programming language (auto-detect if not specified)", "default": "auto"},
                "file_name": {"type": "string", "description": "Original file name for extension-based detection"},
            },
            "required": ["code"],
        },
        function=analyze_code,
    ))
    registry.register(Tool(
        name="run_pylint",
        description="Run pylint on Python code for deeper static analysis. Returns detailed lint warnings and errors.",
        category="analysis",
        parameters={
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Python code to lint"},
            },
            "required": ["code"],
        },
        function=run_pylint,
    ))
    registry.register(Tool(
        name="get_runtime_error_info",
        description="Analyze a runtime error message and provide debugging hints and category classification.",
        category="analysis",
        parameters={
            "type": "object",
            "properties": {
                "error_message": {"type": "string", "description": "The error message to analyze"},
            },
            "required": ["error_message"],
        },
        function=_get_runtime_error_info,
    ))
