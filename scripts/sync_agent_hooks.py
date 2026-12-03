"""Refresh the portable hook commands after editing the adapter or Codex policy."""

import argparse
import json
from pathlib import Path
import shlex
import shutil
import sys
import tempfile
import tomllib


ROOT = Path(__file__).resolve().parents[1]
HOOK_ID = "protect-project-secret"
STATUS = "Check access to the project secret file"
CONFIGS = {
    "claude": ".claude/settings.json",
    "antigravity": ".agents/hooks.json",
    "kiro": f".kiro/hooks/{HOOK_ID}.json",
}


def native_command(agent, adapter, policy):
    # Both programs are part of the trusted hook, even after the agent changes directory.
    command = shlex.join(["/usr/bin/python3", "-I", "-c", adapter, agent, policy])
    if agent == "antigravity":
        # Google's "allow" continues the normal authorization flow. "deny" must be JSON.
        return (f"if {command}; then\n"
                "  printf '%s\\n' '{\"decision\":\"allow\"}'\n"
                "else\n"
                "  printf '%s\\n' '{\"decision\":\"deny\",\"reason\":\"Project secret-file guard blocked the call.\"}'\n"
                "fi")
    return f"{command} || exit 2"


def registered_hook(agent, config):
    if agent in ("codex", "claude"):
        return next(hook for group in config["hooks"]["PreToolUse"] for hook in group["hooks"]
                    if hook.get("statusMessage") == STATUS)
    if agent == "antigravity":
        group, = config[HOOK_ID]["PreToolUse"]
        hook, = group["hooks"]
        return hook
    return next(hook["action"] for hook in config["hooks"] if hook["name"] == HOOK_ID)


def sync(check):
    adapter = (ROOT / "scripts/agent_hook.py").read_text()
    codex = tomllib.loads((ROOT / ".codex/config.toml").read_text())
    policy = registered_hook("codex", codex)["command"]
    updates = {}
    for agent, filename in CONFIGS.items():
        path = ROOT / filename
        config = json.loads(path.read_text())
        hook = registered_hook(agent, config)
        command = native_command(agent, adapter, policy)
        if hook["command"] != command:
            hook["command"] = command
            updates[path] = json.dumps(config, indent=2, ensure_ascii=False) + "\n"
    if check and updates:
        stale = ", ".join(str(path.relative_to(ROOT)) for path in updates)
        sys.exit("Run python3 scripts/sync_agent_hooks.py to refresh " + stale)
    for path, content in updates.items():
        with tempfile.TemporaryDirectory(dir=path.parent) as directory:
            draft = Path(directory, path.name)
            draft.write_text(content)
            shutil.copymode(path, draft)
            draft.replace(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="report stale hooks without editing files")
    sync(parser.parse_args().check)
