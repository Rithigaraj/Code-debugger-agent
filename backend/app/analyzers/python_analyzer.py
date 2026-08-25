from __future__ import annotations
import ast
import math
import re
import textwrap
import uuid
from typing import Any

from ..schemas import AnalysisResult, CodeIssue, IssueCategory, Severity


def _indent_level(line: str) -> int:
    return len(line) - len(line.lstrip())


def analyze_python(code: str, file_path: str | None = None) -> AnalysisResult:
    issues: list[CodeIssue] = []
    suggestions: list[str] = []
    lines = code.split("\n")
    complexity = 1

    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        issues.append(CodeIssue(
            id=str(uuid.uuid4())[:8],
            line=e.lineno or 1,
            column=e.offset or 0,
            severity=Severity.CRITICAL,
            category=IssueCategory.SYNTAX,
            code="E999",
            message=f"SyntaxError: {e.msg}",
            suggestion="Fix the syntax error at this location.",
            fix_available=False,
            source="python_ast",
        ))
        return AnalysisResult(
            language="python",
            file_path=file_path,
            issues=issues,
            total_issues=len(issues),
            error_count=1,
            complexity_score=0,
            analyzer_used="python_ast",
        )

    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            if not any(isinstance(d, ast.Name) and d.id == "_" for d in node.decorator_list if isinstance(d, ast.Name)):
                if node.name.startswith("__") and node.name.endswith("__"):
                    pass
                elif not node.name.startswith("_"):
                    if not ast.get_docstring(node):
                        issues.append(CodeIssue(
                            id=str(uuid.uuid4())[:8],
                            line=node.lineno,
                            column=node.col_offset,
                            severity=Severity.INFO,
                            category=IssueCategory.BEST_PRACTICE,
                            code="D100",
                            message=f"Function '{node.name}' is missing a docstring",
                            suggestion=f"Add a docstring: def {node.name}(...):\n    \"\"\"Describe what this function does.\"\"\"",
                            fix_available=True,
                            source="python_ast",
                        ))

        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            args = node.args
            total_args = len(args.args) + len(args.posonlyargs) + len(args.kwonlyargs)
            if total_args > 5:
                issues.append(CodeIssue(
                    id=str(uuid.uuid4())[:8],
                    line=node.lineno,
                    column=node.col_offset,
                    severity=Severity.WARNING,
                    category=IssueCategory.BEST_PRACTICE,
                    code="R0913",
                    message=f"Function '{node.name}' has {total_args} arguments (max recommended: 5)",
                    suggestion="Consider using a dataclass, NamedTuple, or dict to group related parameters.",
                    fix_available=False,
                    source="python_ast",
                ))

        if isinstance(node, (ast.If, ast.For, ast.While, ast.With, ast.Try, ast.ExceptHandler)):
            complexity += 1

        if isinstance(node, ast.BoolOp):
            if len(node.values) > 2:
                issues.append(CodeIssue(
                    id=str(uuid.uuid4())[:8],
                    line=node.lineno,
                    column=node.col_offset,
                    severity=Severity.INFO,
                    category=IssueCategory.LOGIC,
                    code="C0916",
                    message=f"Complex boolean expression with {len(node.values)} values",
                    suggestion="Consider breaking into intermediate variables for readability.",
                    fix_available=False,
                    source="python_ast",
                ))

        if isinstance(node, ast.Try):
            for handler in node.handlers:
                if handler.type is None:
                    issues.append(CodeIssue(
                        id=str(uuid.uuid4())[:8],
                        line=handler.lineno,
                        column=handler.col_offset,
                        severity=Severity.WARNING,
                        category=IssueCategory.SECURITY,
                        code="W0702",
                        message="Bare 'except:' clause catches all exceptions including SystemExit and KeyboardInterrupt",
                        suggestion="Use 'except Exception:' or catch specific exceptions.",
                        fix_available=True,
                        fix_diff=f"except Exception:",
                        source="python_ast",
                    ))

        if isinstance(node, ast.ImportFrom):
            if node.module and node.names:
                for alias in node.names:
                    if alias.name == "*":
                        issues.append(CodeIssue(
                            id=str(uuid.uuid4())[:8],
                            line=node.lineno,
                            column=node.col_offset,
                            severity=Severity.WARNING,
                            category=IssueCategory.IMPORT,
                            code="W0401",
                            message=f"Wildcard import from '{node.module}'",
                            suggestion=f"Import specific names: from {node.module} import name1, name2",
                            fix_available=False,
                            source="python_ast",
                        ))

        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            if node.id in ("l", "I", "O", "l"):
                issues.append(CodeIssue(
                    id=str(uuid.uuid4())[:8],
                    line=node.lineno,
                    column=node.col_offset,
                    severity=Severity.STYLE,
                    category=IssueCategory.STYLE,
                    code="C0103",
                    message=f"Variable name '{node.id}' is too short or ambiguous",
                    suggestion=f"Use a more descriptive name instead of '{node.id}'.",
                    fix_available=False,
                    source="python_ast",
                ))

    line_issues = _check_line_patterns(lines, "python")
    issues.extend(line_issues)

    if re.search(r"\beval\s*\(", code):
        issues.append(CodeIssue(
            id=str(uuid.uuid4())[:8],
            line=_find_line(lines, r"\beval\s*\("),
            severity=Severity.CRITICAL,
            category=IssueCategory.SECURITY,
            code="S307",
            message="Use of 'eval()' detected - potential code injection vulnerability",
            suggestion="Replace eval() with ast.literal_eval() for data parsing, or use a safe alternative.",
            fix_available=True,
            source="python_ast",
        ))

    if re.search(r"\bexec\s*\(", code):
        issues.append(CodeIssue(
            id=str(uuid.uuid4())[:8],
            line=_find_line(lines, r"\bexec\s*\("),
            severity=Severity.CRITICAL,
            category=IssueCategory.SECURITY,
            code="S102",
            message="Use of 'exec()' detected - potential code execution vulnerability",
            suggestion="Avoid exec(). If dynamic execution is needed, consider safer alternatives.",
            fix_available=False,
            source="python_ast",
        ))

    if re.search(r"password\s*=\s*[\"'][^\"']+[\"']", code, re.IGNORECASE):
        issues.append(CodeIssue(
            id=str(uuid.uuid4())[:8],
            line=_find_line(lines, r"password\s*=\s*[\"'][^\"']+[\"']"),
            severity=Severity.CRITICAL,
            category=IssueCategory.SECURITY,
            code="S105",
            message="Hardcoded password detected",
            suggestion="Use environment variables or a secrets manager instead of hardcoding passwords.",
            fix_available=False,
            source="python_ast",
        ))

    if re.search(r"\bopen\s*\([^)]*['\"]w['\"]", code):
        issues.append(CodeIssue(
            id=str(uuid.uuid4())[:8],
            line=_find_line(lines, r"\bopen\s*\([^)]*['\"]w['\"]"),
            severity=Severity.INFO,
            category=IssueCategory.BEST_PRACTICE,
            code="W1514",
            message="File opened without explicit encoding specified",
            suggestion="Use open(..., encoding='utf-8') for consistent behavior across platforms.",
            fix_available=True,
            source="python_ast",
        ))

    error_count = sum(1 for i in issues if i.severity in (Severity.CRITICAL, Severity.ERROR))
    warning_count = sum(1 for i in issues if i.severity == Severity.WARNING)
    info_count = sum(1 for i in issues if i.severity == Severity.INFO)
    style_score = max(0, 100 - (error_count * 15) - (warning_count * 8) - (info_count * 3))

    if len(code.split("\n")) > 500:
        suggestions.append("Consider splitting this file into smaller modules for better maintainability.")
    if complexity > 15:
        suggestions.append(f"Cyclomatic complexity is {complexity}. Consider refactoring complex functions.")

    return AnalysisResult(
        language="python",
        file_path=file_path,
        issues=issues,
        total_issues=len(issues),
        error_count=error_count,
        warning_count=warning_count,
        info_count=info_count,
        style_score=style_score,
        complexity_score=complexity,
        suggestions=suggestions,
        analyzer_used="python_ast",
    )


