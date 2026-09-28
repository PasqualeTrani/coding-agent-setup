# Engineering Workflow

## Core Operating Loop

1. Read `memory.md` at the start of every task when it exists. Consult recent or relevant entries in `logbook.md` when prior implementations, decisions, errors, or attempted solutions may affect the work.
2. Inspect the repository before deciding. Review relevant guidance, code, callers, tests, configuration, history, and current changes.
3. Treat the repository as the source of truth and preserve unrelated user changes.
4. Make technical decisions independently using repository conventions and sound engineering judgment. Communicate consequential decisions and tradeoffs to the user.
5. Treat the user as knowledgeable about the product but not necessarily technical. Ask only about product intent, business rules, expected behavior, destructive actions, or material scope changes that cannot be resolved from the repository. Frame questions around outcomes and product logic, not implementation details.
6. Keep changes local and uncommitted unless the user explicitly requests version-control operations.

## Language

* Write all repository content exclusively in English, including source code, identifiers, comments, documentation, tests, configuration, scripts, plans, `memory.md`, and `logbook.md`.
* Conduct technical analysis and maintain working notes in English.
* If the user writes in another language, reply in that language while keeping all repository content in English.
* Use non-English repository content only when it is an explicit product requirement, such as localization resources or language-specific test data.

## Project Memory

`memory.md` and `logbook.md` are the project’s persistent history.

* Use `memory.md` for concise, durable knowledge: constraints, conventions, corrected assumptions, and reusable lessons. Do not record routine progress or secrets.
* Use `logbook.md` for dated summaries of completed work. Each entry should resemble a detailed pull-request comment: briefly describe what was implemented, the resulting behavior, validation performed, and the reasoning behind consequential technical decisions. Do not copy the full plan.
* Every implementation plan must include a final step to update both files when relevant.
* Create either file when an update is required and it does not exist.

## Plan Changes

Before editing:

* Define the goal, users, visible behavior, scope, constraints, risks, assumptions, acceptance criteria, and definition of done.
* Trace affected behavior through entry points, callers, dependencies, data flows, interfaces, tests, and the closest repository precedent.
* Choose the simplest approach consistent with repository conventions.
* List ordered changes, affected paths, compatibility or migration concerns, and exact validation commands.
* Map tests to normal behavior, failures, boundaries, regressions, and relevant security cases.
* Include the required project-memory updates as the final plan step.

## Write Clean, Simple Code

* Prefer direct code and the smallest design that remains clear and easy to change.
* Give each function, class, and module one responsibility and one level of abstraction.
* Use names that reveal intent, domain meaning, and side effects.
* Keep interfaces small and related behavior together.
* Avoid duplication, speculative abstractions, flag arguments, magic values, deep nesting, and hidden coupling.
* Make errors, null cases, boundaries, state transitions, and resource ownership explicit.
* Encapsulate third-party integrations and trust boundaries.
* Use comments to explain reasons, constraints, and non-obvious consequences.

## Test Relentlessly

* Treat tests as executable evidence and testability as a design constraint.
* Add or update tests for every behavior change. For bugs, first add a regression test that fails for the expected reason.
* Cover normal behavior, failures, boundaries, regressions, state transitions, and relevant security cases.
* Keep tests readable, independent, deterministic, and meaningful.
* Run focused checks while working. Before completion, run the full available test suite and applicable lint, formatting, type, and build checks.
* Separate pre-existing failures from regressions and report commands and results accurately.

## Run the Application

When the codebase produces a runnable application, testing alone is not sufficient. After validation, start the application and leave it running so the user can verify the result directly. Report how to access it.

If the environment prevents this, explain the limitation and provide the exact startup command.

## Definition of Done

Work is complete only when the requested behavior is implemented, tests demonstrate it, validation passes or failures are precisely explained, project memory and documentation are current, the task’s changes have been inspected, unrelated work remains intact, and any runnable application has been left available for user verification.
