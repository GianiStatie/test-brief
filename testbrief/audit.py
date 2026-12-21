"""Portable test-smell checks for GDScript and Python test trees.

These are the rules that do not need a language server or engine. They flag
patterns that hide failures, slow the suite or pin dead work, and leave the
judgement calls to the method and packs.
"""
from __future__ import annotations

import ast
import fnmatch
import re
from pathlib import Path

from .project import Project

SKIP_DIRS = {
    "addons", ".godot", ".git", "__pycache__", "node_modules", ".venv", "venv",
    ".pytest_cache", ".mypy_cache", ".ruff_cache",
}
RULE_MESSAGES = {
    "legacy-run-wrapper": "boolean run() wrapper hides the failing assertion; rewrite as individual test functions",
    "boolean-wrapper-assertion": "assert_bool(run()).is_true() hides the failure message; use real assertions",
    "permanent-skip": "permanent skip; name the reason and tracked work, or move it to an opt-in tool",
    "time-wait": "real-time wait in a test; use frames, a scene runner time factor or a fake clock",
    "missing-assertion": "test has no assertion; an empty test passes without checking behavior",
    "duplicate-test-name": "duplicate test name in the same scope; one of them will be hard to find or run",
    "conditional-assertion": "assertion inside conditional logic; split the branch into a parameterized case",
    "broad-exception": "broad exception catch in a test; catch the expected type or let it fail",
}

GD_FUNC_RE = re.compile(r"^func\s+([A-Za-z_]\w*)\s*\(")
GD_TEST_RE = re.compile(r"^func\s+(test_[A-Za-z_]\w*)\s*\(")
GD_ASSERT_RE = re.compile(r"\b(?:assert_\w+|assert_that|fail)\s*\(")
GD_LEGACY_RUN_RE = re.compile(r"^func\s+run\s*\(\s*\)\s*->\s*bool\b")
GD_WRAPPER_ASSERT_RE = re.compile(r"assert_bool\s*\(\s*(?:await\s+)?run\s*\(\s*\)\s*\)\s*\.is_true\s*\(")
GD_SKIP_RE = re.compile(r"\bdo_skip\s*:?=\s*true\b")
GD_TIME_WAIT_RE = re.compile(r"\b(?:create_timer|OS\.delay)\s*\(")


def _finding(rel: str, line: int, rule: str, detail: str = "") -> dict:
    message = RULE_MESSAGES.get(rule, rule)
    if detail:
        message = "%s (%s)" % (message, detail)
    return {"path": rel, "line": max(1, int(line)), "rule": rule, "message": message}


def _discover(project: Project) -> list[Path]:
    found = []
    for rel_dir in project.test_dirs:
        folder = project.root / rel_dir
        if not folder.exists():
            continue
        for path in sorted(folder.rglob("*")):
            if not path.is_file() or path.suffix not in (".gd", ".py"):
                continue
            if any(part in SKIP_DIRS or part.startswith(".") for part in path.relative_to(project.root).parts):
                continue
            found.append(path)
    return found


GD_HEADER_END_RE = re.compile(r"\)\s*(?:->\s*[^:]+)?\s*:\s*$")


def _gd_functions(lines: list[str]) -> list[tuple[str, int, list[str]]]:
    """Top-level GDScript functions: (name, 1-based line, body lines)."""
    funcs = []
    for index, line in enumerate(lines):
        match = GD_FUNC_RE.match(line)
        if not match:
            continue
        header_end = index
        while header_end < len(lines) and not GD_HEADER_END_RE.search(lines[header_end].rstrip()):
            header_end += 1
        body = []
        for following in lines[header_end + 1:]:
            if following.startswith((" ", "\t")) or not following.strip() or following.lstrip().startswith("#"):
                body.append(following)
                continue
            break
        funcs.append((match.group(1), index + 1, body))
    return funcs


def _scan_gd(rel: str, text: str) -> list[dict]:
    lines = text.splitlines()
    findings = []
    funcs = _gd_functions(lines)
    helper_asserts = {
        name for name, _, body in funcs
        if not name.startswith("test_") and GD_ASSERT_RE.search("\n".join(body))
    }
    has_legacy_run = False
    seen = {}
    for name, line_no, body in funcs:
        body_text = "\n".join(body)
        if GD_LEGACY_RUN_RE.match(lines[line_no - 1]):
            has_legacy_run = True
            findings.append(_finding(rel, line_no, "legacy-run-wrapper"))
        if name.startswith("test_"):
            if name in seen:
                findings.append(_finding(rel, line_no, "duplicate-test-name", "first at line %d" % seen[name]))
            else:
                seen[name] = line_no
            delegated = any(
                re.search(r"\b%s\s*\(" % re.escape(helper), body_text)
                for helper in helper_asserts
            )
            if not GD_ASSERT_RE.search(body_text) and not delegated:
                findings.append(_finding(rel, line_no, "missing-assertion"))
    for index, line in enumerate(lines, 1):
        stripped = line.lstrip()
        if not stripped.startswith("#"):
            if GD_SKIP_RE.search(line):
                findings.append(_finding(rel, index, "permanent-skip"))
            if GD_TIME_WAIT_RE.search(line):
                findings.append(_finding(rel, index, "time-wait"))
            if not has_legacy_run and GD_WRAPPER_ASSERT_RE.search(line):
                findings.append(_finding(rel, index, "boolean-wrapper-assertion"))
    return findings


