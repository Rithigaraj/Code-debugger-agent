from __future__ import annotations
import re
import uuid
from typing import Any

from ..schemas import AnalysisResult, CodeIssue, IssueCategory, Severity


def analyze_javascript(code: str, file_path: str | None = None) -> AnalysisResult:
    issues: list[CodeIssue] = []
    suggestions: list[str] = []
    lines = code.split("\n")
    complexity = 1

    syntax_err = _check_js_syntax(code, lines)
    if syntax_err:
        issues.append(syntax_err)

    issues.extend(_check_js_patterns(lines, code))
    issues.extend(_check_js_security(lines, code))
    issues.extend(_check_js_best_practices(lines, code))

    for line in lines:
        stripped = line.strip()
        if re.search(r"\bif\s*\(", stripped):
            complexity += 1
        if re.search(r"\bfor\s*\(", stripped):
            complexity += 1
        if re.search(r"\bwhile\s*\(", stripped):
            complexity += 1
        if re.search(r"\bcatch\s*\(", stripped):
            complexity += 1
        if re.search(r"\?\s*.*:", stripped) and not stripped.startswith("//"):
            complexity += 1

    error_count = sum(1 for i in issues if i.severity in (Severity.CRITICAL, Severity.ERROR))
    warning_count = sum(1 for i in issues if i.severity == Severity.WARNING)
    info_count = sum(1 for i in issues if i.severity == Severity.INFO)
    style_score = max(0, 100 - (error_count * 15) - (warning_count * 8) - (info_count * 3))

    return AnalysisResult(
        language="javascript" if not file_path or not file_path.endswith(".ts") else "typescript",
        file_path=file_path,
        issues=issues,
        total_issues=len(issues),
        error_count=error_count,
        warning_count=warning_count,
        info_count=info_count,
        style_score=style_score,
        complexity_score=complexity,
        suggestions=suggestions,
        analyzer_used="js_regex",
    )


def _check_js_syntax(code: str, lines: list[str]) -> CodeIssue | None:
    opens = code.count("{")
    closes = code.count("}")
    if opens != closes:
        return CodeIssue(
            id=str(uuid.uuid4())[:8],
            line=_find_mismatched_brace(lines),
            severity=Severity.CRITICAL,
            category=IssueCategory.SYNTAX,
            code="E001",
            message=f"Mismatched braces: {opens} opening vs {closes} closing",
            suggestion="Check for missing or extra braces.",
            fix_available=False,
            source="js_syntax",
        )
    paren_opens = code.count("(")
    paren_closes = code.count(")")
    if paren_opens != paren_closes:
        return CodeIssue(
            id=str(uuid.uuid4())[:8],
            line=_find_mismatched(lines, "(", ")"),
            severity=Severity.CRITICAL,
            category=IssueCategory.SYNTAX,
            code="E002",
            message=f"Mismatched parentheses: {paren_opens} opening vs {paren_closes} closing",
            suggestion="Check for missing or extra parentheses.",
            fix_available=False,
            source="js_syntax",
        )
    return None


def _check_js_patterns(lines: list[str], code: str) -> list[CodeIssue]:
    issues = []
    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith("//") or stripped.startswith("/*"):
            continue

        if re.search(r"==(?!=)", stripped) and "===" not in stripped:
            issues.append(CodeIssue(
                id=str(uuid.uuid4())[:8],
                line=i,
                severity=Severity.WARNING,
                category=IssueCategory.LOGIC,
                code="eqeqeq",
                message="Use strict equality (===) instead of loose equality (==)",
                suggestion="Replace == with === for type-safe comparisons.",
                fix_available=True,
                fix_diff=re.sub(r"(?<!=)==(?!=)", "===", stripped),
                source="js_pattern",
            ))

        if re.search(r"!=\s*(?!null|undefined|false|true|\")", stripped) and "!==" not in stripped:
            issues.append(CodeIssue(
                id=str(uuid.uuid4())[:8],
                line=i,
                severity=Severity.WARNING,
                category=IssueCategory.LOGIC,
                code="eqeqeq",
                message="Use strict inequality (!==) instead of loose inequality (!=)",
                suggestion="Replace !== with !=== for type-safe comparisons.",
                fix_available=True,
                source="js_pattern",
            ))

        if re.search(r"\bvar\s+", stripped):
            issues.append(CodeIssue(
                id=str(uuid.uuid4())[:8],
                line=i,
                severity=Severity.WARNING,
                category=IssueCategory.BEST_PRACTICE,
                code="no-var",
                message="'var' used instead of 'let' or 'const'",
                suggestion="Use 'const' for values that don't change, 'let' for those that do.",
                fix_available=True,
                fix_diff=stripped.replace("var ", "const ", 1) if stripped.startswith("var ") else stripped,
                source="js_pattern",
            ))

        if re.search(r"console\.(log|debug|info|warn|error)\(", stripped):
            if "test" not in code.lower() and "debug" not in code.lower():
                issues.append(CodeIssue(
                    id=str(uuid.uuid4())[:8],
                    line=i,
                    severity=Severity.INFO,
                    category=IssueCategory.BEST_PRACTICE,
                    code="no-console",
                    message="Console statement left in code",
                    suggestion="Remove console statements before production, or use a logging library.",
                    fix_available=False,
                    source="js_pattern",
                ))

        if re.search(r"new\s+Promise\s*\(\s*(function|\()\s*\(?\s*(resolve|reject)", stripped):
            issues.append(CodeIssue(
                id=str(uuid.uuid4())[:8],
                line=i,
                severity=Severity.INFO,
                category=IssueCategory.BEST_PRACTICE,
                code="prefer-await",
                message="Consider using async/await instead of raw Promise constructors",
                suggestion="Refactor to use async/await for cleaner asynchronous code.",
                fix_available=False,
                source="js_pattern",
            ))

        if "\t" in line and " " in line[:len(line) - len(line.lstrip())]:
            issues.append(CodeIssue(
                id=str(uuid.uuid4())[:8],
                line=i,
                severity=Severity.STYLE,
                category=IssueCategory.STYLE,
                code="indent",
                message="Mixed tabs and spaces for indentation",
                suggestion="Use consistent indentation (2 or 4 spaces).",
                fix_available=True,
                source="js_pattern",
            ))

        if len(line) > 120:
            issues.append(CodeIssue(
                id=str(uuid.uuid4())[:8],
                line=i,
                severity=Severity.STYLE,
                category=IssueCategory.STYLE,
                code="max-len",
                message=f"Line too long ({len(line)} > 120 characters)",
                suggestion="Break the line into shorter segments.",
                fix_available=False,
                source="js_pattern",
            ))

        if re.search(r"==\s*undefined", stripped):
            issues.append(CodeIssue(
                id=str(uuid.uuid4())[:8],
                line=i,
                severity=Severity.WARNING,
                category=IssueCategory.BEST_PRACTICE,
                code="no-undefined-comparison",
                message="Comparing with undefined using ==",
                suggestion="Use '=== undefined' or 'typeof x === \"undefined\"'.",
                fix_available=True,
                source="js_pattern",
            ))

    return issues


