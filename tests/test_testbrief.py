"""The whole loop on throwaway projects: setup, audit, baseline, upgrade, check."""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from testbrief import audit, baseline, check, cli, install  # noqa: E402
from testbrief.project import Project, TestBriefError  # noqa: E402


def run(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = cli.main(argv)
    return code, out.getvalue()


def git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=True,
    )
    return result.stdout.strip()


class ProjectCase(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.base, True)
        self.root = self.base / "project"
        self.root.mkdir()
        (self.root / "godot" / "tests" / "level").mkdir(parents=True)
        (self.root / "tests").mkdir()
        self.project, self.started, _ = install.init(self.root, ["godot"], ["godot/tests"])


class InitTest(ProjectCase):
    def test_init_writes_kernel_and_project_starters(self):
        for rel in (
            ".test-brief/method/oracle.md",
            ".test-brief/method/principles.md",
            ".test-brief/packs/godot.md",
            ".claude/skills/test-brief/SKILL.md",
            ".test-brief/policy.md",
            ".test-brief/deviations.json",
            ".test-brief/config.json",
            ".test-brief/manifest.json",
        ):
            self.assertTrue((self.root / rel).exists(), rel)
        self.assertFalse((self.root / ".test-brief/packs/python.md").exists())
        config = json.loads((self.root / ".test-brief/config.json").read_text())
        self.assertEqual(config["packs"], ["godot"])
        self.assertEqual(config["test_dirs"], ["godot/tests"])
        self.assertEqual(check.check_project(self.project), [])

    def test_init_again_keeps_project_files_and_adds_a_pack(self):
        policy = self.root / ".test-brief/policy.md"
        policy.write_text("# Our policy\n")
        project, started, _ = install.init(self.root, ["python"], None)
        self.assertEqual(started, [])
        self.assertEqual(policy.read_text(), "# Our policy\n")
        self.assertIn("python", project.packs)
        self.assertTrue((self.root / ".test-brief/packs/python.md").exists())

    def test_unknown_pack_is_refused(self):
        with self.assertRaises(TestBriefError):
            install.init(self.base / "other", ["unknown"])

    def test_a_skill_the_project_already_has_is_kept(self):
        other = self.base / "other"
        (other / "godot" / "tests").mkdir(parents=True)
        mine = other / ".claude/skills/test-brief/SKILL.md"
        mine.parent.mkdir(parents=True)
        mine.write_text("ours\n")
        _, _, result = install.init(other, ["godot"], ["godot/tests"])
        self.assertEqual(mine.read_text(), "ours\n")
        self.assertIn(".claude/skills/test-brief/SKILL.md", result.kept)


class UpgradeTest(ProjectCase):
    def test_a_local_edit_is_reported_and_kept(self):
        target = self.root / ".test-brief/method/process.md"
        target.write_text("edited here\n")
        result = install.sync(self.project)
        self.assertEqual(result.edited, [".test-brief/method/process.md"])
        self.assertEqual(target.read_text(), "edited here\n")
        self.assertTrue(any("kernel file edited" in p for p in check.check_project(self.project)))
        install.sync(self.project, force=True)
        self.assertNotEqual(target.read_text(), "edited here\n")
        self.assertEqual(check.check_project(self.project), [])

    def test_a_deleted_kernel_file_is_behind_until_upgraded(self):
        (self.root / ".test-brief/packs/godot.md").unlink()
        code, out = run(["--root", str(self.root), "upgrade", "--check"])
        self.assertEqual(code, 1)
        self.assertIn("added: .test-brief/packs/godot.md", out)
        self.assertEqual(run(["--root", str(self.root), "upgrade"])[0], 0)
        self.assertEqual(check.check_project(self.project), [])

    def test_removing_a_pack_removes_its_kernel_file(self):
        self.project.config["packs"] = []
        self.project.save()
        result = install.sync(self.project)
        self.assertEqual(result.removed, [".test-brief/packs/godot.md"])
        self.assertFalse((self.root / ".test-brief/packs/godot.md").exists())


class AuditTest(ProjectCase):
    def test_gdscript_smells_are_found_and_allowlist_only_shrinks(self):
        suite = self.root / "godot/tests/level/test_bad.gd"
        suite.write_text(
            "extends GdUnitTestSuite\n\n"
            "func run() -> bool:\n"
            "\treturn true\n\n"
            "func test_one() -> void:\n"
            "\tassert_bool(run()).is_true()\n"
            "\tawait get_tree().create_timer(0.2).timeout\n\n"
            "func test_empty() -> void:\n"
            "\tvar x := 1\n\n"
            "func test_one() -> void:\n"
            "\tassert_bool(true).is_true()\n\n"
            "@warning_ignore(\"unused_parameter\")\n"
            "func test_skip(do_skip := true) -> void:\n"
            "\tassert_bool(true).is_true()\n\n"
            "func test_multiline(\n"
            "\tfirst := 1,\n"
            "\tsecond := 2\n"
            ") -> void:\n"
            "\tassert_int(first + second).is_equal(3)\n"
        )
        findings = audit.audit(self.project)
        rules = {finding["rule"] for finding in findings}
        for rule in (
            "legacy-run-wrapper", "time-wait", "permanent-skip",
            "missing-assertion", "duplicate-test-name",
        ):
            self.assertIn(rule, rules)
        self.project.config["audit"]["allow"] = [
            {"path": "godot/tests/level/test_bad.gd", "rule": "permanent-skip", "reason": "tracked"}
        ]
        self.project.save()
        after = {finding["rule"] for finding in audit.audit(self.project)}
        self.assertNotIn("permanent-skip", after)
        self.assertIn("legacy-run-wrapper", after)
        self.project.config["audit"]["allow"].append(
            {"path": "godot/tests/none.gd", "rule": "permanent-skip", "reason": "gone"}
        )
        self.project.save()
        after = {finding["rule"] for finding in audit.audit(self.project)}
        self.assertIn("unused-allow", after)

    def test_python_smells_are_found(self):
        (self.root / "tests/test_bad.py").write_text(
            "import time\n\n"
            "def test_sleep():\n"
            "    time.sleep(1)\n"
            "    assert True\n\n"
            "def test_cond(value):\n"
            "    if value:\n"
            "        assert value > 0\n\n"
            "def test_except():\n"
            "    try:\n"
            "        pass\n"
            "    except Exception:\n"
            "        assert False\n\n"
            "def test_empty():\n"
            "    x = 1\n\n"
            "@pytest.mark.skip(reason='later')\n"
            "def test_skipped():\n"
            "    assert True\n"
        )
        self.project.config["test_dirs"].append("tests")
        self.project.save()
        findings = audit.audit(self.project)
        rules = {finding["rule"] for finding in findings}
        for rule in (
            "time-wait", "conditional-assertion", "broad-exception",
            "missing-assertion", "permanent-skip",
        ):
            self.assertIn(rule, rules)

    def test_audit_cli_exits_one_on_findings(self):
        (self.root / "godot/tests/level/test_empty.gd").write_text(
            "extends GdUnitTestSuite\n\nfunc test_nothing() -> void:\n\tpass\n"
        )
        code, out = run(["--root", str(self.root), "audit"])
        self.assertEqual(code, 1)
        self.assertIn("missing-assertion", out)
        code, out = run(["--root", str(self.root), "audit", "--json"])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out)["findings"][0]["rule"], "missing-assertion")


