"""A project's settings and the files the kernel owns in it.

The settings live in `.test-brief/config.json`: the chosen packs, test
directories, baseline settings and audit allowlist. The manifest beside it
records the kernel files as they were written, so a local edit and an upgrade
can be told apart.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from pathlib import Path

from . import __version__

PACKAGE = Path(__file__).resolve().parent
CONFIG_REL = ".test-brief/config.json"
MANIFEST_REL = ".test-brief/manifest.json"
POLICY_REL = ".test-brief/policy.md"
DEVIATIONS_REL = ".test-brief/deviations.json"
BASELINE_REL = ".test-brief/baseline"
KERNEL_REL = ".test-brief"
SKILL_REL = ".claude/skills"
SKILLS = ("test-brief",)
BASELINE_STRATEGIES = ("last_tag", "tag")


class TestBriefError(Exception):
    """Something the caller can fix; the message says what."""


def available_packs() -> list[str]:
    return sorted(path.stem for path in (PACKAGE / "packs").glob("*.md"))


def default_test_dirs(packs: list[str]) -> list[str]:
    dirs = []
    if "godot" in packs:
        dirs.append("godot/tests")
    if "python" in packs:
        dirs.extend(["tests", "test"])
    return dirs


def default_config(packs: list[str], test_dirs: list[str] = None) -> dict:
    return {
        "version": __version__,
        "project_id": uuid.uuid4().hex[:8],
        "packs": list(packs),
        "test_dirs": list(test_dirs) if test_dirs is not None else default_test_dirs(packs),
        "baseline": {
            "strategy": "last_tag",
            "tag": None,
            "engine": "",
            "captures": {},
        },
        "audit": {"allow": []},
    }


def find_root(start: Path) -> Path:
    """The nearest folder upward that is set up, else the nearest git root."""
    start = Path(start).resolve()
    for folder in (start, *start.parents):
        if (folder / CONFIG_REL).exists():
            return folder
    for folder in (start, *start.parents):
        if (folder / ".git").exists():
            return folder
    return start


class Project:
    def __init__(self, root: Path, config: dict):
        self.root = Path(root)
        self.config = config

    @classmethod
    def load(cls, root: Path) -> "Project":
        path = Path(root) / CONFIG_REL
        if not path.exists():
            raise TestBriefError("%s is not set up: run `test-brief init` there" % root)
        try:
            config = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as error:
            raise TestBriefError("%s is not valid JSON: %s" % (CONFIG_REL, error))
        unknown = [pack for pack in config.get("packs", []) if pack not in available_packs()]
        if unknown:
            raise TestBriefError(
                "%s names packs this kernel does not have: %s (it has %s)"
                % (CONFIG_REL, ", ".join(unknown), ", ".join(available_packs()))
            )
        return cls(root, config)

    def save(self) -> None:
        path = self.root / CONFIG_REL
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.config, indent=2) + "\n", encoding="utf-8")

    @property
    def packs(self) -> list[str]:
        return list(self.config.get("packs", []))

    @property
    def test_dirs(self) -> list[str]:
        return list(self.config.get("test_dirs", []))

    @property
    def baseline(self) -> dict:
        return self.config.setdefault("baseline", {})

    @property
    def audit_config(self) -> dict:
        return self.config.setdefault("audit", {})

    @property
    def policy_path(self) -> Path:
        return self.root / POLICY_REL

    @property
    def deviations_path(self) -> Path:
        return self.root / DEVIATIONS_REL

    @property
    def baseline_dir(self) -> Path:
        return self.root / BASELINE_REL

    def relative(self, path: Path) -> str:
        return Path(path).resolve().relative_to(self.root.resolve()).as_posix()


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def kernel_files(packs: list[str]) -> dict:
    """Where each kernel-owned file goes in a project, and where it comes from."""
    files = {}
    for source in sorted((PACKAGE / "method").glob("*.md")):
        files["%s/method/%s" % (KERNEL_REL, source.name)] = source
    for pack in packs:
        files["%s/packs/%s.md" % (KERNEL_REL, pack)] = PACKAGE / "packs" / ("%s.md" % pack)
    for skill in SKILLS:
        files["%s/%s/SKILL.md" % (SKILL_REL, skill)] = PACKAGE / "skills" / skill / "SKILL.md"
    return files


def read_manifest(root: Path) -> dict:
    path = Path(root) / MANIFEST_REL
    if not path.exists():
        return {"version": "", "files": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def write_manifest(root: Path, files: dict) -> None:
    path = Path(root) / MANIFEST_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    body = {"version": __version__, "files": dict(sorted(files.items()))}
    path.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")


def read_deviations(project: Project) -> dict:
    path = project.deviations_path
    if not path.exists():
        raise TestBriefError("%s is missing: run `test-brief init` or restore it" % DEVIATIONS_REL)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise TestBriefError("%s is not valid JSON: %s" % (DEVIATIONS_REL, error))
    if not isinstance(data, dict) or not isinstance(data.get("deviations", []), list):
        raise TestBriefError("%s must be an object with a \"deviations\" list" % DEVIATIONS_REL)
    return data
