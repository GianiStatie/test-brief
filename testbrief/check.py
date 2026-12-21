"""Checks for a project and for the test-brief kernel itself."""
from __future__ import annotations

from . import baseline, install
from .project import PACKAGE, Project


def check_project(project: Project) -> list[str]:
    problems = install.check_project(project)
    problems.extend(baseline.validate(project))
    return problems


def check_kernel() -> list[str]:
    problems = []
    required = [
        PACKAGE / "method" / "oracle.md",
        PACKAGE / "method" / "principles.md",
        PACKAGE / "method" / "process.md",
        PACKAGE / "method" / "smells.md",
        PACKAGE / "method" / "validation.md",
        PACKAGE / "method" / "templates.md",
        PACKAGE / "packs" / "godot.md",
        PACKAGE / "packs" / "python.md",
        PACKAGE / "skills" / "test-brief" / "SKILL.md",
        PACKAGE / "templates" / "policy.md",
        PACKAGE / "templates" / "deviations.json",
    ]
    for path in required:
        if not path.is_file():
            problems.append("kernel file missing: %s" % path.relative_to(PACKAGE))
    if not available_packs_ok():
        problems.append("no packs found under testbrief/packs")
    else:
        problems.extend(check_pack_refs())
    return problems


def available_packs_ok() -> bool:
    return bool(list((PACKAGE / "packs").glob("*.md")))


def check_pack_refs() -> list[str]:
    problems = []
    for path in sorted((PACKAGE / "packs").glob("*.md")):
        if "(T-" not in path.read_text(encoding="utf-8"):
            problems.append("pack names no method principle: %s" % path.relative_to(PACKAGE))
    return problems
