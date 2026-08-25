from __future__ import annotations
import os
from pathlib import Path
from typing import Any


ALLOWED_DIRS: list[str] = []


def _is_allowed(path: str) -> bool:
    if not ALLOWED_DIRS:
        return True
    resolved = Path(path).resolve()
    return any(str(resolved).startswith(d) for d in ALLOWED_DIRS)


def read_file(file_path: str, start_line: int = 0, end_line: int = 0) -> dict[str, Any]:
    path = Path(file_path).resolve()
    if not _is_allowed(str(path)):
        return {"error": f"Access denied: {file_path}"}
    if not path.exists():
        return {"error": f"File not found: {file_path}"}
    if not path.is_file():
        return {"error": f"Not a file: {file_path}"}
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
        lines = content.split("\n")
        total_lines = len(lines)
        if start_line or end_line:
            start = max(0, (start_line or 1) - 1)
            end = end_line or total_lines
            lines = lines[start:end]
            content = "\n".join(lines)
        return {
            "file_path": str(path),
            "total_lines": total_lines,
            "content": content[-50000:],
            "size_bytes": path.stat().st_size,
        }
    except Exception as e:
        return {"error": f"Failed to read {file_path}: {e}"}


def write_file(file_path: str, content: str) -> dict[str, Any]:
    path = Path(file_path).resolve()
    if not _is_allowed(str(path)):
        return {"error": f"Access denied: {file_path}"}
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return {"success": True, "file_path": str(path), "bytes_written": len(content.encode())}
    except Exception as e:
        return {"error": f"Failed to write {file_path}: {e}"}


def list_directory(dir_path: str = ".") -> dict[str, Any]:
    path = Path(dir_path).resolve()
    if not _is_allowed(str(path)):
        return {"error": f"Access denied: {dir_path}"}
    if not path.exists():
        return {"error": f"Directory not found: {dir_path}"}
    try:
        entries = []
        for entry in sorted(path.iterdir()):
            entry_type = "dir" if entry.is_dir() else "file"
            size = entry.stat().st_size if entry.is_file() else 0
            entries.append({
                "name": entry.name,
                "type": entry_type,
                "size": size,
                "extension": entry.suffix if entry_type == "file" else "",
            })
        return {"path": str(path), "entries": entries[:100], "total": len(entries)}
    except Exception as e:
        return {"error": f"Failed to list {dir_path}: {e}"}


def search_code(query: str, directory: str = ".", file_pattern: str = "*") -> dict[str, Any]:
    path = Path(directory).resolve()
    if not _is_allowed(str(path)):
        return {"error": f"Access denied: {directory}"}
    try:
        matches = []
        for file_path in path.rglob(file_pattern):
            if file_path.is_file() and "node_modules" not in str(file_path):
                try:
                    content = file_path.read_text(encoding="utf-8", errors="replace")
                    for i, line in enumerate(content.split("\n"), 1):
                        if query.lower() in line.lower():
                            matches.append({
                                "file": str(file_path),
                                "line": i,
                                "content": line.strip()[:200],
                            })
                            if len(matches) >= 50:
                                return {"query": query, "matches": matches, "truncated": True}
                except Exception:
                    continue
        return {"query": query, "matches": matches, "total": len(matches)}
    except Exception as e:
        return {"error": f"Search failed: {e}"}


def register_file_tools(registry):
    from .registry import Tool
    registry.register(Tool(
        name="read_file",
        description="Read the contents of a file. Can read specific line ranges. Use to examine source files in the codebase.",
        category="file",
        parameters={
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Path to the file to read"},
                "start_line": {"type": "integer", "description": "Start line (1-indexed)", "default": 0},
                "end_line": {"type": "integer", "description": "End line (inclusive)", "default": 0},
            },
            "required": ["file_path"],
        },
        function=read_file,
    ))
    registry.register(Tool(
        name="write_file",
        description="Write content to a file. Creates parent directories if needed. Use to apply fixes to source files.",
        category="file",
        parameters={
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Path to write to"},
                "content": {"type": "string", "description": "Content to write"},
            },
            "required": ["file_path", "content"],
        },
        function=write_file,
    ))
    registry.register(Tool(
        name="list_directory",
        description="List files and directories at a given path. Use to explore the project structure.",
        category="file",
        parameters={
            "type": "object",
            "properties": {
                "dir_path": {"type": "string", "description": "Directory path", "default": "."},
            },
        },
        function=list_directory,
    ))
    registry.register(Tool(
        name="search_code",
        description="Search for a string/pattern across all files in a directory. Returns matching lines with file paths and line numbers.",
        category="file",
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query string"},
                "directory": {"type": "string", "description": "Directory to search in", "default": "."},
                "file_pattern": {"type": "string", "description": "File pattern to match (e.g. *.py)", "default": "*"},
            },
            "required": ["query"],
        },
        function=search_code,
    ))
