---
name: plan-cleaning
description: Create a repository cleanup plan for removing unused files and code. Use only when the user explicitly invokes @plan-cleaning or asks to use this skill. Run the full test suite before drafting the plan, record its baseline results, and keep the test suite unchanged.
---

# Plan Repository Cleaning

When invoked, create a concrete, task-specific plan to identify and remove unused repository files and code. Follow the seven stages below in order. Do not begin cleanup unless the user also requested execution.

## Baseline test gate

Before analyzing cleanup candidates or drafting the plan, do only the read-only inspection needed to find the repository’s documented full test-suite command and any required setup. Run the entire available test suite and record the exact command and results for the plan.
Proceed to draft the plan only if the baseline suite passes. If any test fails, record the failing command and results, leave the repository unchanged, and report that a passing baseline is needed before a cleanup plan can be prepared.
Do not edit, delete, weaken, skip, or otherwise change test files, test configuration, fixtures, snapshots, or other parts of the test suite. Keep the test suite unchanged throughout any later cleanup execution. If cleanup causes a test failure, revise or revert the cleanup change rather than changing the tests.

## Seven-stage plan

1. **Inspect and prepare the branch.** Check the current branch and working tree before changes. Create a dedicated task branch unless already on the intended branch; reuse it when resuming work or revising the plan. Preserve uncommitted changes and exclude unrelated work. Identify cleanup candidates only after the baseline test gate passes.
2. **Define and implement the change.** State the cleanup goal, users, visible behavior, scope, constraints, risks, assumptions, acceptance criteria, and definition of done. Include the baseline test command and passing results. Trace candidate files and code through references, imports, build configuration, runtime behavior, generated outputs, documentation, and repository history where useful. Distinguish confirmed-unused items from uncertain candidates; do not recommend removal without evidence. List ordered cleanup changes, affected paths, compatibility concerns, and exact validation commands. Explicitly exclude all test-suite changes.
3. **Run pre-commit checks.** Run all applicable pre-commit hooks on files changed for this task. Fix task-related failures and rerun until clean; leave unrelated files out of the checks and fixes. Do not modify test-suite files to satisfy hooks.
4. **Run the full test suite.** Run the entire available suite after cleanup, using the same suite identified for the baseline where applicable. Require it to pass without changing the test suite. Fix task-related failures in the cleanup changes and rerun until it passes. Identify pre-existing or environmental failures that cannot be resolved within scope.
5. **Start the application.** If runnable, start it after validation, fix startup failures caused by the cleanup, and retry until it runs. Leave it running and report how to access it. If the environment prevents startup, explain why and give the exact startup command.
6. **Update project memory.** Review `memory.md` and add or revise useful, durable information in its required sections. Do not record routine progress.
7. **Hand off for review.** Inspect the final changes, confirm unrelated work remains intact, confirm the test suite is unchanged, report baseline and final validation results, and leave all task changes uncommitted for the user to review.
