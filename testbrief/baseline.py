"""Baseline capture, comparison and explicit approval against a git tag.

The oracle is the head of the last tagged branch, or the tag named in the
project config. A capture command runs in a clean worktree at that tag (or in
the current tree for a comparison), writes artifacts to `$TEST_BRIEF_OUT`,
and the tool records their hashes with provenance in a manifest.
"""
from __future__ import annotations

import datetime
import difflib
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .project import BASELINE_REL, TestBriefError, Project, digest

MANIFEST_NAME = "manifest.json"


def _run_git(root: Path, args: list[str], check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    if check and result.returncode != 0:
        raise TestBriefError("git %s failed: %s" % (" ".join(args), result.stdout.strip()))
    return result


def resolve_tag(project: Project) -> dict:
    baseline = project.baseline
    strategy = baseline.get("strategy", "last_tag")
    if strategy == "tag":
        tag = str(baseline.get("tag") or "").strip()
        if not tag:
            raise TestBriefError("baseline.strategy is tag but baseline.tag is empty")
    elif strategy == "last_tag":
        result = _run_git(project.root, ["describe", "--tags", "--abbrev=0"], check=False)
        if result.returncode != 0 or not result.stdout.strip():
            raise TestBriefError(
                "no tag reachable from HEAD: set baseline.tag in .test-brief/config.json"
            )
        tag = result.stdout.strip().splitlines()[-1]
    else:
        raise TestBriefError("baseline.strategy must be last_tag or tag (got %r)" % strategy)
    result = _run_git(project.root, ["rev-parse", "%s^{commit}" % tag])
    return {"tag": tag, "sha": result.stdout.strip(), "strategy": strategy}


def _capture_spec(project: Project, name: str) -> dict:
    captures = project.baseline.get("captures", {})
    if not isinstance(captures, dict) or name not in captures:
        names = ", ".join(sorted(captures)) if isinstance(captures, dict) and captures else "(none)"
        raise TestBriefError(
            "no baseline capture named %r (configure baseline.captures, known: %s)" % (name, names)
        )
    spec = captures[name]
    if not isinstance(spec, dict) or not str(spec.get("command", "")).strip():
        raise TestBriefError("baseline.captures.%s has no command" % name)
    return spec


def _run_capture(project: Project, name: str, out_dir: Path, worktree: Path, tag: str, sha: str) -> None:
    spec = _capture_spec(project, name)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    workdir_rel = str(spec.get("workdir") or ".")
    workdir = (worktree / workdir_rel).resolve()
    if not workdir.exists():
        raise TestBriefError("capture workdir does not exist: %s" % workdir)
    timeout = float(spec.get("timeout", 600))
    env = dict(os.environ)
    env.update(
        {
            "TEST_BRIEF_OUT": str(out_dir),
            "TEST_BRIEF_WORKTREE": str(worktree),
            "TEST_BRIEF_ROOT": str(project.root),
            "TEST_BRIEF_TAG": tag,
            "TEST_BRIEF_SHA": sha,
            "TEST_BRIEF_NAME": name,
        }
    )
    try:
        result = subprocess.run(
            str(spec["command"]),
            shell=True,
            cwd=str(workdir),
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        raise TestBriefError("capture %r timed out after %ss" % (name, timeout))
    if result.returncode != 0:
        tail = "\n".join(result.stdout.splitlines()[-20:])
        raise TestBriefError("capture %r failed (exit %d):\n%s" % (name, result.returncode, tail))


def _artifact_files(folder: Path) -> list[Path]:
    files = []
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.name != MANIFEST_NAME:
            files.append(path)
    return files


def _manifest(project: Project, name: str, folder: Path, source: str, tag: str, sha: str, command: str) -> dict:
    files = {}
    for path in _artifact_files(folder):
        rel = path.relative_to(folder).as_posix()
        files[rel] = {"sha256": digest(path.read_bytes()), "size": path.stat().st_size}
    if not files:
        raise TestBriefError("capture %r produced no files in $TEST_BRIEF_OUT" % name)
    return {
        "name": name,
        "source": source,
        "tag": tag,
        "sha": sha,
        "engine": str(project.baseline.get("engine") or ""),
        "created_at": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),
        "command": command,
        "files": files,
    }


def _write_manifest(folder: Path, manifest: dict) -> None:
    (folder / MANIFEST_NAME).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def _read_manifest(folder: Path) -> dict:
    path = folder / MANIFEST_NAME
    if not path.exists():
        raise TestBriefError("missing baseline manifest: %s" % path)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise TestBriefError("invalid baseline manifest %s: %s" % (path, error))


def _tag_worktree(project: Project, sha: str):
    temp = Path(tempfile.mkdtemp(prefix="test-brief-worktree-"))
    worktree = temp / "worktree"
    try:
        _run_git(project.root, ["worktree", "add", "--detach", str(worktree), sha])
    except TestBriefError:
        shutil.rmtree(temp, ignore_errors=True)
        raise
    return temp, worktree


def _remove_worktree(project: Project, temp: Path, worktree: Path) -> None:
    result = _run_git(project.root, ["worktree", "remove", "--force", str(worktree)], check=False)
    if result.returncode != 0:
        shutil.rmtree(worktree, ignore_errors=True)
    _run_git(project.root, ["worktree", "prune"], check=False)
    shutil.rmtree(temp, ignore_errors=True)


def capture(project: Project, name: str) -> dict:
    """Capture the tagged baseline into approved/<name>/."""
    spec = _capture_spec(project, name)
    resolved = resolve_tag(project)
    temp, worktree = _tag_worktree(project, resolved["sha"])
    approved = project.baseline_dir / "approved" / name
    staging = Path(tempfile.mkdtemp(prefix="test-brief-capture-"))
    try:
        _run_capture(project, name, staging, worktree, resolved["tag"], resolved["sha"])
        manifest = _manifest(
            project, name, staging, "tag", resolved["tag"], resolved["sha"], str(spec["command"])
        )
        if approved.exists():
            shutil.rmtree(approved)
        approved.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(staging, approved)
        _write_manifest(approved, manifest)
        return manifest
    finally:
        shutil.rmtree(staging, ignore_errors=True)
        _remove_worktree(project, temp, worktree)


def _diff_text(old: bytes, new: bytes) -> list[str]:
    try:
        old_lines = old.decode("utf-8").splitlines()
        new_lines = new.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        return []
    diff = list(
        difflib.unified_diff(old_lines, new_lines, fromfile="approved", tofile="received", lineterm="")
    )
    if not diff:
        return []
    return diff[:60] + (["... diff truncated"] if len(diff) > 60 else [])


def compare(project: Project, name: str) -> tuple[bool, list[str]]:
    """Run the candidate capture and compare it to approved/<name>/."""
    _capture_spec(project, name)
    approved = project.baseline_dir / "approved" / name
    if not approved.exists():
        raise TestBriefError("no approved baseline %r: run `test-brief baseline capture %s`" % (name, name))
    approved_manifest = _read_manifest(approved)
    resolved = resolve_tag(project)
    received = project.baseline_dir / "received" / name

    # Candidate worktree is the project's current checkout; resolve its HEAD for provenance.
    try:
        candidate_sha = _run_git(project.root, ["rev-parse", "HEAD"]).stdout.strip()
    except TestBriefError:
        candidate_sha = ""
    _run_capture(project, name, received, project.root, resolved["tag"], candidate_sha)
    manifest = _manifest(
        project,
        name,
        received,
        "candidate",
        resolved["tag"],
        candidate_sha,
        str(_capture_spec(project, name)["command"]),
    )
    _write_manifest(received, manifest)

    old_files = approved_manifest.get("files", {})
    new_files = manifest.get("files", {})
    report = []
    for rel in sorted(set(old_files) | set(new_files)):
        if rel not in new_files:
            report.append("missing: %s" % rel)
        elif rel not in old_files:
            report.append("extra: %s" % rel)
        elif old_files[rel].get("sha256") != new_files[rel].get("sha256"):
            report.append("changed: %s" % rel)
            old_path, new_path = approved / rel, received / rel
            for line in _diff_text(old_path.read_bytes(), new_path.read_bytes()):
                report.append("    %s" % line)
    if not report:
        report.append("ok: %s matches the approved baseline from %s (%s)" % (
            name, approved_manifest.get("tag", "?"), approved_manifest.get("sha", "?")[:12]
        ))
    return not any(line.startswith(("missing:", "extra:", "changed:")) for line in report), report


def approve(project: Project, name: str, reason: str, decision: str = "") -> dict:
    """Promote received/<name>/ to approved/<name>/ with a recorded reason."""
    reason = (reason or "").strip()
    if not reason:
        raise TestBriefError("approve needs --reason saying why the baseline changed")
    received = project.baseline_dir / "received" / name
    if not received.exists():
        raise TestBriefError("no received baseline %r: run `test-brief baseline compare %s` first" % (name, name))
    manifest = _read_manifest(received)
    manifest["approved_at"] = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()
    manifest["decision"] = decision.strip()
    manifest["reason"] = reason
    approved = project.baseline_dir / "approved" / name
    if approved.exists():
        shutil.rmtree(approved)
    approved.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(received, approved)
    _write_manifest(approved, manifest)
    shutil.rmtree(received)
    return manifest


def validate(project: Project) -> list[str]:
    """Check approved manifests and artifact integrity; empty when sound."""
    problems = []
    approved_root = project.baseline_dir / "approved"
    if not approved_root.exists():
        return problems
    for folder in sorted(p for p in approved_root.iterdir() if p.is_dir()):
        try:
            manifest = _read_manifest(folder)
        except TestBriefError as error:
            problems.append(str(error))
            continue
        for key in ("name", "tag", "sha", "source", "files"):
            if not manifest.get(key):
                problems.append("baseline %s manifest has no %s" % (folder.name, key))
        if manifest.get("source") == "candidate" and not str(manifest.get("reason", "")).strip():
            problems.append("baseline %s was approved without a reason" % folder.name)
        files = manifest.get("files", {})
        actual = {p.relative_to(folder).as_posix() for p in _artifact_files(folder)}
        for rel in sorted(set(actual) - set(files)):
            problems.append("baseline %s has unreferenced file: %s" % (folder.name, rel))
        for rel in sorted(set(files) - set(actual)):
            problems.append("baseline %s is missing file: %s" % (folder.name, rel))
        for rel in sorted(set(files) & set(actual)):
            expected = files[rel].get("sha256")
            if digest((folder / rel).read_bytes()) != expected:
                problems.append("baseline %s file changed without approval: %s" % (folder.name, rel))
    return problems