def _check_js_security(lines: list[str], code: str) -> list[CodeIssue]:
    issues = []
    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if re.search(r"\beval\s*\(", stripped):
            issues.append(CodeIssue(
                id=str(uuid.uuid4())[:8],
                line=i,
                severity=Severity.CRITICAL,
                category=IssueCategory.SECURITY,
                code="no-eval",
                message="Use of eval() detected - potential code injection",
                suggestion="Avoid eval(). Use JSON.parse() for data or Function constructor with caution.",
                fix_available=False,
                source="js_security",
            ))

        if re.search(r"\binnerHTML\s*=", stripped):
            issues.append(CodeIssue(
                id=str(uuid.uuid4())[:8],
                line=i,
                severity=Severity.CRITICAL,
                category=IssueCategory.SECURITY,
                code="no-inner-html",
                message="Direct innerHTML assignment - potential XSS vulnerability",
                suggestion="Use textContent, or sanitize input before setting innerHTML.",
                fix_available=False,
                source="js_security",
            ))

        if re.search(r"document\.write\s*\(", stripped):
            issues.append(CodeIssue(
                id=str(uuid.uuid4())[:8],
                line=i,
                severity=Severity.WARNING,
                category=IssueCategory.SECURITY,
                code="no-document-write",
                message="document.write() is unsafe and outdated",
                suggestion="Use DOM manipulation methods like appendChild or insertAdjacentHTML.",
                fix_available=False,
                source="js_security",
            ))

        if re.search(r"(password|secret|api[_-]?key)\s*[:=]\s*[\"'][^\"']+[\"']", stripped, re.IGNORECASE):
            issues.append(CodeIssue(
                id=str(uuid.uuid4())[:8],
                line=i,
                severity=Severity.CRITICAL,
                category=IssueCategory.SECURITY,
                code="no-hardcoded-secrets",
                message="Hardcoded secret/password detected",
                suggestion="Use environment variables or a secrets manager.",
                fix_available=False,
                source="js_security",
            ))

    return issues


def _check_js_best_practices(lines: list[str], code: str) -> list[CodeIssue]:
    issues = []
    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if re.search(r"\.then\s*\(", stripped) and ".catch(" not in code:
            issues.append(CodeIssue(
                id=str(uuid.uuid4())[:8],
                line=i,
                severity=Severity.WARNING,
                category=IssueCategory.BEST_PRACTICE,
                code="no-unhandled-promise",
                message="Promise chain without .catch() handler",
                suggestion="Add .catch() to handle promise rejections, or use try/catch with async/await.",
                fix_available=False,
                source="js_practice",
            ))
    return issues


def _find_mismatched_brace(lines: list[str]) -> int:
    depth = 0
    for i, line in enumerate(lines, 1):
        depth += line.count("{") - line.count("}")
        if depth < 0:
            return i
    return len(lines)


def _find_mismatched(lines: list[str], open_ch: str, close_ch: str) -> int:
    depth = 0
    for i, line in enumerate(lines, 1):
        depth += line.count(open_ch) - line.count(close_ch)
        if depth < 0:
            return i
    return len(lines)
