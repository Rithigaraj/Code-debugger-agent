from __future__ import annotations
import re
from pathlib import Path

from ..config import SUPPORTED_LANGUAGES


EXTENSION_MAP: dict[str, str] = {}
for lang, info in SUPPORTED_LANGUAGES.items():
    for ext in info["extensions"]:
        EXTENSION_MAP[ext] = lang

LANGUAGE_PATTERNS: dict[str, list[str]] = {
    "python": [
        r"\bdef\s+\w+\s*\(",
        r"\bimport\s+\w+",
        r"\bfrom\s+\w+\s+import\b",
        r"\bclass\s+\w+\s*[\(:]",
        r"\bif\s+__name__\s*==",
        r"\bprint\s*\(",
        r"\belif\b",
        r"\bself\.\w+",
        r":\s*#",
        r"->\s*\w+",
    ],
    "javascript": [
        r"\bfunction\s+\w+\s*\(",
        r"\bconst\s+\w+\s*=",
        r"\blet\s+\w+\s*=",
        r"\bvar\s+\w+\s*=",
        r"\bconsole\.\w+\(",
        r"\brequire\s*\(",
        r"\bmodule\.exports\b",
        r"=>\s*\{",
        r"\basync\s+function\b",
        r"\bawait\s+",
    ],
    "typescript": [
        r":\s*(string|number|boolean|void|null|undefined|any)\b",
        r"\binterface\s+\w+",
        r"\benum\s+\w+",
        r"\btype\s+\w+\s*=",
        r"<\w+>",
        r"\bas\s+\w+",
        r"\breadonly\s+",
        r"\bkeyof\b",
        r"\bimplements\b",
        r"!\s*[;,\)]",
    ],
    "java": [
        r"\bpublic\s+(class|static|void|int|String)\b",
        r"\bprivate\s+(class|static|void|int|String)\b",
        r"\bSystem\.out\.print",
        r"\bimport\s+java\.",
        r"\bclass\s+\w+\s+extends\b",
        r"\bclass\s+\w+\s+implements\b",
        r"\bnew\s+\w+\(",
        r"\bnull\b",
        r"@Override",
        r"\bfinal\s+",
    ],
    "cpp": [
        r"#include\s*[<\"]",
        r"\bstd::\w+",
        r"\bcout\s*<<",
        r"\bcin\s*>>",
        r"\btemplate\s*<",
        r"\bclass\s+\w+\s*\{",
        r"\bnullptr\b",
        r"\bvirtual\s+",
        r"\bnamespace\s+\w+",
        r"\bint\s+main\s*\(",
    ],
    "c": [
        r"#include\s*[<\"]",
        r"\bprintf\s*\(",
        r"\bscanf\s*\(",
        r"\bmalloc\s*\(",
        r"\bfree\s*\(",
        r"\bstruct\s+\w+\s*\{",
        r"\bint\s+main\s*\(",
        r"\bchar\s*\*",
        r"\bvoid\s*\*",
        r"\bsizeof\s*\(",
    ],
    "go": [
        r"\bfunc\s+\w+\s*\(",
        r"\bpackage\s+\w+",
        r"\bimport\s*\(",
        r":=\s*",
        r"\bfmt\.\w+",
        r"\bgoroutine\b",
        r"\bchan\s+",
        r"\binterface\s*\{",
        r"\bdefer\s+",
        r"\bgo\s+func\b",
    ],
    "rust": [
        r"\bfn\s+\w+\s*\(",
        r"\blet\s+mut\s+",
        r"\bimpl\s+\w+",
        r"\bpub\s+",
        r"\bmatch\s+\w+\s*\{",
        r"\bSome\s*\(",
        r"\bNone\b",
        r"\bResult\s*<",
        r"\bOption\s*<",
        r"\bprintln!\s*\(",
    ],
    "ruby": [
        r"\bdef\s+\w+",
        r"\bend\b",
        r"\bclass\s+\w+\s*<",
        r"\bmodule\s+\w+",
        r"\bputs\s+",
        r"\brequire\s+['\"]",
        r"\battr_accessor\b",
        r"\bdo\s*\|",
        r"\b\.each\s+do\b",
        r"\b\.map\s*\{",
    ],
    "php": [
        r"<\?php",
        r"\$\w+\s*=",
        r"\bfunction\s+\w+\s*\(",
        r"\becho\s+",
        r"\barray\s*\(",
        r"\bclass\s+\w+\s+extends\b",
        r"\bpublic\s+function\b",
        r"\bprivate\s+function\b",
        r"\b->\w+\(",
        r"\bnull\b",
    ],
    "sql": [
        r"\bSELECT\s+",
        r"\bFROM\s+",
        r"\bWHERE\s+",
        r"\bINSERT\s+INTO\b",
        r"\bCREATE\s+TABLE\b",
        r"\bUPDATE\s+\w+\s+SET\b",
        r"\bDELETE\s+FROM\b",
        r"\bJOIN\s+",
        r"\bGROUP\s+BY\b",
        r"\bORDER\s+BY\b",
    ],
    "html": [
        r"<(!DOCTYPE|html|head|body|div|span|p|a|img|script|style|table|form|input)\b",
        r"</\w+>",
        r"<!DOCTYPE\s+html>",
        r"<meta\s+",
        r"<link\s+",
        r"class=\"[^\"]*\"",
        r"id=\"[^\"]*\"",
        r"<title>",
        r"<section\b",
        r"<article\b",
    ],
    "css": [
        r"\bcolor\s*:",
        r"\bbackground\s*:",
        r"\bmargin\s*:",
        r"\bpadding\s*:",
        r"\bfont-size\s*:",
        r"\bborder\s*:",
        r"@\w+\s*\{",
        r"\.[a-zA-Z]\w*\s*\{",
        r"#[a-zA-Z]\w*\s*\{",
        r"\bdisplay\s*:",
    ],
    "go": [
        r"\bfunc\s+\w+\s*\(",
        r"\bpackage\s+\w+",
        r"\bimport\s*\(",
        r":=\s*",
        r"\bfmt\.\w+",
    ],
    "shell": [
        r"#!/bin/(ba)?sh",
        r"\becho\s+",
        r"\bif\s*\[",
        r"\bthen\b",
        r"\bfi\b",
        r"\bfor\s+\w+\s+in\b",
        r"\bdo\b",
        r"\bdone\b",
        r"\$\{?\w+\}?",
        r"\bexit\s+\d+",
    ],
}


def detect_from_extension(file_path: str) -> str | None:
    ext = Path(file_path).suffix.lower()
    return EXTENSION_MAP.get(ext)


def detect_from_content(code: str) -> str:
    scores: dict[str, int] = {}
    for lang, patterns in LANGUAGE_PATTERNS.items():
        score = 0
        for pattern in patterns:
            matches = re.findall(pattern, code)
            score += len(matches)
        if score > 0:
            scores[lang] = score
    if not scores:
        return "unknown"
    return max(scores, key=scores.get)


def detect_language(code: str, file_name: str | None = None) -> str:
    if file_name:
        lang = detect_from_extension(file_name)
        if lang:
            return lang
    return detect_from_content(code)
