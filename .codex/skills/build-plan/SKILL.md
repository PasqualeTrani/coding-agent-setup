---
name: build-plan
description: Create implementation plans that follow the required seven-stage workflow for inspecting the developer-selected branch, implementing changes, running impact-based tests and pre-commit checks, starting the application, updating memory.md, and handing off uncommitted work. Use only when the user explicitly invokes @build-plan or explicitly asks to use this skill.
---

# Build Plan

When invoked, inspect the repository and produce a concrete, task-specific implementation plan with these seven stages in this order. Include relevant paths, commands, acceptance criteria, and risks. Do not begin implementation unless the user also requested execution.

1. **Inspect the selected branch.** Check the current branch and working tree before changes. Work on the branch selected by the developer. Create or switch branches only when the developer requests it. Preserve uncommitted changes and exclude unrelated work.
2. **Define and implement the change.** State the goal, users, visible behavior, scope, constraints, risks, assumptions, acceptance criteria, and definition of done. Trace relevant code, interfaces, data flows, tests, and repository precedent. List ordered implementation changes, affected paths, compatibility concerns, and exact validation commands.
3. **Run selected tests.** Run new or modified tests and existing tests covering directly or indirectly affected functionality. Explain the selection briefly. Fix task-related failures and rerun relevant tests until they pass. Run the full suite only when explicitly requested, the impact is system-wide, or affected functionality cannot be reliably delimited. Documentation- or instruction-only changes require relevant validation, not application tests.
4. **Run pre-commit checks and reconcile validation.** Once selected tests pass, run all applicable pre-commit hooks on task files, preserving configured global checks. Fix task-related failures and rerun hooks until clean. After manual or automatic corrections that may affect behavior, rerun affected tests, expanding the selection if needed, then rerun hooks. Formatting-only or other demonstrably non-behavioral corrections do not require test reruns. Repeat until both tests and hooks pass and no later change invalidates their results.
5. **Start the application.** If runnable, start it after validation, fix startup failures, and retry until it runs. Leave it running and report how to access it. If the environment prevents startup, explain why and give the exact startup command.
6. **Update project memory.** Review `memory.md` and add or revise useful, durable information in its required sections. Do not record routine progress.
7. **Hand off for review.** Inspect the final changes, confirm unrelated work remains intact, and report validation scope, commands, and results. Distinguish pre-existing or environmental failures from regressions. Ensure subsequent changes have not invalidated validation results. Leave all task changes uncommitted for the user to review.