def _check_line_patterns(lines: list[str], language: str) -> list[CodeIssue]:
    issues = []
    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if len(line) > 120:
            issues.append(CodeIssue(
                id=str(uuid.uuid4())[:8],
                line=i,
                severity=Severity.STYLE,
                category=IssueCategory.STYLE,
                code="E501",
                message=f"Line too long ({len(line)} > 120 characters)",
                suggestion="Break the line into shorter segments or use intermediate variables.",
                fix_available=False,
                source="line_check",
            ))
        if line.endswith(" ") or line.endswith("\t"):
            issues.append(CodeIssue(
                id=str(uuid.uuid4())[:8],
                line=i,
                column=len(line.rstrip()),
                severity=Severity.STYLE,
                category=IssueCategory.STYLE,
                code="W291",
                message="Trailing whitespace",
                suggestion="Remove trailing whitespace.",
                fix_available=True,
                source="line_check",
            ))
        if "\t" in line and " " in line[:len(line) - len(line.lstrip())]:
            issues.append(CodeIssue(
                id=str(uuid.uuid4())[:8],
                line=i,
                severity=Severity.STYLE,
                category=IssueCategory.STYLE,
                code="W191",
                message="Mixed tabs and spaces for indentation",
                suggestion="Use consistent indentation (spaces recommended).",
                fix_available=True,
                source="line_check",
            ))
    return issues


def _find_line(lines: list[str], pattern: str) -> int:
    for i, line in enumerate(lines, 1):
        if re.search(pattern, line):
            return i
    return 1
