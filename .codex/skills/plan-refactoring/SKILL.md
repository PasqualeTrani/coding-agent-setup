---
name: plan-refactoring
description: Create codebase refactoring plans following the standard seven-stage workflow, with a mandatory full test-suite baseline before planning, behavior preservation, and no changes to the test suite. Use only when the user explicitly invokes /plan-refactoring, @plan-refactoring, or explicitly asks to use this skill.
---

# Plan Refactoring

When invoked, establish a passing test baseline before producing a concrete, task-specific refactoring plan. Follow the seven stages below in order. Include relevant paths, commands, acceptance criteria, and risks. Do not begin implementation unless the user also requested execution.

## Required before planning: establish the test baseline

Inspect the current branch, working tree, repository instructions, and test configuration only as needed to identify and run the entire available test suite. Preserve existing uncommitted changes. Run the suite before drafting the refactoring plan or modifying project files; do not substitute a targeted subset.

Record:
- The branch, commit, and relevant working-tree state tested.
- The exact commands and required environment.
- The results, including passed, failed, skipped, and errored tests where reported.
- Any warnings, missing dependencies, unavailable services, or coverage limitations.

Proceed to planning only after the full suite completes successfully. Disclose existing skips; do not describe skipped or unexecuted tests as passing. If tests fail or the full suite cannot run, report the results and blockers and stop before planning or refactoring. Do not modify application code or tests to manufacture a passing baseline. Treat baseline repairs as a separate task.

Include these actual baseline results in the resulting plan. If the code or test environment changes before implementation starts, rerun the full suite to establish a current passing baseline.

## Refactoring constraints

Preserve externally observable behavior, public interfaces, and compatibility unless the user explicitly requests otherwise.

Explicitly include the following rule in the generated plan:

**Do not change the test suite. Do not add, edit, delete, rename, move, skip, disable, or weaken tests, assertions, fixtures, snapshots, test helpers, or test configuration. Do not change test discovery or execution to exclude tests. Fix regressions in the implementation, not in the tests. Preserve any test changes that already existed before this task.**

If the proposed refactoring requires test changes, identify the conflict and revise the scope to preserve the suite. If that is not possible, explain the blocker rather than silently relaxing this constraint.

## Required plan stages

1. **Inspect the selected branch.** Check the current branch and working tree before changes. Work on the branch selected by the developer. Create or switch branches only when the developer requests it. Preserve uncommitted changes and exclude unrelated work. Include the recorded baseline test results and identify the exact state they validate.

2. **Define and implement the change.** State the refactoring goal, affected users, behavior to preserve, scope, constraints, risks, assumptions, acceptance criteria, and definition of done. Trace relevant code, interfaces, data flows, existing tests, and repository precedent. List ordered implementation changes, affected paths, compatibility concerns, and exact validation commands. Prefer small, behavior-preserving steps. Explicitly require the test suite to remain unchanged.

3. **Run pre-commit checks.** Run all applicable pre-commit hooks on files changed for this task. Fix task-related failures and rerun until clean; leave unrelated files out of the checks and fixes. Ensure hooks do not introduce changes to the test suite.

4. **Run the full test suite.** Run the entire available suite using the baseline commands and a comparable environment. Fix task-related failures in the implementation and rerun until it passes. Compare results with the baseline and investigate missing tests, new skips, or changed test counts. Identify environmental failures that cannot be resolved within scope. Do not change the test suite to obtain a passing result.

5. **Start the application.** If runnable, start it after validation, fix startup failures within the refactoring constraints, and retry until it runs. Leave it running and report how to access it. If the environment prevents startup, explain why and give the exact startup command.

6. **Update project memory.** Review `memory.md` and add or revise useful, durable information in its required sections. Do not record routine progress.

7. **Hand off for review.** Inspect the final changes, confirm unrelated work remains intact, and verify that this task introduced no test-suite changes. Report baseline and final validation results, behavior-preservation evidence, and unresolved limitations. Leave all task changes uncommitted for the user to review.