"""Verify first-time installation, reinstallation, and the Codex secret-file hook."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import unittest

from test_commit_controls import CONFIG, ROOT, set_fixture_version


class StarterSetup(unittest.TestCase):
    def test_existing_hooks_path_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            subprocess.run(["git", "init", "-q", root], check=True)
            subprocess.run(["git", "-C", root, "config", "core.hooksPath", ".hooks"], check=True)
            (root / "scripts").mkdir()
            shutil.copyfile(ROOT / "scripts/setup.py", root / "scripts/setup.py")
            result = subprocess.run(["python3", "scripts/setup.py"], cwd=root, capture_output=True, text=True)
            self.assertNotEqual(0, result.returncode)
            self.assertIn("core.hooksPath", result.stderr)
            self.assertFalse((root / ".starter-tools").exists())
            hooks = subprocess.check_output(["git", "-C", root, "config", "core.hooksPath"], text=True)
            self.assertEqual(".hooks", hooks.strip())

    def test_setup_in_empty_and_seeded_clones(self):
        for seeded in (False, True):
            with self.subTest(seeded=seeded), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                remote = root / "origin.git"
                repo = root / "new project"
                env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                       "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
                       "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid"}

                def run(*args, cwd=repo):
                    return subprocess.check_output(args, cwd=cwd, env=env, text=True).strip()

                run("git", "init", "--bare", "-b", "main", remote, cwd=root)
                run("git", "clone", remote, repo, cwd=root)
                for name in (*CONFIG, "Makefile", "scripts/setup.py", "scripts/requirements.txt"):
                    destination = repo / name
                    destination.parent.mkdir(exist_ok=True, parents=True)
                    shutil.copyfile(ROOT / name, destination)
                if seeded:
                    set_fixture_version(repo, "2.3.4")
                    run("git", "add", ".")
                    run("git", "commit", "-m", "chore: initialize project")
                (repo / "draft.txt").write_text("local work\n")
                (repo / ".venv").mkdir()
                (repo / ".venv" / "keep").touch()
                state = run("git", "status", "--porcelain")
                refs = run("git", "for-each-ref")
                version_config = (repo / ".cz.toml").read_bytes()
                for attempt in range(2):
                    if seeded and attempt == 1:
                        # Exercise the repair path using only this disposable installation.
                        (repo / ".starter-tools/bin/qlty").chmod(0o644)
                    run("make", "setup")
                    for hook in ("pre-commit", "commit-msg"):
                        self.assertTrue(os.access(repo / ".git/hooks" / hook, os.X_OK))
                    self.assertEqual(state, run("git", "status", "--porcelain"))
                    self.assertEqual(refs, run("git", "for-each-ref"))
                    self.assertEqual(str(remote), run("git", "remote", "get-url", "origin"))
                    self.assertEqual("main", run("git", "branch", "--show-current"))
                    self.assertEqual("local work\n", (repo / "draft.txt").read_text())
                    self.assertTrue((repo / ".venv/keep").exists())
                    self.assertEqual(version_config, (repo / ".cz.toml").read_bytes())


class CodexPermissions(unittest.TestCase):
    def test_active_profile_and_trusted_hook(self):
        config = tomllib.loads((ROOT / ".codex/config.toml").read_text())
        self.assertNotIn("sandbox_mode", config)
        profile = config["permissions"][config["default_permissions"]]
        self.assertEqual(":workspace", profile["extends"])
        self.assertEqual("deny", profile["filesystem"][":workspace_roots"][".env"])
        self.assertTrue(profile["network"]["enabled"])
        command = config["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / ".env").write_text("synthetic fixture\n")
            for name, args, expected in (
                ("exec_command", {"cmd": "cat .env"}, 2),
                ("exec_command", {"cmd": "git status"}, 0),
                ("apply_patch", {"command": "*** Update File: .env"}, 2),
                ("apply_patch", {"command": "*** Update File: guide.md\n+Protect .env"}, 0),
            ):
                event = {"hook_event_name": "PreToolUse", "tool_name": name, "tool_input": args}
                result = subprocess.run(["sh", "-c", command], cwd=directory, input=json.dumps(event),
                                        capture_output=True, text=True)
                self.assertEqual(expected, result.returncode, result.stderr)