class BaselineTest(ProjectCase):
    def setUp(self):
        super().setUp()
        git(self.root, "init", "-q")
        git(self.root, "config", "user.email", "test@example.com")
        git(self.root, "config", "user.name", "Tester")
        (self.root / "input.txt").write_text("one\n")
        (self.root / "capture.py").write_text(
            "import os\n"
            "from pathlib import Path\n"
            "root = Path(os.environ['TEST_BRIEF_WORKTREE'])\n"
            "out = Path(os.environ['TEST_BRIEF_OUT'])\n"
            "(out / 'copy.txt').write_text((root / 'input.txt').read_text())\n"
        )
        git(self.root, "add", ".")
        git(self.root, "commit", "-qm", "initial")
        git(self.root, "tag", "v1.0.0")
        self.project.config["baseline"] = {
            "strategy": "tag",
            "tag": "v1.0.0",
            "engine": "test-1",
            "captures": {
                "copy": {"command": f"{sys.executable} capture.py", "workdir": ".", "timeout": 30}
            },
        }
        self.project.save()

    def test_resolve_capture_compare_and_approve(self):
        resolved = baseline.resolve_tag(self.project)
        self.assertEqual(resolved["tag"], "v1.0.0")
        self.assertEqual(resolved["sha"], git(self.root, "rev-parse", "v1.0.0^{commit}"))

        manifest = baseline.capture(self.project, "copy")
        self.assertEqual(manifest["tag"], "v1.0.0")
        self.assertEqual(manifest["source"], "tag")
        approved = self.project.baseline_dir / "approved" / "copy"
        self.assertEqual((approved / "copy.txt").read_text(), "one\n")
        stored = json.loads((approved / "manifest.json").read_text())
        self.assertIn("copy.txt", stored["files"])
        ok, report = baseline.compare(self.project, "copy")
        self.assertTrue(ok, report)

        (self.root / "input.txt").write_text("two\n")
        ok, report = baseline.compare(self.project, "copy")
        self.assertFalse(ok)
        self.assertTrue(any(line.startswith("changed: copy.txt") for line in report), report)
        received = self.project.baseline_dir / "received" / "copy"
        self.assertEqual((received / "copy.txt").read_text(), "two\n")
        with self.assertRaises(TestBriefError):
            baseline.approve(self.project, "copy", "  ")
        manifest = baseline.approve(self.project, "copy", "intentional move", "D-12")
        self.assertEqual(manifest["decision"], "D-12")
        self.assertFalse(received.exists())
        ok, report = baseline.compare(self.project, "copy")
        self.assertTrue(ok, report)

    def test_check_catches_unapproved_baseline_edits(self):
        baseline.capture(self.project, "copy")
        self.assertEqual(check.check_project(self.project), [])
        approved_file = self.project.baseline_dir / "approved" / "copy" / "copy.txt"
        approved_file.write_text("tampered\n")
        problems = check.check_project(self.project)
        self.assertTrue(any("changed without approval" in p for p in problems), problems)

    def test_a_failing_capture_leaves_the_approved_baseline_alone(self):
        baseline.capture(self.project, "copy")
        self.project.config["baseline"]["captures"]["copy"]["command"] = "exit 3"
        self.project.save()
        with self.assertRaises(TestBriefError):
            baseline.capture(self.project, "copy")
        approved = self.project.baseline_dir / "approved" / "copy" / "copy.txt"
        self.assertEqual(approved.read_text(), "one\n")


class CheckTest(ProjectCase):
    def test_missing_deviations_fields_and_test_dirs_are_reported(self):
        (self.root / ".test-brief/deviations.json").write_text(
            json.dumps({"version": 1, "deviations": [{"area": "x"}]})
        )
        problems = check.check_project(self.project)
        self.assertTrue(any("has no decision" in p for p in problems), problems)
        self.assertTrue(any("has no reason" in p for p in problems), problems)

    def test_check_kernel_passes(self):
        self.assertEqual(check.check_kernel(), [])


if __name__ == "__main__":
    unittest.main()
