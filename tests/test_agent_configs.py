"""Check the commands the CLIs actually read and the starter a new project receives."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
AGENTS = ("claude", "antigravity", "kiro")


def read_json(path):
    return json.loads(path.read_text())


def hook_command(root, agent):
    if agent == "claude":
        group, = read_json(root / ".claude/settings.json")["hooks"]["PreToolUse"]
        assert group.get("matcher", "") in ("", "*")
        action, = group["hooks"]
    elif agent == "antigravity":
        hook = read_json(root / ".agents/hooks.json")["protect-project-secret"]
        assert hook.get("enabled", True)
        group, = hook["PreToolUse"]
        assert group.get("matcher", "") in ("", "*")
        action, = group["hooks"]
    else:
        document = read_json(root / ".kiro/hooks/protect-project-secret.json")
        assert document["version"] == "v1"
        hook, = document["hooks"]
        assert hook["trigger"] == "PreToolUse" and hook.get("enabled", True)
        assert not hook.get("matcher")
        action = hook["action"]
    assert action["type"] == "command"
    return action["command"]


def event(agent, tool, arguments):
    if agent == "antigravity":
        return {"hookEventName": "PreToolUse", "toolCall": {"name": tool, "args": arguments},
                "lastUserInput": "How do we protect .env?"}
    return {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": arguments}


class ProjectHooks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.commands = {agent: hook_command(ROOT, agent) for agent in AGENTS}

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.project = Path(scratch.name)
        (self.project / ".env").write_text("only-a-test-fixture\n")
        self.cwd = self.project / "unrelated working directory"
        self.cwd.mkdir()

    def assert_decision(self, agent, raw_event, allowed, command=None):
        result = subprocess.run(
            ["/bin/sh", "-c", command or self.commands[agent]], input=raw_event, text=True,
            cwd=self.cwd, capture_output=True, timeout=10,
        )
        self.assertNotIn("only-a-test-fixture", result.stdout + result.stderr)
        if agent == "antigravity":
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual("allow" if allowed else "deny", json.loads(result.stdout)["decision"])
        else:
            self.assertEqual(0 if allowed else 2, result.returncode, result.stderr)
            self.assertEqual("", result.stdout)
            if not allowed:
                self.assertTrue(result.stderr)

    def test_native_reads_commands_and_edits(self):
        for agent, reader, writer, editor, field, shell, command, write_args, edit_args in (
            ("claude", "Read", "Write", "Edit", "file_path", "Bash", "command",
             {"content": "Protect .env"}, {"old_string": "Protect .env", "new_string": "Use .env.example"}),
            ("antigravity", "read_file", "write_file", "edit_file", "Path", "run_command", "CommandLine",
             {"Content": "Protect .env"}, {"Target": "Protect .env", "Replacement": "Use .env.example"}),
            ("kiro", "read_file", "fs_write", "str_replace", "path", "execute_bash", "command",
             {"command": "create", "file_text": "Protect .env"}, {"old_str": "Protect .env", "new_str": "Use .env.example"}),
        ):
            for tool, args, allowed in (
                (reader, {field: str(self.project / ".env")}, False),
                (reader, {field: ".env.example"}, True),
                (shell, {command: "cat ./.env"}, False),
                (shell, {command: "git status"}, True),
                (writer, {field: ".env", **write_args}, False),
                (writer, {field: ".env.example", **write_args}, True),
                (editor, {field: "guide.md", **edit_args}, True),
                (editor, {field: "nested/.env", **edit_args}, False),
                ("custom_tool", {"options": [{"name": "nested/.env"}]}, False),
                ("custom_tool", {"options": [{".env": False}]}, False),
                ("custom_tool", {"paths": [".envrc", ".env.local", "sample.env"]}, True),
            ):
                with self.subTest(agent=agent, tool=tool, args=args):
                    self.assert_decision(agent, json.dumps(event(agent, tool, args)), allowed)

    def test_invalid_events_block(self):
        for agent, read, write, shell in (("claude", "Read", "Write", "Bash"),
                                         ("antigravity", "read_file", "write_file", "run_command"),
                                         ("kiro", "read_file", "fs_write", "execute_bash")):
            wrong_trigger = event(agent, write, {})
            wrong_trigger["hookEventName" if agent == "antigravity" else "hook_event_name"] = "PostToolUse"
            for value in ("{", "null", "[]", "{}", json.dumps(wrong_trigger),
                          json.dumps(event(agent, "", {})), json.dumps(event(agent, write, [])),
                          json.dumps(event(agent, write, {"content": "missing target"})),
                          json.dumps(event(agent, read, {})), json.dumps(event(agent, shell, {}))):
                with self.subTest(agent=agent, value=value):
                    self.assert_decision(agent, value, False)

    def test_interpreter_failure_blocks_in_the_native_protocol(self):
        for agent in AGENTS:
            with self.subTest(agent=agent):
                command = self.commands[agent].replace("/usr/bin/python3", "/missing-test-interpreter", 1)
                self.assert_decision(agent, json.dumps(event(agent, "custom_tool", {})), False, command)

    def test_checked_in_commands_are_current(self):
        subprocess.run([sys.executable, ROOT / "scripts/sync_agent_hooks.py", "--check"],
                       cwd=self.cwd, check=True)

    def test_native_sandbox_and_secret_file_settings(self):
        claude = read_json(ROOT / ".claude/settings.json")
        self.assertEqual({"Read(/.env)", "Edit(/.env)"}, set(claude["permissions"]["deny"]))
        self.assertIn("Edit(/**)", claude["permissions"]["allow"])
        self.assertIn("WebFetch(domain:*)", claude["permissions"]["allow"])
        self.assertTrue(claude["sandbox"]["enabled"])
        self.assertTrue(claude["sandbox"]["failIfUnavailable"])
        self.assertFalse(claude["sandbox"]["allowUnsandboxedCommands"])
        for key in ("denyRead", "denyWrite"):
            self.assertIn("./.env", claude["sandbox"]["filesystem"][key])

        network = read_json(ROOT / ".agents/session-network.json")
        self.assertEqual({"permissions": {"allow": ["read_url(*)"]}}, network)
        kiro = read_json(ROOT / ".kiro/agents/project.json")
        self.assertEqual("project", kiro["name"])
        self.assertIn({"capability": "filesystem", "match": ["./.env"], "effect": "deny"},
                      kiro["permissions"]["rules"])
        self.assertIn({"capability": "filesystem", "match": ["./**"], "effect": "allow"},
                      kiro["permissions"]["rules"])
        sandbox = read_json(ROOT / ".kiro/settings/sandbox.json")
        self.assertEqual({"enabled": True, "fsMode": "block", "networkAccess": "DEFAULT_ALLOWED"}, sandbox)


class StarterExport(unittest.TestCase):
    def test_skills_instructions_and_hooks_survive_the_filtered_export(self):
        with tempfile.TemporaryDirectory() as temp:
            starter = Path(temp, "starter checkout")
            destination = Path(temp, "new project")
            starter.mkdir()
            destination.mkdir()
            for folder in (".codex/skills", ".claude/skills"):
                shutil.copytree(ROOT / folder, starter / folder, symlinks=True)
            for name in ("AGENTS.md", "AGENT_SETUP.md", "README.md", "memory.md", ".codex/config.toml",
                         ".claude/CLAUDE.md", ".claude/settings.json", ".agents/skills.json", ".agents/hooks.json",
                         ".agents/session-network.json", ".kiro/agents/project.json", ".kiro/settings/sandbox.json",
                         ".kiro/hooks/protect-project-secret.json", "scripts/agent_hook.py", "scripts/sync_agent_hooks.py"):
                (starter / name).parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(ROOT / name, starter / name)
            env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
            subprocess.run(["git", "init", "-q"], env=env, cwd=starter, check=True)
            subprocess.run(["git", "add", "."], env=env, cwd=starter, check=True)
            subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                            "commit", "-qm", "test fixture"], env=env, cwd=starter, check=True)
            skill = starter / ".codex/skills/install-coding-controls/SKILL.md"
            export = skill.read_text().split("```bash\n", 1)[1].split("\n```", 1)[0]
            subprocess.run(["bash", "-eu", "-c", export], cwd=starter, check=True,
                           env={**env, "project_clone": str(destination)})
            project = destination.rename(Path(temp, "relocated project"))
            self.assertTrue((project / "AGENT_SETUP.md").is_file())
            self.assertFalse((project / "README.md").exists())
            self.assertFalse((project / "memory.md").exists())
            for agent in AGENTS:
                self.assertEqual(hook_command(ROOT, agent), hook_command(project, agent))
            self.assert_shared_resources(project)
            self.assert_hook_refresh(project)

    def assert_hook_refresh(self, project):
        sync = [sys.executable, project / "scripts/sync_agent_hooks.py"]
        subprocess.run([*sync, "--check"], cwd=project.parent, check=True)
        path = project / ".claude/settings.json"
        config = read_json(path)
        config["env"] = {"STARTER_TEST": "keep"}
        config["hooks"]["PreToolUse"][0]["hooks"][0]["command"] = "exit 2"
        stale = json.dumps(config)
        path.write_text(stale)
        check = subprocess.run([*sync, "--check"], cwd=project.parent, capture_output=True, text=True)
        self.assertNotEqual(0, check.returncode)
        self.assertIn(".claude/settings.json", check.stderr)
        self.assertEqual(stale, path.read_text())
        subprocess.run(sync, cwd=project.parent, check=True)
        self.assertEqual("keep", read_json(path)["env"]["STARTER_TEST"])
        self.assertEqual(hook_command(ROOT, "claude"), hook_command(project, "claude"))

    def assert_shared_resources(self, project):
        canonical = {p.resolve() for p in (project / ".codex/skills").glob("*/SKILL.md")}
        self.assertTrue(canonical)
        claude = project / ".claude"
        self.assertEqual(canonical, {p.resolve() for p in (claude / "skills").glob("*/SKILL.md")})
        instructions = (project / "AGENTS.md").resolve()
        imported = (claude / "CLAUDE.md").read_text().strip()
        self.assertTrue(imported.startswith("@"))
        self.assertEqual(instructions, (claude / imported[1:]).resolve())

        entry, = read_json(project / ".agents/skills.json")["entries"]
        self.assertEqual(canonical, {p.resolve() for p in (project / entry["path"]).glob("*/SKILL.md")})
        resources = read_json(project / ".kiro/agents/project.json")["resources"]
        self.assertIn("file://AGENTS.md", resources)
        pattern, = [r.removeprefix("skill://") for r in resources if r.startswith("skill://")]
        self.assertEqual(canonical, {p.resolve() for p in project.glob(pattern)})
