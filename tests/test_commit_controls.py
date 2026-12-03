"""Exercise the installed hooks with real commits, outside the developer's clone."""

import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CONFIG = (
    ".pre-commit-config.yaml", ".cz.toml", ".markdownlint.json", ".yamllint.yaml",
    ".gitignore", ".qlty/.gitignore", ".qlty/qlty.toml", "scripts/check_smells.py",
)
VALID = "fix(items): reject duplicate items"


def set_fixture_version(repo, version):
    config = repo / ".cz.toml"
    text = re.sub(r'^version = "[^"]+"$', f'version = "{version}"', config.read_text(),
                  count=1, flags=re.MULTILINE)
    config.write_text(text)


def calculation(lines=12):
    steps = [f"    value = (value + {n}) * (value - {n})" for n in range(lines - 2)]
    return "\n".join(["def total(value):", *steps, "    return value", ""])


class CommitControls(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name)
        for name in CONFIG:
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, path)
        self.git("init", "-q")
        self.git("config", "user.name", "Hook Test")
        self.git("config", "user.email", "hooks@example.invalid")
        self.git("add", "--", *CONFIG)
        self.git("commit", "-qm", "chore: add controls")
        (self.repo / ".starter-tools").symlink_to(ROOT / ".starter-tools", target_is_directory=True)
        self.command(str(ROOT / ".starter-tools/bin/pre-commit"), "install", "--install-hooks")

    def command(self, *args, success=True):
        result = subprocess.run(
            args, cwd=self.repo,
            env={**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"},
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        self.assertEqual(result.returncode == 0, success, result.stdout)
        return result.stdout

    def git(self, *args, success=True):
        return self.command("git", *args, success=success)

    def stage(self, name, content):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        self.git("add", "--", name)
        return path

    def commit(self, message=VALID, *, success=True):
        return self.git("commit", "--allow-empty", "--allow-empty-message", "-m", message,
                        success=success)

    def test_conventional_messages(self):
        self.commit()
        for message in ("update items", "Merge branch 'items'", "fixup! " + VALID, ""):
            with self.subTest(message=message):
                output = self.commit(message, success=False)
                self.assertRegex(output, r"commitizen check\.*Failed")

    def test_invalid_configuration(self):
        for name, content, rule in (
            ("duplicate.yml", "items: 1\nitems: 2\n", "key-duplicates"),
            ("broken.yaml", "items: [\n", "syntax"),
            ("broken.toml", "items = [\n", "check-toml"),
        ):
            with self.subTest(name=name):
                self.stage(name, content)
                self.assertIn(rule, self.commit(success=False))
                self.git("restore", "--staged", "--", name)

    def test_credential_in_extensionless_config_file(self):
        self.stage("config/credentials", "token = ghp_" + "abcd01234" * 4 + "\n")
        self.assertIn("gitleaks", self.commit(success=False).lower())

    def test_markdown_diagnostics(self):
        self.stage("guide.md", "# Guide\n\n### Items\n\n[select an item]()\n")
        output = self.commit(success=False)
        self.assertIn("MD001", output)
        self.assertIn("MD042", output)

    def test_partially_staged_markdown(self):
        original = "# Guide\n\n" + "A long paragraph. " * 12 + "\n\n## Items\n\nFirst draft.\n"
        name = "item guide.md"
        path = self.stage(name, original)
        self.commit()
        staged = original.replace("# Guide", "#  Item guide")
        corrected = original.replace("# Guide", "# Item guide")
        self.stage(name, staged)
        path.write_text(staged.replace("First draft.", "Private draft."))
        self.assertIn("files were modified by this hook", self.commit(success=False))
        self.assertEqual(self.git("show", ":" + name), staged)
        with_draft = corrected.replace("First draft.", "Private draft.")
        self.assertEqual(path.read_text(), with_draft)
        # Stage only the reviewed fix while preserving the separate draft.
        self.stage(name, corrected)
        path.write_text(with_draft)
        self.commit()
        self.assertEqual(corrected, self.git("show", "HEAD:" + name))
        self.assertIn("Private draft.", path.read_text())

    def test_function_complexity_blocks(self):
        source = "def score(x):\n"
        for n in range(15):
            source += f"    if x == {n}:\n        return {n}\n"
        self.stage("score.py", source)
        self.assertIn("error: score.py:1: qlty:function-complexity", self.commit(success=False))

    def test_file_complexity_warns(self):
        source = "\n".join(f"def score_{n}(x):\n    if x:\n        return {n}\n" for n in range(50))
        self.stage("many.py", source)
        self.assertIn("warning: many.py:1: qlty:file-complexity", self.commit())

    def test_identical_code_from_unchanged_file(self):
        self.stage("items.py", calculation())
        self.commit()
        self.stage("new items.py", calculation())
        self.assertIn("error: new items.py:1: qlty:identical-code", self.commit(success=False))

    def test_similar_code_warns(self):
        self.stage("items.py", calculation())
        self.commit()
        self.stage("counts.py", calculation().replace("value", "count").replace("total", "counts"))
        self.assertIn("warning: counts.py:1: qlty:similar-code", self.commit())

    def test_untracked_copy_does_not_block_staged_code(self):
        (self.repo / "scratch.py").write_text(calculation())
        self.stage("items.py", calculation())
        self.commit()

    def test_short_copies_and_repeated_tests_pass(self):
        # Distinct modules share only the 11-line function.
        self.stage("items.py", "import math\n\n" + calculation(11))
        self.stage("legacy.py", calculation(11) + "\n__all__ = ['total']\n")
        self.stage("tests/test_items.py", calculation())
        self.stage("tests/test_counts.py", calculation())
        self.assertNotIn("qlty:similar-code", self.commit())


if __name__ == "__main__":
    unittest.main()
