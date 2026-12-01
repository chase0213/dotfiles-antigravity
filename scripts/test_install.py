"""Exercise install.sh without touching real Antigravity settings."""

from pathlib import Path
import os
import stat
import subprocess
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1]


def snapshot(root):
    """Record entries without following links, including dangling symlinks."""
    result = {}
    for current, directories, files in os.walk(root, followlinks=False):
        for name in directories + files:
            path = Path(current) / name
            info = path.lstat()
            mode = stat.S_IMODE(info.st_mode)
            if path.is_symlink():
                value = ("link", mode, os.readlink(path))
            elif path.is_dir():
                value = ("directory", mode)
            else:
                value = ("file", mode, path.read_bytes())
            result[str(path.relative_to(root))] = value
    return result


class InstallerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="antigravity-install-test-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.repo = self.root / "repo"
        self.local = self.root / "local"
        (self.repo / "plugin" / "rules").mkdir(parents=True)
        (self.repo / "plugin" / "agents").mkdir(parents=True)
        (self.repo / "plugin" / "skills" / "demo").mkdir(parents=True)
        self.local.mkdir()

        script = (SOURCE / "install.sh").read_text(encoding="utf-8")
        (self.repo / "install.sh").write_text(
            script.replace("$HOME", "$INSTALL_TEST_ROOT"),
            encoding="utf-8",
        )
        (self.repo / "plugin" / "plugin.json").write_text('{"name": "dev-workflow"}\n', encoding="utf-8")
        (self.repo / "plugin" / "rules" / "AGENTS.md").write_text("# Fixture rules\n", encoding="utf-8")
        (self.repo / "plugin" / "agents" / "demo.md").write_text("# Fixture agent\n", encoding="utf-8")
        (self.repo / "plugin" / "skills" / "demo" / "SKILL.md").write_text("# Fixture skill\n", encoding="utf-8")

        self.config_dir = self.local / ".gemini" / "config"
        self.destination = self.config_dir / "plugins" / "dev-workflow"

    def install(self, *args):
        env = dict(os.environ, INSTALL_TEST_ROOT=str(self.local))
        return subprocess.run(
            ["sh", str(self.repo / "install.sh"), *args],
            env=env,
            text=True,
            capture_output=True,
            timeout=15,
        )

    def assert_success(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def assert_rejected_without_writes(self, *args):
        before = snapshot(self.root)
        result = self.install(*args)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(snapshot(self.root), before, result.stdout + result.stderr)

    def assert_managed_link(self):
        self.assertTrue(self.destination.is_symlink(), str(self.destination))
        self.assertEqual(os.readlink(self.destination), str(self.repo / "plugin"))

    def test_fresh_install_links_plugin_without_touching_config_json(self):
        self.config_dir.mkdir(parents=True)
        config_json = self.config_dir / "config.json"
        config_json.write_text('{"local": true}\n', encoding="utf-8")
        self.assert_success(self.install())
        self.assert_managed_link()
        self.assertEqual(config_json.read_text(encoding="utf-8"), '{"local": true}\n')

    def test_repeated_install_is_idempotent(self):
        self.assert_success(self.install())
        before = snapshot(self.root)
        self.assert_success(self.install())
        self.assertEqual(snapshot(self.root), before)

    def test_conflict_rejects_everything_before_writes(self):
        self.destination.mkdir(parents=True)
        (self.destination / "local.txt").write_text("keep me\n", encoding="utf-8")
        self.assert_rejected_without_writes()

    def test_force_backs_up_existing_plugin_directory(self):
        self.destination.mkdir(parents=True)
        (self.destination / "local.txt").write_text("keep me\n", encoding="utf-8")
        self.assert_success(self.install("--force"))
        backups = list(self.destination.parent.glob("dev-workflow.bak.*"))
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / "local.txt").read_text(encoding="utf-8"), "keep me\n")
        self.assert_managed_link()

    def test_dangling_link_requires_force_and_is_backed_up(self):
        self.destination.parent.mkdir(parents=True)
        old_target = self.root / "missing-plugin"
        self.destination.symlink_to(old_target)
        self.assert_rejected_without_writes()
        self.assert_success(self.install("--force"))
        backups = list(self.destination.parent.glob("dev-workflow.bak.*"))
        self.assertEqual(len(backups), 1)
        self.assertTrue(backups[0].is_symlink())
        self.assertEqual(os.readlink(backups[0]), str(old_target))
        self.assert_managed_link()

    def test_non_directory_parent_is_rejected_even_with_force(self):
        self.config_dir.mkdir(parents=True)
        (self.config_dir / "plugins").write_text("not a directory\n", encoding="utf-8")
        for args in ((), ("--force",)):
            with self.subTest(args=args):
                self.assert_rejected_without_writes(*args)

    def test_missing_manifest_is_rejected_before_writes(self):
        (self.repo / "plugin" / "plugin.json").unlink()
        self.assert_rejected_without_writes()

    def test_unknown_option_is_rejected_before_writes(self):
        self.assert_rejected_without_writes("--unknown")


if __name__ == "__main__":
    unittest.main(verbosity=2)
