"""Adapt one native PreToolUse event to the starter's embedded Codex policy."""

import json
import subprocess
import sys


# These tools edit exactly one file. Their replacement text can mention any filename.
EDIT_TARGETS = {
    "claude": {"Write": "file_path", "Edit": "file_path", "NotebookEdit": "notebook_path"},
    "antigravity": {"write_file": "Path", "edit_file": "Path"},
    "kiro": dict.fromkeys(("write_file", "edit_file", "fs_write", "fs_append", "str_replace"), "path"),
}
REQUIRED_INPUTS = {
    "claude": {"Read": "file_path", "Bash": "command"},
    "antigravity": {"read_file": "Path", "run_command": "CommandLine"},
    "kiro": {"read_file": "path", "execute_bash": "command"},
}


def arguments_to_check(agent, name, arguments):
    if not isinstance(arguments, dict):
        raise ValueError("Invalid tool arguments")
    target = EDIT_TARGETS[agent].get(name)
    field = target or REQUIRED_INPUTS[agent].get(name)
    if field:
        value = arguments[field]
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Missing tool argument")
    if target:
        return [arguments[target]]
    return arguments


def codex_event(agent, event):
    if agent == "antigravity":
        trigger = event["hookEventName"]
        call = event["toolCall"]
        name, arguments = call["name"], call["args"]
    else:
        trigger = event["hook_event_name"]
        name, arguments = event["tool_name"], event["tool_input"]
    if trigger != "PreToolUse" or not isinstance(name, str) or not name.strip():
        raise ValueError("Invalid tool event")
    # Native tools, including third-party tools called apply_patch, have their own
    # argument formats. Only Codex itself supplies its patch-header contract.
    return {"hook_event_name": trigger, "tool_name": f"{agent}/{name}",
            "tool_input": arguments_to_check(agent, name, arguments)}


def main(agent, policy):
    try:
        event = codex_event(agent, json.load(sys.stdin))
    except (ValueError, KeyError, TypeError):
        print("Invalid pre-tool hook input.", file=sys.stderr)
        return 2
    result = subprocess.run(
        ["/bin/sh", "-c", policy], input=json.dumps(event), text=True, stdout=subprocess.DEVNULL,
    )
    return result.returncode


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
