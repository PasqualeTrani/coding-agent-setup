"""Exercise the Make commands against two independent clones and a bare origin."""

import os
from pathlib import Path
import pty
import select
import shlex
import shutil
import subprocess
import tempfile
import time
import unittest

from test_commit_controls import CONFIG, ROOT, set_fixture_version


class Workflow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.origin = root / "origin.git"
        self.repo = root / "working clone"
        self.peer = root / "second clone"
        self.env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_AUTHOR_NAME": "Developer", "GIT_AUTHOR_EMAIL": "dev@example.invalid",
                    "GIT_COMMITTER_NAME": "Developer", "GIT_COMMITTER_EMAIL": "dev@example.invalid"}
        self.git("init", "--bare", "-b", "main", self.origin, cwd=root)
        self.git("clone", self.origin, self.repo, cwd=root)
        for name in (*CONFIG, "Makefile", "scripts/workflow.py", "scripts/workflow_git.py"):
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, path)
        # Release expectations are independent of the host project's current version.
        set_fixture_version(self.repo, "0.0.0")
        (self.repo / ".starter-tools").symlink_to(ROOT / ".starter-tools")
        self.git("add", ".")
        self.git("commit", "-m", "chore: configure workflow")
        self.git("push", "-u", "origin", "main")
        self.git("clone", self.origin, self.peer)
        # Most cases need fast, observable Git hooks. The release test below
        # installs and runs the full pinned project controls in this clone.
        self.hooks = self.repo / ".git/hooks"
        self.hook(self.hooks / "pre-commit", 'echo checked >> "$(git rev-parse --git-path checks)"')
        self.hook(self.hooks / "commit-msg", 'exec .starter-tools/bin/cz check --commit-msg-file "$1"')

    def command(self, *args, cwd=None, success=True):
        result = subprocess.run(args, cwd=cwd or self.repo, env=self.env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        self.assertEqual(success, result.returncode == 0, result.stdout)
        return result.stdout.strip()

    def git(self, *args, **kwargs):
        return self.command("git", *args, **kwargs)

    def make(self, *args, **kwargs):
        return self.command("make", *args, **kwargs)

    def remote(self, *args):
        return self.git(*args, cwd=self.origin)

    def assert_integration_merge(self, source, target, base, tip):
        merge = f"{target}^"
        self.assertEqual([base, tip], self.remote("show", "-s", "--format=%P", merge).split())
        self.assertEqual(f"chore: merge {source} into {target}", self.remote("show", "-s", "--format=%s", merge))

    def hook(self, path, body):
        path.write_text("#!/bin/sh\nset -eu\n" + body + "\n")
        path.chmod(0o755)

    def work(self, message="feat: add items"):
        self.make("new_branch", "feat/items")
        (self.repo / "items").write_text("first\n")
        self.make("commit-push", "m=" + message)
        return self.git("rev-parse", "HEAD")

    def peer_commit(self, name, value):
        (self.peer / name).write_text(value)
        self.git("add", name, cwd=self.peer)
        self.git("commit", "-m", "fix: update " + name, cwd=self.peer)
        return self.git("rev-parse", "HEAD", cwd=self.peer)

    def test_branch_creation_and_preconditions(self):
        self.assertIn("make integrate", self.make())
        self.git("push", "origin", "HEAD:refs/heads/feat/taken")
        self.git("branch", "local-only")
        for name in ("bad..name", "feat/taken", "feat/taken/nested", "local-only", "quality"):
            self.make("new_branch", name, success=False)
            self.assertEqual("main", self.git("branch", "--show-current"))
        self.make("new_branch", "feat/items")
        self.make("new_branch", "nested", success=False)
        (self.repo / "draft").touch()
        self.assertIn("destination", self.make("integrate", "arbitrary", success=False))
        self.assertIn("refs/heads/quality", self.make("integrate", "quality", success=False))
        self.assertIn("make commit-push", self.make("integrate", success=False))
        self.assertEqual("?? draft", self.git("status", "--short"))

    def test_commit_push_and_tracking(self):
        self.make("new_branch", "feat/items")
        (self.repo / "draft").touch()
        self.make("commit-push", "m=invalid", success=False)
        self.assertFalse(self.remote("branch", "--list", "feat/items"))
        message = '''feat: accept "$LIMIT" and $(units)'''
        self.make("commit-push", "m=" + message)
        self.assertEqual(message, self.remote("log", "-1", "--format=%s", "feat/items"))
        self.assertEqual("origin/feat/items", self.git("rev-parse", "--abbrev-ref", "@{upstream}"))
        (self.repo / "draft").unlink()
        (self.repo / ".venv").mkdir()
        (self.repo / ".venv/ignored").touch()
        self.git("commit", "-am", "fix: delete draft")
        tip = self.git("rev-parse", "HEAD")
        self.make("commit-push")
        self.assertEqual(tip, self.remote("rev-parse", "feat/items"))
        self.assertFalse(self.git("status", "--porcelain"))

    def test_guided_commit(self):
        self.make("new_branch", "feat/items")
        (self.repo / "draft").touch()
        master, slave = pty.openpty()
        try:
            with subprocess.Popen(["make", "commit-push"], cwd=self.repo, stdin=slave, stdout=slave,
                                  stderr=slave, env={**self.env, "TERM": "dumb",
                                                     "PROMPT_TOOLKIT_NO_CPR": "1"}) as process:
                try:
                    for prompt, answer in ((b"Select the type", b""), (b"scope", b"items"),
                                           (b"imperative", b"validate input"), (b"contextual", b""),
                                           (b"BREAKING CHANGE?", b"n"), (b"Footer.", b"")):
                        output = b""
                        deadline = time.monotonic() + 10
                        while prompt not in output:
                            self.assertTrue(select.select([master], [], [], max(0, deadline - time.monotonic()))[0],
                                            f"Missing {prompt!r} in {output!r}")
                            output += os.read(master, 8192)
                        os.write(master, answer + b"\r")
                    self.assertEqual(0, process.wait(timeout=20))
                finally:
                    process.kill()
        finally:
            os.close(slave)
            os.close(master)
        self.assertEqual("fix(items): validate input", self.remote("log", "-1", "--format=%s", "feat/items"))

    def test_release_with_installed_hooks(self):
        for stage in ("pre-commit", "commit-msg"):
            (self.hooks / stage).unlink()
        self.command(str(ROOT / ".starter-tools/bin/pre-commit"), "install", "--install-hooks")
        base = self.remote("rev-parse", "main")
        tip = self.work()
        self.make("integrate")
        self.assertEqual("main", self.git("branch", "--show-current"))
        self.assertEqual(self.git("rev-parse", "HEAD"), self.remote("rev-parse", "v0.1.0"))
        self.assert_integration_merge("feat/items", "main", base, tip)
        self.assertIn('version = "0.1.0"', self.remote("show", "main:.cz.toml"))
        self.assertIn("add items", self.remote("show", "main:CHANGELOG.md"))
        self.assertFalse(self.git("branch", "--list", "feat/items"))
        self.assertFalse(self.remote("branch", "--list", "feat/items"))
        self.assertFalse(self.git("status", "--porcelain"))
        self.assertEqual(1, len(self.git("worktree", "list").splitlines()))

    def test_prerelease_channels_and_maintenance(self):
        for target, suffix in (("development", "alpha"), ("quality", "rc")):
            with self.subTest(target=target):
                self.git("switch", "main")
                self.git("push", "origin", f"HEAD:refs/heads/{target}")
                self.git("switch", target)
                for number in (1, 2):
                    base = self.remote("rev-parse", target)
                    self.make("new_branch", "maintenance")
                    (self.repo / "guide").write_text(f"Revision {number}\n")
                    self.make("commit-push", "m=docs: update guide")
                    tip = self.git("rev-parse", "HEAD")
                    self.make("integrate", target)
                    self.assert_integration_merge("maintenance", target, base, tip)
                    tag = f"v0.0.1-{suffix}.{number}"
                    self.assertEqual(self.remote("rev-parse", tag), self.remote("rev-parse", target))
                    self.assertIn(tag, self.remote("show", f"{target}:CHANGELOG.md"))

    def test_conflict_resolution_and_retry(self):
        self.work()
        theirs = self.peer_commit("items", "other\n")
        self.git("push", cwd=self.peer)
        self.assertIn("Resolve conflicts", self.make("integrate", success=False))
        self.assertEqual("feat/items", self.git("branch", "--show-current"))
        (self.repo / "unrelated").touch()
        self.assertIn("git add", self.make("commit-push", success=False))
        self.assertIn("?? unrelated", self.git("status", "--short"))
        (self.repo / "items").write_text("resolved\n")
        self.git("add", "items")
        self.make("commit-push", "m=fix: reconcile items")
        resolved = self.git("rev-parse", "HEAD")
        self.assertEqual(theirs, self.git("rev-parse", "HEAD^2"))
        self.make("integrate")
        self.assertEqual("resolved", self.remote("show", "main:items"))
        self.assert_integration_merge("feat/items", "main", theirs, resolved)

    def test_work_from_a_release_candidate_integrates_as_alpha_on_development(self):
        self.git("push", "origin", "main:quality", "main:development")
        self.work()
        self.make("integrate", "quality")
        self.make("new_branch", "maintenance")
        (self.repo / "guide").touch()
        self.make("commit-push", "m=docs: explain items")
        self.make("integrate", "development")
        self.assertEqual(self.remote("rev-parse", "development"), self.remote("rev-parse", "v0.1.1-alpha.1"))

    def test_existing_tag_rejects_the_whole_release(self):
        self.work()
        original = self.remote("rev-parse", "main")
        self.git("tag", "v0.1.0", "main")
        self.git("push", "origin", "refs/tags/v0.1.0")
        self.make("integrate", success=False)
        self.assertEqual(original, self.remote("rev-parse", "main"))
        self.assertEqual(original, self.remote("rev-parse", "v0.1.0"))
        self.assertEqual("feat/items", self.git("branch", "--show-current"))

    def test_release_hook_rejection_preserves_source_and_destination(self):
        tip = self.work()
        original = self.remote("rev-parse", "main")
        self.hook(self.hooks / "commit-msg", '! grep -q "^chore(release):" "$1"')
        self.make("integrate", success=False)
        self.assertEqual(tip, self.remote("rev-parse", "feat/items"))
        self.assertEqual(original, self.remote("rev-parse", "main"))
        self.assertFalse(self.remote("tag"))
        self.assertEqual("feat/items", self.git("branch", "--show-current"))
        self.assertEqual(1, len(self.git("worktree", "list").splitlines()))

    def test_pre_commit_can_reject_integration_merge(self):
        tip = self.work()
        base = self.remote("rev-parse", "main")
        self.hook(self.hooks / "pre-commit",
                  'if git rev-parse -q --verify MERGE_HEAD; then echo "merge rejected"; exit 1; fi')
        self.assertIn("merge rejected", self.make("integrate", success=False))
        self.assertEqual(base, self.remote("rev-parse", "main"))
        self.assertEqual(tip, self.remote("rev-parse", "feat/items"))
        self.assertFalse(self.remote("tag"))

    def test_destination_race_rejects_atomic_push_and_can_retry(self):
        self.work()
        newer = self.peer_commit("counts", "other\n")
        self.hook(self.hooks / "pre-push",
                  'if grep -q " refs/tags/" ; then\n'
                  '  unset $(git rev-parse --local-env-vars)\n'
                  f'  git -C {shlex.quote(str(self.peer))} push origin main\nfi')
        self.make("integrate", success=False)
        self.assertEqual(newer, self.remote("rev-parse", "main"))
        self.assertFalse(self.remote("tag"))
        self.assertEqual("feat/items", self.git("branch", "--show-current"))
        (self.hooks / "pre-push").unlink()
        self.make("integrate")
        self.assertEqual("other", self.remote("show", "v0.1.0:counts"))
        self.assertEqual("first", self.remote("show", "v0.1.0:items"))

    def test_cleanup_retry_and_concurrent_source_update(self):
        tip = self.work()
        self.git("fetch", "origin", cwd=self.peer)
        self.git("switch", "feat/items", cwd=self.peer)
        later = self.peer_commit("more", "later\n")
        # Advance the remote after the cleanup push has read its advertised refs.
        self.hook(self.hooks / "pre-push",
                  'if grep -q "^(delete) " ; then\n'
                  '  unset $(git rev-parse --local-env-vars)\n'
                  f'  git -C {shlex.quote(str(self.peer))} push origin feat/items\nfi')
        self.assertIn("finish cleanup", self.make("integrate", success=False))
        self.assertEqual("main", self.git("branch", "--show-current"))
        self.assertEqual(later, self.remote("rev-parse", "feat/items"))
        published = self.remote("rev-parse", "main")
        self.make("integrate")
        self.assertEqual(later, self.remote("rev-parse", "feat/items"))
        self.assertEqual(tip, self.git("rev-parse", "feat/items"))
        self.assertEqual(published, self.remote("rev-parse", "main"))
        self.assertEqual("v0.1.0", self.remote("tag"))

    def test_cleanup_retry_completes_deletion(self):
        base = self.remote("rev-parse", "main")
        tip = self.work("docs: document items")
        rejecting = self.origin / "hooks/update"
        self.hook(rejecting, 'case "$1:$3" in refs/heads/feat/items:000000*) exit 1 ;; esac')
        self.make("integrate", success=False)
        released = self.remote("rev-parse", "v0.0.1")
        rejecting.unlink()
        self.make("integrate")
        self.assertEqual(released, self.remote("rev-parse", "main"))
        self.assert_integration_merge("feat/items", "main", base, tip)
        self.assertEqual("v0.0.1", self.remote("tag"))
        self.assertFalse(self.git("branch", "--list", "feat/items"))
        self.assertFalse(self.remote("branch", "--list", "feat/items"))
