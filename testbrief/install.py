"""`init` and `upgrade`: set a project up, and keep its kernel files current.

The kernel owns the method, the packs and the skill it copies in. The project
owns its policy, config, deviations, allowlist and baseline artifacts: they
are written once as starters and never overwritten.
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path

from . import __version__
from .project import (
    CONFIG_REL,
    DEVIATIONS_REL,
    PACKAGE,
    POLICY_REL,
    Project,
    TestBriefError,
    available_packs,
    default_config,
    default_test_dirs,
    digest,
    kernel_files,
    read_manifest,
    write_manifest,
)


class Sync:
    """What an upgrade would do, or did."""

    def __init__(self):
        self.added, self.changed, self.removed, self.edited, self.kept = [], [], [], [], []

    @property
    def stale(self) -> bool:
        return bool(self.added or self.changed or self.removed)

    def lines(self) -> list[str]:
        out = []
        for label, items in (
            ("added", self.added),
            ("changed", self.changed),
            ("removed", self.removed),
            ("edited here, left alone", self.edited),
            ("kept here, the project's own", self.kept),
        ):
            out += ["  %s: %s" % (label, rel) for rel in items]
        return out


def render(template: str, project: Project) -> str:
    text = (PACKAGE / "templates" / template).read_text(encoding="utf-8")
    text = text.replace("{{packs}}", ", ".join(project.packs) or "none")
    text = text.replace(
        "{{test_dirs}}", ", ".join(project.test_dirs) or "(none configured yet)"
    )
    return text


def scaffold(project: Project) -> list[str]:
    """Write each starting file the project does not have yet."""
    written = []
    targets = [
        (project.policy_path, "policy.md"),
        (project.deviations_path, "deviations.json"),
    ]
    for path, template in targets:
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render(template, project), encoding="utf-8")
        written.append(project.relative(path))
    return written


def sync(project: Project, write: bool = True, force: bool = False) -> Sync:
    """Bring the project's kernel files to this kernel's version.

    A file edited in the project is left alone unless `force`: the edit is
    either a rule for the project's own policy or a lesson for the kernel, and
    overwriting it silently would lose it.
    """
    root = project.root
    recorded = read_manifest(root)["files"]
    wanted = kernel_files(project.packs)
    result = Sync()
    files = {}
    for rel, source in wanted.items():
        data = source.read_bytes()
        target = root / rel
        new = digest(data)
        if not target.exists():
            result.added.append(rel)
        else:
            if rel not in recorded:
                result.kept.append(rel)
                continue
            current = digest(target.read_bytes())
            if current == new:
                files[rel] = new
                continue
            if current != recorded.get(rel) and not force:
                result.edited.append(rel)
                files[rel] = recorded[rel]
                continue
            result.changed.append(rel)
        files[rel] = new
        if write:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    for rel in sorted(set(recorded) - set(wanted)):
        target = root / rel
        if not target.exists():
            continue
        if digest(target.read_bytes()) != recorded[rel] and not force:
            result.edited.append(rel)
            files[rel] = recorded[rel]
            continue
        result.removed.append(rel)
        if write:
            target.unlink()
    if write:
        write_manifest(root, files)
        project.config["version"] = __version__
        project.config.setdefault("project_id", uuid.uuid4().hex[:8])
        project.save()
    return result


def init(root: Path, packs: list[str] = None, test_dirs: list[str] = None) -> tuple:
    """Set a project up. Running it again keeps settings and adds packs."""
    root = Path(root)
    packs = list(packs or [])
    unknown = [pack for pack in packs if pack not in available_packs()]
    if unknown:
        raise TestBriefError(
            "no such pack: %s (there is %s)" % (", ".join(unknown), ", ".join(available_packs()))
        )
    if (root / CONFIG_REL).exists():
        project = Project.load(root)
        for pack in packs:
            if pack not in project.config["packs"]:
                project.config["packs"].append(pack)
        if test_dirs is not None:
            project.config["test_dirs"] = list(test_dirs)
        elif not project.config.get("test_dirs"):
            project.config["test_dirs"] = default_test_dirs(project.packs)
    else:
        config = default_config(packs, test_dirs)
        if test_dirs is None:
            config["test_dirs"] = default_test_dirs(packs)
        project = Project(root, config)
    project.save()
    return project, scaffold(project), sync(project)


def check_project(project: Project) -> list[str]:
    """Problems with the project's setup; empty when it is sound."""
    problems = []
    result = sync(project, write=False)
    for rel in result.added:
        problems.append("kernel file missing here: %s (run `test-brief upgrade`)" % rel)
    for rel in result.changed:
        problems.append("kernel file behind the kernel: %s (run `test-brief upgrade`)" % rel)
    for rel in result.removed:
        problems.append("stale kernel file: %s (run `test-brief upgrade`)" % rel)
    for rel in result.edited:
        problems.append(
            "kernel file edited in the project: %s (move the rule to %s, or run upgrade --force)" % (rel, POLICY_REL)
        )
    if not project.policy_path.exists():
        problems.append("%s is missing (run `test-brief init`)" % POLICY_REL)
    if not project.deviations_path.exists():
        problems.append("%s is missing (run `test-brief init`)" % DEVIATIONS_REL)
    else:
        try:
            data = json.loads(project.deviations_path.read_text(encoding="utf-8"))
        except ValueError as error:
            problems.append("%s is not valid JSON: %s" % (DEVIATIONS_REL, error))
        else:
            entries = data.get("deviations") if isinstance(data, dict) else None
            if not isinstance(entries, list):
                problems.append("%s must hold a \"deviations\" list" % DEVIATIONS_REL)
            else:
                for index, entry in enumerate(entries):
                    where = "%s[%d]" % (DEVIATIONS_REL, index)
                    if not isinstance(entry, dict):
                        problems.append("%s is not an object" % where)
                        continue
                    for key in ("area", "decision", "reason"):
                        if not str(entry.get(key, "")).strip():
                            problems.append("%s has no %s" % (where, key))
    baseline = project.baseline
    strategy = baseline.get("strategy", "last_tag")
    if strategy not in ("last_tag", "tag"):
        problems.append("baseline.strategy must be last_tag or tag (got %r)" % strategy)
    if strategy == "tag" and not str(baseline.get("tag") or "").strip():
        problems.append("baseline.strategy is tag but baseline.tag is empty")
    captures = baseline.get("captures", {})
    if not isinstance(captures, dict):
        problems.append("baseline.captures must be an object")
    else:
        for name, spec in captures.items():
            if not isinstance(spec, dict) or not str(spec.get("command", "")).strip():
                problems.append("baseline.captures.%s has no command" % name)
    allow = project.audit_config.get("allow", [])
    if not isinstance(allow, list):
        problems.append("audit.allow must be a list")
    else:
        for index, entry in enumerate(allow):
            where = "audit.allow[%d]" % index
            if not isinstance(entry, dict):
                problems.append("%s is not an object" % where)
                continue
            for key in ("path", "rule", "reason"):
                if not str(entry.get(key, "")).strip():
                    problems.append("%s has no %s" % (where, key))
    if not any((project.root / rel).exists() for rel in project.test_dirs):
        problems.append(
            "none of the configured test_dirs exists: %s" % ", ".join(project.test_dirs or ["(none)"])
        )
    return problems
