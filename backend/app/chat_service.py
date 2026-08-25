from __future__ import annotations
import json
import re
import uuid
from datetime import datetime
from typing import Any

from .schemas import (
    AnalysisResult, ChatMessage, ChatRequest, ChatResponse,
    DebugSession, Severity, IssueCategory, CodeIssue,
)
from .analyzers.engine import debug_code, generate_fix_suggestions
from .languages.detect import detect_language
from .config import SESSIONS_DIR

_sessions: dict[str, DebugSession] = {}


def get_or_create_session(session_id: str | None = None) -> DebugSession:
    if session_id and session_id in _sessions:
        return _sessions[session_id]
    sid = session_id or str(uuid.uuid4())[:12]
    session = DebugSession(session_id=sid)
    _sessions[sid] = session
    return session


def process_chat_message(request: ChatRequest) -> ChatResponse:
    session = get_or_create_session(request.session_id)

    user_msg = ChatMessage(
        role="user",
        content=request.message,
        timestamp=datetime.utcnow(),
    )
    session.messages.append(user_msg)

    code = request.code or session.current_code
    language = request.language if request.language != "auto" else session.language or "auto"
    file_name = request.file_name or session.file_name

    analysis = None
    suggested_fixes = []
    detected_lang = None

    if code:
        session.current_code = code
        if language == "auto":
            detected_lang = detect_language(code, file_name)
            session.current_language = detected_lang
        else:
            detected_lang = language
            session.current_language = language
        if file_name:
            session.file_name = file_name

        analysis = debug_code(code, detected_lang, file_name)
        session.analysis_history.append(analysis)
        suggested_fixes = generate_fix_suggestions(analysis, code)

    reply = _generate_response(request.message, code, analysis, suggested_fixes, session)

    assistant_msg = ChatMessage(
        role="assistant",
        content=reply,
        timestamp=datetime.utcnow(),
        metadata={
            "language": detected_lang,
            "issues_found": analysis.total_issues if analysis else 0,
        },
    )
    session.messages.append(assistant_msg)

    return ChatResponse(
        session_id=session.session_id,
        reply=reply,
        analysis=analysis,
        suggested_fixes=suggested_fixes,
        language_detected=detected_lang,
    )


def _generate_response(
    message: str,
    code: str | None,
    analysis: AnalysisResult | None,
    fixes: list[dict[str, Any]],
    session: DebugSession,
) -> str:
    msg_lower = message.lower().strip()

    if not code and not analysis:
        if any(w in msg_lower for w in ["hello", "hi", "hey", "start"]):
            return (
                "Welcome to CodeDebug Agent! I can analyze and debug code in **17+ languages**.\n\n"
                "Here's what I can do:\n"
                "- Detect bugs, syntax errors, and logic issues\n"
                "- Find security vulnerabilities and bad practices\n"
                "- Suggest fixes with ready-to-apply diffs\n"
                "- Analyze code complexity and style\n\n"
                "**To get started**, paste your code or upload a file, and I'll analyze it automatically."
            )
        return (
            "I'm ready to debug your code! Paste some code or upload a file, "
            "and I'll identify issues and suggest fixes.\n\n"
            "Supported: Python, JavaScript, TypeScript, Java, C/C++, Go, Rust, "
            "Ruby, PHP, Shell, SQL, HTML, CSS, JSON, YAML."
        )

    if not analysis:
        return "Please provide code to analyze. You can paste code directly or upload a file."

    lang_display = analysis.language.upper()
    total = analysis.total_issues
    errors = analysis.error_count
    warnings = analysis.warning_count
    style = analysis.style_score

    severity_breakdown = {}
    for issue in analysis.issues:
        sev = issue.severity.value
        severity_breakdown[sev] = severity_breakdown.get(sev, 0) + 1

    category_breakdown = {}
    for issue in analysis.issues:
        cat = issue.category.value
        category_breakdown[cat] = category_breakdown.get(cat, 0) + 1

    if total == 0:
        health_emoji = "clean" if style >= 90 else "mostly clean"
        response = (
            f"## {lang_display} Analysis Complete\n\n"
            f"**Status:** {health_emoji.upper()} | "
            f"Style Score: **{style:.0f}/100**\n\n"
            f"No issues detected! Your code looks good. "
            f"Here are some optional improvements:\n"
        )
        for suggestion in analysis.suggestions[:3]:
            response += f"- {suggestion}\n"
        if not analysis.suggestions:
            response += "- Code passes all checks. Keep it up!\n"
        return response

    if errors > 0:
        urgency = "CRITICAL" if any(i.severity == Severity.CRITICAL for i in analysis.issues) else "ERRORS"
        response = (
            f"## {lang_display} Analysis: {urgency} FOUND\n\n"
            f"| Metric | Value |\n|---|---|\n"
            f"| Total Issues | **{total}** |\n"
            f"| Errors | {errors} |\n"
            f"| Warnings | {warnings} |\n"
            f"| Style Score | {style:.0f}/100 |\n"
            f"| Analysis Time | {analysis.execution_time_ms:.1f}ms |\n\n"
        )
    else:
        response = (
            f"## {lang_display} Analysis Complete\n\n"
            f"| Metric | Value |\n|---|---|\n"
            f"| Total Issues | **{total}** |\n"
            f"| Warnings | {warnings} |\n"
            f"| Info | {analysis.info_count} |\n"
            f"| Style Score | {style:.0f}/100 |\n"
            f"| Analysis Time | {analysis.execution_time_ms:.1f}ms |\n\n"
        )

    if severity_breakdown:
        response += "**Issues by Severity:** "
        parts = [f"{sev}: {count}" for sev, count in sorted(severity_breakdown.items())]
        response += " | ".join(parts) + "\n\n"

    critical_issues = [i for i in analysis.issues if i.severity in (Severity.CRITICAL, Severity.ERROR)]
    warning_issues = [i for i in analysis.issues if i.severity == Severity.WARNING]

    if critical_issues:
        response += "### Critical Issues\n\n"
        for issue in critical_issues[:5]:
            response += (
                f"- **Line {issue.line}** `{issue.code}`: {issue.message}\n"
                f"  Suggestion: {issue.suggestion}\n\n"
            )

    if warning_issues:
        response += "### Warnings\n\n"
        for issue in warning_issues[:5]:
            response += (
                f"- **Line {issue.line}** `{issue.code}`: {issue.message}\n"
                f"  Suggestion: {issue.suggestion}\n\n"
            )

    remaining = [i for i in analysis.issues if i.severity not in (Severity.CRITICAL, Severity.ERROR, Severity.WARNING)]
    if remaining:
        response += f"### Other Issues ({len(remaining)} total)\n\n"
        for issue in remaining[:3]:
            response += f"- **Line {issue.line}** [{issue.severity.value}] {issue.message}\n"
        if len(remaining) > 3:
            response += f"- ...and {len(remaining) - 3} more\n"
        response += "\n"

    if fixes:
        response += f"### Suggested Fixes ({len(fixes)} available)\n\n"
        for fix in fixes[:3]:
            response += (
                f"**Line {fix['line']}** - {fix['message']}\n"
                f"```\n{fix['diff']}\n```\n\n"
            )

    if analysis.suggestions:
        response += "### Recommendations\n\n"
        for s in analysis.suggestions[:3]:
            response += f"- {s}\n"

    return response
