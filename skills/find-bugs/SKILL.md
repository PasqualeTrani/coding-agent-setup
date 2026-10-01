---
name: find-bugs
description: Proactively search a codebase for bugs and produce a task-specific, seven-stage fix plan backed by tests. Use only when the user explicitly invokes /find-bugs or asks to use this skill.
---

# Find Bugs

When invoked, inspect the repository, run the full test suite to record a baseline, then proactively investigate likely bugs. Write focused tests for suspected bugs and run them. Keep these diagnostic tests separate from the test suite until the plan is made. Distinguish confirmed bugs from suspicions and baseline failures. Do not fix bugs or begin implementation.

Produce a concrete plan using these seven stages, in this order. Include relevant paths, commands, acceptance criteria, and risks. If a diagnostic test fails, make adding it to the test suite the first action in the plan, before the seven stages.

1. **Inspect and prepare the branch.** Check the current branch and working tree before changes. Create a dedicated task branch unless already on the intended branch; reuse it when resuming work or revising the plan. Preserve uncommitted changes and exclude unrelated work.
2. **Define and implement the change.** State the bug, affected users and visible behavior, scope, constraints, risks, assumptions, acceptance criteria, and definition of done. Trace relevant code, interfaces, data flows, tests, and repository precedent. List ordered changes, affected paths, compatibility concerns, and exact validation commands. Explain how each confirmed bug will be fixed and how its regression test will pass.
3. **Run pre-commit checks.** Run all applicable pre-commit hooks on files changed for this task. Fix failures and rerun until clean; leave unrelated files out of the checks and fixes.
4. **Run the full test suite.** Run the entire available suite. Fix task-related failures and rerun until it passes. Identify pre-existing or environmental failures that cannot be resolved within scope.
5. **Start the application.** If runnable, start it after validation, fix startup failures, and retry until it runs. Leave it running and report how to access it. If the environment prevents startup, explain why and give the exact startup command.
6. **Update project memory.** Review `memory.md` and add or revise useful, durable information in its required sections. Do not record routine progress.
7. **Hand off for review.** Inspect the planned changes, confirm unrelated work remains intact, report baseline and diagnostic test results, and leave all task changes uncommitted for the user to review.
