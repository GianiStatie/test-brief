"""The command line: `test-brief <command>`."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, audit as audit_mod, baseline as baseline_mod, check as check_mod, install
from .project import Project, TestBriefError, available_packs, find_root


def _root(args) -> Path:
    return Path(args.root).resolve() if args.root else find_root(Path.cwd())


def _project(args) -> Project:
    return Project.load(_root(args))


def cmd_init(args) -> int:
    packs = [p.strip() for p in (args.packs or "").split(",") if p.strip()]
    test_dirs = args.test_dir if args.test_dir else None
    project, started, result = install.init(_root(args), packs, test_dirs)
    print("test-brief %s in %s (packs: %s)" % (__version__, project.root, ", ".join(project.packs) or "none"))
    for rel in started:
        print("  started: %s" % rel)
    print("\n".join(result.lines()))
    if result.kept:
        print("Files kept are the project's own; test-brief leaves them alone.")
    if result.edited:
        print("Kernel files edited here were left alone; move the change to the project's policy or upgrade --force restores the kernel copy.")
    return 0


def cmd_upgrade(args) -> int:
    project = _project(args)
    result = install.sync(project, write=not args.check, force=args.force)
    if not result.stale and not result.edited:
        print("kernel files are current (%s)" % __version__)
        return 0
    print("\n".join(result.lines()))
    if args.check:
        print("nothing written; run without --check to apply")
        return 1 if result.stale else 0
    return 0


def cmd_audit(args) -> int:
    project = _project(args)
    findings = audit_mod.audit(project)
    print(audit_mod.format_json(findings) if args.json else audit_mod.format_text(findings))
    return 1 if findings else 0


def cmd_baseline_resolve(args) -> int:
    project = _project(args)
    resolved = baseline_mod.resolve_tag(project)
    if args.json:
        print(json.dumps(resolved, indent=2))
    else:
        print("baseline: %s (%s, strategy %s)" % (resolved["tag"], resolved["sha"], resolved["strategy"]))
    return 0


def cmd_baseline_capture(args) -> int:
    project = _project(args)
    manifest = baseline_mod.capture(project, args.name)
    print(
        "captured %s from %s (%s): %d file(s)"
        % (args.name, manifest["tag"], manifest["sha"][:12], len(manifest["files"]))
    )
    return 0


def cmd_baseline_compare(args) -> int:
    project = _project(args)
    ok, report = baseline_mod.compare(project, args.name)
    print("\n".join(report))
    return 0 if ok else 1


def cmd_baseline_approve(args) -> int:
    project = _project(args)
    manifest = baseline_mod.approve(project, args.name, args.reason, args.decision or "")
    print("approved %s: %d file(s) (%s)" % (args.name, len(manifest["files"]), manifest.get("reason", "")))
    return 0


def cmd_check(args) -> int:
    if args.kernel:
        problems = check_mod.check_kernel()
    else:
        problems = check_mod.check_project(_project(args))
    for problem in problems:
        print("- %s" % problem)
    print("%d problem(s)" % len(problems) if problems else "test-brief: ok")
    return 1 if problems else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="test-brief", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--root", help="the project (default: found from the current folder)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="set a project up: config, policy, deviations, method, packs and skill")
    p.add_argument("--packs", help="comma-separated, from: %s" % ", ".join(available_packs()))
    p.add_argument("--test-dir", action="append", help="a test directory to scan (repeatable)")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("upgrade", help="refresh the kernel's files in the project")
    p.add_argument("--check", action="store_true", help="say what would change, write nothing")
    p.add_argument("--force", action="store_true", help="replace kernel files edited in the project")
    p.set_defaults(func=cmd_upgrade)

    p = sub.add_parser("audit", help="scan test dirs for portable test smells")
    p.add_argument("--json", action="store_true", help="print findings as JSON")
    p.set_defaults(func=cmd_audit)

    p = sub.add_parser("baseline", help="resolve, capture, compare and approve tagged baselines")
    kinds = p.add_subparsers(dest="kind", required=True)
    k = kinds.add_parser("resolve", help="show the configured baseline tag and commit")
    k.add_argument("--json", action="store_true")
    k.set_defaults(func=cmd_baseline_resolve)
    k = kinds.add_parser("capture", help="capture approved artifacts from the baseline tag worktree")
    k.add_argument("name")
    k.set_defaults(func=cmd_baseline_capture)
    k = kinds.add_parser("compare", help="capture the current tree as received and compare to approved")
    k.add_argument("name")
    k.set_defaults(func=cmd_baseline_compare)
    k = kinds.add_parser("approve", help="promote received artifacts to approved with a reason")
    k.add_argument("name")
    k.add_argument("--reason", required=True)
    k.add_argument("--decision", default="")
    k.set_defaults(func=cmd_baseline_approve)

    p = sub.add_parser("check", help="is the project setup and baseline bookkeeping still true?")
    p.add_argument("--kernel", action="store_true", help="check this kernel's own files")
    p.set_defaults(func=cmd_check)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except TestBriefError as error:
        print("test-brief: %s" % error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
