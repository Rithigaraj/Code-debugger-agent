from __future__ import annotations
import time
import uuid
from typing import Any

from ..schemas import AnalysisResult, CodeIssue, IssueCategory, Severity
from ..languages.detect import detect_language
from .python_analyzer import analyze_python
from .js_analyzer import analyze_javascript
from .generic_analyzer import analyze_generic


ANALYZER_MAP = {
    "python": lambda code, fp: analyze_python(code, fp),
    "javascript": lambda code, fp: analyze_javascript(code, fp),
    "typescript": lambda code, fp: analyze_javascript(code, fp),
    "java": lambda code, fp: analyze_generic(code, "java", fp),
    "cpp": lambda code, fp: analyze_generic(code, "cpp", fp),
    "c": lambda code, fp: analyze_generic(code, "c", fp),
    "go": lambda code, fp: analyze_generic(code, "go", fp),
    "rust": lambda code, fp: analyze_generic(code, "rust", fp),
    "ruby": lambda code, fp: analyze_generic(code, "ruby", fp),
    "php": lambda code, fp: analyze_generic(code, "php", fp),
    "shell": lambda code, fp: analyze_generic(code, "shell", fp),
    "sql": lambda code, fp: analyze_generic(code, "sql", fp),
    "html": lambda code, fp: analyze_generic(code, "html", fp),
    "css": lambda code, fp: analyze_generic(code, "css", fp),
    "json": lambda code, fp: analyze_generic(code, "json", fp),
    "yaml": lambda code, fp: analyze_generic(code, "yaml", fp),
}


def debug_code(
    code: str,
    language: str = "auto",
    file_path: str | None = None,
) -> AnalysisResult:
    start = time.time()

    if language == "auto" or language not in ANALYZER_MAP:
        detected = detect_language(code, file_path)
        if detected in ANALYZER_MAP:
            language = detected
        else:
            return AnalysisResult(
                language=detected,
                file_path=file_path,
                issues=[],
                total_issues=0,
                suggestions=[f"Language '{detected}' has a basic analyzer. More patterns may be added."],
                analyzer_used="fallback",
            )

    analyzer = ANALYZER_MAP.get(language)
    if analyzer is None:
        return AnalysisResult(
            language=language,
            file_path=file_path,
            issues=[],
            total_issues=0,
            suggestions=[f"No analyzer available for '{language}'."],
            analyzer_used="none",
        )

    result = analyzer(code, file_path)
    result.execution_time_ms = round((time.time() - start) * 1000, 2)
    return result


def generate_fix_suggestions(result: AnalysisResult, code: str) -> list[dict[str, Any]]:
    fixes = []
    lines = code.split("\n")

    for issue in result.issues:
        if issue.fix_available and issue.fix_diff:
            fixes.append({
                "issue_id": issue.id,
                "line": issue.line,
                "message": issue.message,
                "diff": issue.fix_diff,
                "severity": issue.severity.value,
            })
            continue

        fix = _suggest_fix(issue, lines)
        if fix:
            fixes.append({
                "issue_id": issue.id,
                "line": issue.line,
                "message": issue.message,
                "diff": fix,
                "severity": issue.severity.value,
            })

    return fixes


def _suggest_fix(issue: CodeIssue, lines: list[str]) -> str | None:
    if issue.line < 1 or issue.line > len(lines):
        return None

    line = lines[issue.line - 1]

    if issue.code == "W291":
        return line.rstrip()

    if issue.code in ("no-var",):
        if "var " in line:
            return line.replace("var ", "const ", 1)

    if issue.code == "eqeqeq" and issue.fix_diff:
        return issue.fix_diff

    if issue.category == IssueCategory.SYNTAX and issue.severity == Severity.CRITICAL:
        return None

    return None


def summarize_results(results: list[AnalysisResult]) -> dict[str, Any]:
    total_issues = sum(r.total_issues for r in results)
    total_errors = sum(r.error_count for r in results)
    total_warnings = sum(r.warning_count for r in results)
    avg_style = sum(r.style_score for r in results) / max(len(results), 1)
    languages_found = list(set(r.language for r in results))

    return {
        "total_files": len(results),
        "total_issues": total_issues,
        "total_errors": total_errors,
        "total_warnings": total_warnings,
        "avg_style_score": round(avg_style, 1),
        "languages_found": languages_found,
        "health": "healthy" if total_errors == 0 else "needs_attention" if total_errors < 5 else "critical",
    }
