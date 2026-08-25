import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
UPLOADS_DIR = DATA_DIR / "uploads"
UPLOADS_DIR.mkdir(exist_ok=True)
SESSIONS_DIR = DATA_DIR / "sessions"
SESSIONS_DIR.mkdir(exist_ok=True)

HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8100"))
DEBUG = os.getenv("DEBUG", "true").lower() == "true"

MAX_CODE_SIZE = 500_000
MAX_FILE_UPLOAD_SIZE = 2_000_000

SUPPORTED_LANGUAGES = {
    "python": {"extensions": [".py"], "linter": "ast", "analyzer": "python"},
    "javascript": {"extensions": [".js", ".jsx", ".mjs"], "linter": "semgrep", "analyzer": "js"},
    "typescript": {"extensions": [".ts", ".tsx"], "linter": "semgrep", "analyzer": "ts"},
    "java": {"extensions": [".java"], "linter": "semgrep", "analyzer": "java"},
    "cpp": {"extensions": [".cpp", ".cc", ".cxx", ".hpp", ".h"], "linter": "cppcheck", "analyzer": "cpp"},
    "c": {"extensions": [".c", ".h"], "linter": "cppcheck", "analyzer": "c"},
    "go": {"extensions": [".go"], "linter": "go vet", "analyzer": "go"},
    "rust": {"extensions": [".rs"], "linter": "clippy", "analyzer": "rust"},
    "ruby": {"extensions": [".rb"], "linter": "ruby", "analyzer": "ruby"},
    "php": {"extensions": [".php"], "linter": "php", "analyzer": "php"},
    "shell": {"extensions": [".sh", ".bash"], "linter": "shellcheck", "analyzer": "shell"},
    "sql": {"extensions": [".sql"], "linter": "sql", "analyzer": "sql"},
    "html": {"extensions": [".html", ".htm"], "linter": "html", "analyzer": "html"},
    "css": {"extensions": [".css"], "linter": "css", "analyzer": "css"},
    "json": {"extensions": [".json"], "linter": "json", "analyzer": "json"},
    "yaml": {"extensions": [".yaml", ".yml"], "linter": "yaml", "analyzer": "yaml"},
    "markdown": {"extensions": [".md", ".markdown"], "linter": "none", "analyzer": "markdown"},
}

SEVERITY_ORDER = {"critical": 0, "error": 1, "warning": 2, "info": 3, "style": 4, "hint": 5}
