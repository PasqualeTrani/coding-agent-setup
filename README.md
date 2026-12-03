# Coding agent starter

A Linux Git starter with shared agent instructions, a Codex configuration and local commit checks. GNU Make provides the developer's branch and release commands.

## Start a project

For a new GitHub or Bitbucket project, clone the empty destination repository and give your coding agent this prompt, substituting the starter URL.

> Clone `<starter-url>` into a separate directory. Follow its `.codex/skills/install-coding-controls/SKILL.md` to populate and set up this empty repository.

The skill copies the shared tools, including `scripts/`, which implements the Make commands and a commit hook. The starter's `tests/`, `README.md`, and `memory.md` stay in this repository. New projects can create their own documentation and tests.

GitHub's **Use this template** provides a full copy of the default branch, including those three items. To use that workflow, enable **Settings → Template repository**, create the project from the default branch, clone it, and run `make setup`. A private template works for accounts with read access. [GitHub template guide](https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-repository-from-a-template)

For Codex, start a session at the project root after copying the files and trust the project and its hook when prompted. The `project` permission profile allows workspace edits and network access, routes eligible approvals to automatic review, and denies access to the root `.env` file. Check for a legacy `sandbox_mode` in your personal configuration or launch options if Codex selects a different sandbox. [Codex permissions](https://learn.chatgpt.com/docs/permissions)

## Local setup

Run once per clone from the repository root.

```sh
make setup
```

Use Linux on x86-64 or ARM64 with Git, GNU Make, Python 3.11 or newer, and either `uv` or Python's `venv` and `pip` support. The Codex secret-file hook uses the system interpreter at `/usr/bin/python3`. On Debian or Ubuntu with a suitable Python, the base packages are `git make python3 python3-venv`. The initial installation needs network access.

Setup installs pinned pre-commit, Commitizen and Qlty CLIs in the ignored `.starter-tools/` directory, verifies the Qlty release checksum, downloads the configured plugins, and registers the `pre-commit` and `commit-msg` hooks. Git finds the tools from a fresh shell. Rerun the same command after changing a tool pin or after an interrupted installation.

The pre-commit stage checks staged files for secrets, invalid TOML, YAML errors, and Markdown issues. Review and stage any Markdown formatting fixes before retrying. In supported application languages, the configured thresholds are 15 for function complexity and 12 lines for identical blocks (both block commits), and 50 for file complexity and 12 lines for similar blocks (both warnings). The commit-msg stage requires Conventional Commits.

To verify changes to the starter itself, run `python3 -m unittest discover -s tests` after setup. These tests run real hooks and release commands against disposable repositories and local remotes.

## Developer Git workflow

The release commands use a writable `origin` remote with atomic push support. In an empty clone, create and push the starter's initial commit on `main` with `make commit-push m="chore: initialize project"` before creating a work branch. In a template-created project, GitHub supplies the initial commit.

| Command | Result |
| --- | --- |
| `make new_branch feat/search` | Create and switch to a work branch from the current local tip of `main`, `quality`, or `development`. |
| `make commit-push` | Stage changes, prompt with Commitizen if a commit is needed, and push the current branch to `origin`. Supply `m="feat: add search"` to provide the message directly. |
| `make integrate` or `make integrate main` | Merge the current work branch into `main`, update the version and changelog, and publish the stable tag. |
| `make integrate quality` or `make integrate development` | Integrate into the named destination and publish a release candidate or alpha respectively. |

Create optional release branches from the project's `main` and push them to `origin` before their first use. Commitizen stores the version in `.cz.toml`, starting at `0.0.0`. Integration publishes the destination and its matching `v<version>` tag together, then removes the integrated work branch if it still points at the published work. If integration reports a conflict, resolve and stage it on the work branch, run `make commit-push`, then repeat the same integration command. Repeating an interrupted cleanup resumes the original release.
