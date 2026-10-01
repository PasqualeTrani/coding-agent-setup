---
name: build-plan
description: Create implementation plans that follow the required seven-stage workflow for inspecting and preparing a task branch, implementing changes, running pre-commit checks and the full test suite, starting the application, updating memory.md, and handing off uncommitted work. Use only when the user explicitly invokes @build-plan or explicitly asks to use this skill.
---

# Build Plan

When invoked, inspect the repository and produce a concrete, task-specific implementation plan with these seven stages in this order. Include relevant paths, commands, acceptance criteria, and risks. Do not begin implementation unless the user also requested execution.

1. **Inspect and prepare the branch.** Check the current branch and working tree before changes. Create a dedicated task branch unless already on the intended branch; reuse it when resuming work or revising the plan. Preserve uncommitted changes and exclude unrelated work.
2. **Define and implement the change.** State the goal, users, visible behavior, scope, constraints, risks, assumptions, acceptance criteria, and definition of done. Trace relevant code, interfaces, data flows, tests, and repository precedent. List ordered implementation changes, affected paths, compatibility concerns, and exact validation commands.
3. **Run pre-commit checks.** Run all applicable pre-commit hooks on files changed for this task. Fix failures and rerun until clean; leave unrelated files out of the checks and fixes.
4. **Run the full test suite.** Run the entire available suite. Fix task-related failures and rerun until it passes. Identify pre-existing or environmental failures that cannot be resolved within scope.
5. **Start the application.** If runnable, start it after validation, fix startup failures, and retry until it runs. Leave it running and report how to access it. If the environment prevents startup, explain why and give the exact startup command.
6. **Update project memory.** Review `memory.md` and add or revise useful, durable information in its required sections. Do not record routine progress.
7. **Hand off for review.** Inspect the final changes, confirm unrelated work remains intact, report validation results, and leave all task changes uncommitted for the user to review.
