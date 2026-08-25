from __future__ import annotations
import re
import uuid
from typing import Any

from ..schemas import AnalysisResult, CodeIssue, IssueCategory, Severity


GENERIC_PATTERNS = {
    "java": [
        {"pattern": r"System\.out\.print", "severity": "warning", "category": "best_practice",
         "code": "SYSOUT", "message": "System.out.println used for output",
         "suggestion": "Use a logging framework (SLF4J, Log4j) instead of System.out."},
        {"pattern": r"\bcatch\s*\(\s*Exception\s+\w+\s*\)", "severity": "warning", "category": "best_practice",
         "code": "EX001", "message": "Catching generic Exception",
         "suggestion": "Catch specific exception types for better error handling."},
        {"pattern": r"(password|secret|key)\s*=\s*\"[^\"]+\"", "severity": "critical", "category": "security",
         "code": "SEC001", "message": "Hardcoded credential detected",
         "suggestion": "Use environment variables or a vault service for secrets."},
    ],
    "cpp": [
        {"pattern": r"\bgets\s*\(", "severity": "critical", "category": "security",
         "code": "gets", "message": "Use of gets() - buffer overflow vulnerability",
         "suggestion": "Use fgets() or std::getline() instead of gets()."},
        {"pattern": r"\bsprintf\s*\(", "severity": "warning", "category": "security",
         "code": "sprintf", "message": "sprintf() can cause buffer overflow",
         "suggestion": "Use snprintf() to limit output buffer size."},
        {"pattern": r"\bmalloc\s*\(", "severity": "info", "category": "best_practice",
         "code": "malloc", "message": "Manual memory allocation with malloc",
         "suggestion": "In C++, prefer smart pointers (std::unique_ptr, std::shared_ptr)."},
        {"pattern": r"#define\s+\w+\s+\d+", "severity": "info", "category": "best_practice",
         "code": "macro", "message": "Use of macro constant",
         "suggestion": "Use constexpr or const instead of #define for type safety."},
    ],
    "c": [
        {"pattern": r"\bgets\s*\(", "severity": "critical", "category": "security",
         "code": "gets", "message": "Use of gets() - buffer overflow vulnerability",
         "suggestion": "Use fgets() instead of gets()."},
        {"pattern": r"\bstrcpy\s*\(", "severity": "warning", "category": "security",
         "code": "strcpy", "message": "strcpy() can cause buffer overflow",
         "suggestion": "Use strncpy() to limit copy length."},
        {"pattern": r"\bscanf\s*\([^)]*%s", "severity": "warning", "category": "security",
         "code": "scanf", "message": "scanf with %s can cause buffer overflow",
         "suggestion": "Use fgets() or limit scanf width specifier."},
    ],
    "go": [
        {"pattern": r"\bfmt\.Print", "severity": "info", "category": "best_practice",
         "code": "PRINT", "message": "fmt.Print used for output",
         "suggestion": "Use a structured logger (log/slog) for production code."},
        {"pattern": r"=\s*_\s*\n", "severity": "warning", "category": "logic",
         "code": "UNUSED", "message": "Discarded error return value",
         "suggestion": "Handle errors properly instead of discarding with _."},
    ],
    "rust": [
        {"pattern": r"\bunwrap\(\)", "severity": "warning", "category": "best_practice",
         "code": "unwrap", "message": "unwrap() can panic on None/Err",
         "suggestion": "Use expect(), match, or ? operator for proper error handling."},
        {"pattern": r"\bpanic!\s*\(", "severity": "warning", "category": "best_practice",
         "code": "panic", "message": "Explicit panic in code",
         "suggestion": "Return Result<T, E> instead of panicking."},
        {"pattern": r"\bunsafe\s*\{", "severity": "warning", "category": "security",
         "code": "unsafe", "message": "Unsafe code block detected",
         "suggestion": "Minimize unsafe code and document safety invariants."},
    ],
    "ruby": [
        {"pattern": r"\beval\s*\(", "severity": "critical", "category": "security",
         "code": "eval", "message": "Use of eval() - potential code injection",
         "suggestion": "Avoid eval(). Use send() or public_send() for dynamic method calls."},
        {"pattern": r"\bputs\s+.*\+.*\+", "severity": "info", "category": "style",
         "code": "interpolation", "message": "String concatenation with +",
         "suggestion": "Use string interpolation: #{variable} instead of concatenation."},
    ],
    "php": [
        {"pattern": r"\beval\s*\(", "severity": "critical", "category": "security",
         "code": "eval", "message": "Use of eval() - potential code injection",
         "suggestion": "Avoid eval(). Use proper parsing functions instead."},
        {"pattern": r"\$_(GET|POST|REQUEST|COOKIE)\s*\[", "severity": "warning", "category": "security",
         "code": "superglobal", "message": "Direct use of superglobal input",
         "suggestion": "Sanitize and validate input from superglobals before use."},
        {"pattern": r"(password|secret)\s*=\s*['\"][^'\"]+['\"]", "severity": "critical", "category": "security",
         "code": "hardcoded", "message": "Hardcoded credential detected",
         "suggestion": "Use environment variables or a config file outside version control."},
    ],
    "shell": [
        {"pattern": r"\beval\s+", "severity": "critical", "category": "security",
         "code": "eval", "message": "Use of eval in shell script",
         "suggestion": "Avoid eval. Use proper variable handling instead."},
        {"pattern": r"\$\(.*\)", "severity": "info", "category": "best_practice",
         "code": "backtick", "message": "Command substitution syntax",
         "suggestion": "Use $(command) syntax instead of backticks for better readability."},
    ],
    "sql": [
        {"pattern": r"SELECT\s+\*", "severity": "warning", "category": "performance",
         "code": "select-star", "message": "SELECT * retrieves all columns",
         "suggestion": "Select only the columns you need for better performance."},
        {"pattern": r";\s*--", "severity": "info", "category": "security",
         "code": "sql-comment", "message": "SQL comment after semicolon",
         "suggestion": "Review for potential SQL injection vectors."},
    ],
    "html": [
        {"pattern": r"<script[^>]*>.*</script>", "severity": "info", "category": "best_practice",
         "code": "inline-script", "message": "Inline script detected",
         "suggestion": "Consider using external script files for better caching and CSP."},
        {"pattern": r"on(click|load|error|mouseover)\s*=", "severity": "warning", "category": "security",
         "code": "inline-handler", "message": "Inline event handler detected",
         "suggestion": "Use addEventListener() instead of inline event handlers."},
    ],
    "css": [
        {"pattern": r"!important", "severity": "warning", "category": "best_practice",
         "code": "important", "message": "Use of !important",
         "suggestion": "Avoid !important. Use more specific selectors instead."},
        {"pattern": r"\*{", "severity": "info", "category": "performance",
         "code": "universal-selector", "message": "Universal selector (*) used",
         "suggestion": "Avoid universal selectors for better performance."},
    ],
    "json": [
        {"pattern": r"',\s*\}", "severity": "error", "category": "syntax",
         "code": "trailing-comma", "message": "Trailing comma in JSON object",
         "suggestion": "Remove trailing commas (not valid in JSON)."},
    ],
    "yaml": [
        {"pattern": r"\t", "severity": "error", "category": "syntax",
         "code": "tab-indent", "message": "Tab character used for indentation",
         "suggestion": "YAML must use spaces for indentation, not tabs."},
    ],
}


