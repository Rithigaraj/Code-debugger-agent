from __future__ import annotations
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Severity(str, Enum):
    CRITICAL = "critical"
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"
    STYLE = "style"
    HINT = "hint"


class Language(str, Enum):
    PYTHON = "python"
    JAVASCRIPT = "javascript"
    TYPESCRIPT = "typescript"
    JAVA = "java"
    CPP = "cpp"
    C = "c"
    GO = "go"
    RUST = "rust"
    RUBY = "ruby"
    PHP = "php"
    SHELL = "shell"
    SQL = "sql"
    HTML = "html"
    CSS = "css"
    JSON = "json"
    YAML = "yaml"
    MARKDOWN = "markdown"
    AUTO = "auto"


class IssueCategory(str, Enum):
    SYNTAX = "syntax"
    RUNTIME = "runtime"
    LOGIC = "logic"
    STYLE = "style"
    SECURITY = "security"
    PERFORMANCE = "performance"
    TYPE_ERROR = "type_error"
    IMPORT = "import"
    DEPRECATED = "deprecated"
    BEST_PRACTICE = "best_practice"


class CodeIssue(BaseModel):
    id: str
    line: int
    column: int = 0
    end_line: int | None = None
    end_column: int | None = None
    severity: Severity
    category: IssueCategory
    code: str = ""
    message: str
    suggestion: str = ""
    fix_available: bool = False
    fix_diff: str = ""
    source: str = "analyzer"


class AnalysisResult(BaseModel):
    language: str
    file_path: str | None = None
    issues: list[CodeIssue] = []
    total_issues: int = 0
    error_count: int = 0
    warning_count: int = 0
    info_count: int = 0
    style_score: float = 100.0
    complexity_score: float = 0.0
    suggestions: list[str] = []
    execution_time_ms: float = 0.0
    analyzer_used: str = "builtin"


class ChatMessage(BaseModel):
    role: str = "user"
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    metadata: dict[str, Any] = {}


class DebugSession(BaseModel):
    session_id: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    language: str = "auto"
    messages: list[ChatMessage] = []
    current_code: str = ""
    current_language: str = ""
    file_name: str | None = None
    analysis_history: list[AnalysisResult] = []


class AnalyzeRequest(BaseModel):
    code: str
    language: str = "auto"
    file_name: str | None = None
    context: str = ""


class ChatRequest(BaseModel):
    session_id: str | None = None
    message: str
    code: str | None = None
    language: str = "auto"
    file_name: str | None = None


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    analysis: AnalysisResult | None = None
    suggested_fixes: list[dict[str, Any]] = []
    language_detected: str | None = None


class ApplyFixRequest(BaseModel):
    session_id: str
    issue_id: str
    code: str


class FileUploadResponse(BaseModel):
    file_name: str
    language: str
    size: int
    encoding: str


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "1.0.0"
    supported_languages: list[str] = []
    uptime_seconds: float = 0.0


class WebSocketMessage(BaseModel):
    type: str
    data: dict[str, Any] = {}
