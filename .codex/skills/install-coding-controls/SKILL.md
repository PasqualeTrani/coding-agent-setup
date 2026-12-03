---
name: install-coding-controls
description: Populate an empty Git clone with the reusable coding-agent starter files, or install and repair its Linux tools and Git hooks in an existing checkout.
---

# Install coding controls

## Populate an empty clone

When asked to populate an empty clone, read this skill in a separate clone of the starter. Set `project_clone` to the absolute path of the empty destination. Run this from the starter's Git root in Bash.

```bash
set -o pipefail
git archive HEAD -- . ':(top,exclude)tests' ':(top,exclude)README.md' ':(top,exclude)memory.md' |
  tar -x -C "${project_clone:?Set project_clone to the empty destination}"
```

This copies the shared scripts, configuration, skills, and dotfiles. The destination keeps its Git history, branch, and remote. Its own README, memory, and application tests can be written when the project takes shape.

## Install in the destination

1. Work from the destination Git root. A clone that already contains the starter files, including one created with GitHub's **Use this template**, starts here.
2. Check for Linux on x86-64 or ARM64, Git, GNU Make, Python 3.11 or newer, and either `uv` or Python's `venv` and `pip` support. The Codex hook uses `/usr/bin/python3`. Install missing prerequisites through the available package manager when authorized. Preserve an existing custom Git hook path and report it if it conflicts with pre-commit.
3. Run `make setup`. It installs the pinned tools, prepares the Qlty plugins and hook environments, and registers both hook stages. Rerun it after an interrupted installation or a tool-pin change.
4. Report the installed CLI versions. The developer owns initial commits, branch creation and releases. `make help` lists the available commands.

Open a new Codex session at the repository root after copying configuration into a running session. Trust the project and review the project hook when Codex prompts. Other agents can read this skill directly by path.