def analyze_generic(code: str, language: str, file_path: str | None = None) -> AnalysisResult:
    issues: list[CodeIssue] = []
    suggestions: list[str] = []
    lines = code.split("\n")

    patterns = GENERIC_PATTERNS.get(language, [])
    for pat_info in patterns:
        for i, line in enumerate(lines, 1):
            stripped = line.strip()
            if stripped.startswith("//") or stripped.startswith("#") or stripped.startswith("--"):
                continue
            if re.search(pat_info["pattern"], stripped):
                severity_str = pat_info["severity"]
                severity_map = {
                    "critical": Severity.CRITICAL, "error": Severity.ERROR,
                    "warning": Severity.WARNING, "info": Severity.INFO,
                    "style": Severity.STYLE, "hint": Severity.HINT,
                }
                severity = severity_map.get(severity_str, Severity.WARNING)

                cat_map = {
                    "syntax": IssueCategory.SYNTAX, "runtime": IssueCategory.RUNTIME,
                    "logic": IssueCategory.LOGIC, "style": IssueCategory.STYLE,
                    "security": IssueCategory.SECURITY, "performance": IssueCategory.PERFORMANCE,
                    "best_practice": IssueCategory.BEST_PRACTICE,
                }
                category = cat_map.get(pat_info["category"], IssueCategory.BEST_PRACTICE)

                issues.append(CodeIssue(
                    id=str(uuid.uuid4())[:8],
                    line=i,
                    severity=severity,
                    category=category,
                    code=pat_info["code"],
                    message=pat_info["message"],
                    suggestion=pat_info["suggestion"],
                    fix_available=False,
                    source=f"{language}_analyzer",
                ))

    issues.extend(_check_common_patterns(lines, language))

    error_count = sum(1 for i in issues if i.severity in (Severity.CRITICAL, Severity.ERROR))
    warning_count = sum(1 for i in issues if i.severity == Severity.WARNING)
    info_count = sum(1 for i in issues if i.severity == Severity.INFO)
    style_score = max(0, 100 - (error_count * 15) - (warning_count * 8) - (info_count * 3))

    return AnalysisResult(
        language=language,
        file_path=file_path,
        issues=issues,
        total_issues=len(issues),
        error_count=error_count,
        warning_count=warning_count,
        info_count=info_count,
        style_score=style_score,
        complexity_score=0,
        suggestions=suggestions,
        analyzer_used=f"{language}_regex",
    )


def _check_common_patterns(lines: list[str], language: str) -> list[CodeIssue]:
    issues = []
    comment_prefixes = {
        "java": "//", "cpp": "//", "c": "//", "go": "//", "rust": "//",
        "ruby": "#", "php": "//", "shell": "#", "sql": "--",
        "html": "<!--", "css": "/*",
    }
    prefix = comment_prefixes.get(language, "//")

    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith(prefix):
            continue

        if len(line) > 120 and language not in ("html", "css", "yaml", "json"):
            issues.append(CodeIssue(
                id=str(uuid.uuid4())[:8],
                line=i,
                severity=Severity.STYLE,
                category=IssueCategory.STYLE,
                code="line-length",
                message=f"Line too long ({len(line)} > 120 characters)",
                suggestion="Break the line into shorter segments.",
                fix_available=False,
                source="common_check",
            ))

        if language in ("java", "cpp", "c", "go", "rust") and re.search(r"(password|secret|api[_-]?key)\s*=\s*\"[^\"]+\"", stripped, re.IGNORECASE):
            issues.append(CodeIssue(
                id=str(uuid.uuid4())[:8],
                line=i,
                severity=Severity.CRITICAL,
                category=IssueCategory.SECURITY,
                code="hardcoded-secret",
                message="Hardcoded credential detected",
                suggestion="Use environment variables or a secrets manager.",
                fix_available=False,
                source="common_check",
            ))

    return issues