def _is_assert_call(node: ast.AST) -> bool:
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    name = ""
    if isinstance(func, ast.Name):
        name = func.id
    elif isinstance(func, ast.Attribute):
        name = func.attr
    return name.startswith(("assert", "fail")) or name in ("raises", "expect", "verify", "approx")


def _has_assertion(nodes: list[ast.AST]) -> bool:
    stack = list(nodes)
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(node, ast.Assert):
            return True
        if isinstance(node, ast.Call) and _is_assert_call(node):
            return True
        stack.extend(ast.iter_child_nodes(node))
    return False


def _scan_py(rel: str, text: str) -> list[dict]:
    findings = []
    try:
        tree = ast.parse(text)
    except SyntaxError as error:
        return [_finding(rel, error.lineno or 1, "syntax-error", str(error.msg))]
    seen = {}

    def walk(node: ast.AST, scope: str, conditional: bool) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("test_"):
                key = "%s::%s" % (scope, node.name)
                if key in seen:
                    findings.append(_finding(rel, node.lineno, "duplicate-test-name", "first at line %d" % seen[key]))
                else:
                    seen[key] = node.lineno
                if not _has_assertion(node.body):
                    findings.append(_finding(rel, node.lineno, "missing-assertion"))
            for child in node.body:
                walk(child, scope or "module", conditional)
            return
        if isinstance(node, ast.ClassDef):
            for child in node.body:
                walk(child, "%s::%s" % (scope, node.name) if scope else node.name, conditional)
            return
        if isinstance(node, ast.Assert) and conditional:
            findings.append(_finding(rel, node.lineno, "conditional-assertion"))
        if isinstance(node, ast.ExceptHandler):
            exc = node.type
            names = []
            if isinstance(exc, ast.Name):
                names = [exc.id]
            elif isinstance(exc, ast.Tuple):
                names = [e.id for e in exc.elts if isinstance(e, ast.Name)]
            if not names or any(name in ("Exception", "BaseException") for name in names):
                findings.append(_finding(rel, node.lineno, "broad-exception"))
        enters_conditional = isinstance(
            node, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.ExceptHandler)
        )
        for child in ast.iter_child_nodes(node):
            walk(child, scope, conditional or enters_conditional)

    walk(tree, "", False)
    for index, line in enumerate(text.splitlines(), 1):
        stripped = line.lstrip()
        if stripped.startswith("#"):
            continue
        if re.search(r"\b(?:time|asyncio)\.sleep\s*\(", line):
            findings.append(_finding(rel, index, "time-wait"))
        if re.search(r"^\s*@\s*(?:unittest\.)?skip(?:If)?\b", line) or "pytest.mark.skip" in line:
            findings.append(_finding(rel, index, "permanent-skip"))
    return findings


def _allow_match(rel: str, rule: str, allow: list[dict]) -> dict | None:
    for entry in allow:
        if not isinstance(entry, dict):
            continue
        pattern = str(entry.get("path", ""))
        if entry.get("rule") == rule and fnmatch.fnmatch(rel, pattern):
            return entry
    return None


def collect(project: Project) -> tuple[list[dict], list[dict]]:
    """All findings, and the allow entries that matched nothing."""
    findings = []
    for path in _discover(project):
        rel = project.relative(path)
        text = path.read_text(encoding="utf-8", errors="replace")
        if path.suffix == ".gd":
            findings.extend(_scan_gd(rel, text))
        else:
            findings.extend(_scan_py(rel, text))
    allow = project.audit_config.get("allow", [])
    if not isinstance(allow, list):
        allow = []
    kept = []
    matched = set()
    for finding in findings:
        entry = _allow_match(finding["path"], finding["rule"], allow)
        if entry is not None:
            matched.add(id(entry))
            continue
        kept.append(finding)
    for entry in allow:
        if isinstance(entry, dict) and id(entry) not in matched:
            kept.append(
                _finding(
                    ".test-brief/config.json",
                    0,
                    "unused-allow",
                    "%s / %s matched nothing; shrink the allowlist" % (entry.get("path", "?"), entry.get("rule", "?")),
                )
            )
    kept.sort(key=lambda item: (item["path"], item["line"], item["rule"]))
    return kept, [entry for entry in allow if isinstance(entry, dict) and id(entry) not in matched]


def audit(project: Project) -> list[dict]:
    findings, _ = collect(project)
    return findings


def format_text(findings: list[dict]) -> str:
    if not findings:
        return "test-brief: no findings"
    lines = ["- %s:%d: %s: %s" % (f["path"], f["line"], f["rule"], f["message"]) for f in findings]
    lines.append("%d finding(s)" % len(findings))
    return "\n".join(lines)


def format_json(findings: list[dict]) -> str:
    import json

    return json.dumps({"findings": findings}, indent=2)
