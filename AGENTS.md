# Engineering Workflow

## Core Operating Loop

1. Read `memory.md` at the start of every task when it exists.
2. Inspect the repository before deciding. Review relevant guidance, code, callers, tests, configuration, history, and current changes.
3. Treat the repository as the source of truth and preserve unrelated user changes.
4. Make technical decisions independently using repository conventions and sound engineering judgment. Communicate consequential decisions and tradeoffs to the user.
5. Treat the user as knowledgeable about the product but not necessarily technical. Ask only about product intent, business rules, expected behavior, destructive actions, or material scope changes that cannot be resolved from the repository. Frame questions around outcomes and product logic, not implementation details.
6. Work on the branch the developer selected and leave changes uncommitted. The developer runs the Make commands that create branches, commit, push, integrate, and release. Exercise these commands only in disposable repositories when testing the workflow.

## Language

- Write all repository content exclusively in English, including source code, identifiers, comments, documentation, tests, configuration, scripts, plans, and `memory.md`.
- Conduct technical analysis and maintain working notes in English.
- If the user writes in another language, reply in that language while keeping all repository content in English.
- Use non-English repository content only when it is an explicit product requirement, such as localization resources or language-specific test data.

## Project Memory

`memory.md` holds concise, durable context for future work. Read it at the start of each task. Create or update it when the work reveals a lasting constraint, instruction, decision, or lesson. Do not use it as a progress log or store secrets.

Use these four top-level sections, in this order:

1. `# Codebase Goal` — A very short overview of what the codebase does.
2. `# Instructions` — Durable project constraints and conventions to follow.
3. `# Technical Decisions and Rationale` — Consequential decisions that still apply, with a brief explanation of why they were made.
4. `# Errors to Avoid` — Specific mistakes, incorrect assumptions, or failed approaches that future work should not repeat.

Keep entries short and actionable. Update or remove entries when they become outdated. Do not create a `logbook.md` or record routine task summaries in `memory.md`.

## Write Clean, Simple Code

- Prefer direct code and the smallest design that remains clear and easy to change.
- Give each function, class, and module one responsibility and one level of abstraction.
- Use names that reveal intent, domain meaning, and side effects.
- Keep interfaces small and related behavior together.
- Avoid duplication, speculative abstractions, flag arguments, magic values, deep nesting, and hidden coupling.
- Make errors, null cases, boundaries, state transitions, and resource ownership explicit.
- Encapsulate third-party integrations and trust boundaries.
- Use comments to explain reasons, constraints, and non-obvious consequences.

## Test Relentlessly

- Treat tests as executable evidence and testability as a design constraint.
- Add or update tests for every behavior change. For bugs, first add a regression test that fails for the expected reason.
- Cover normal behavior, failures, boundaries, regressions, state transitions, and relevant security cases.
- Keep tests readable, independent, deterministic, and meaningful.
- Run new or modified tests and existing tests covering directly or indirectly affected functionality. Explain the selection briefly.
- Run the full suite only when explicitly requested, the impact is system-wide, or affected functionality cannot be reliably delimited.
- Once selected tests pass, run all applicable pre-commit hooks and applicable lint, formatting, type, and build checks. Preserve configured global checks.
- After manual or automatic corrections that may affect behavior, rerun affected tests, expanding the selection if needed, then rerun applicable checks. Judge corrections by their effects, not by which tool prompted them; formatting-only or other demonstrably non-behavioral corrections do not require test reruns.
- Repeat until selected tests and required checks pass and no later change invalidates their results.
- For documentation- or instruction-only changes, run relevant validation without application tests.
- Separate pre-existing failures from regressions and report commands and results accurately.

## Run the Application

When the codebase produces a runnable application, testing alone is not sufficient. After validation, start the application and leave it running so the user can verify the result directly. Report how to access it.

If the environment prevents this, explain the limitation and provide the exact startup command.

## Definition of Done

Work is complete only when the requested behavior is implemented, tests demonstrate it, validation passes or failures are precisely explained, project memory and documentation are current, the task’s changes have been inspected, unrelated work remains intact, and any runnable application has been left available for user verification. Leave changes uncommitted for the user’s review.
