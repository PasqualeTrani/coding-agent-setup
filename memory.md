# Codebase Goal

Provide a reusable Linux starter for agent-assisted Git projects.

# Instructions

- The developer runs branch, commit and release commands. Use disposable local remotes for workflow tests.
- Keep shared tooling independent of application languages, dependencies and personal filesystem paths.

# Technical Decisions and Rationale

- A single `make setup` backs the installation skill so any coding agent or developer can run it.
- Keep shared skills under `.codex/skills/`. Claude links to each skill, Antigravity scans the directory, and the Kiro `project` agent loads it as skill resources.
- Generate native hook commands from the Codex policy and the event adapter with `python3 scripts/sync_agent_hooks.py`. Embedding them binds the reviewed commands to their contents across working directories.
- The ignored `.starter-tools/` environment keeps hook and release dependencies separate from the application's environment.
- Publish the destination branch and matching release tag atomically. Keep recovery information until cleanup succeeds.
- Both creation commands record the local base separately from upstream tracking. Successful integration removes a managed development worktree together with its ignored files.

# Errors to Avoid

- Use the setup skill's filtered export for an empty clone. Keep the starter's tests, README and memory here, and preserve the destination's Git directory and remote.
- Use a selected Codex permission profile for the root secret file. Legacy sandbox settings can take precedence over that profile.
