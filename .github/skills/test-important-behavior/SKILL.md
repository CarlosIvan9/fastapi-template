---
name: test-important-behavior
description: 'Audit a Python project and create pytest tests for its most important existing behavior, regardless of who authored the code. Use when asked to add tests, identify untested critical paths, improve test coverage, or test the main functions in a script or application.'
argument-hint: 'Describe the module, feature, or project area to audit; omit to prioritize the repository.'
---

# Test Important Behavior

Create useful tests for important behavior that exists in the project, including code written by the user, Copilot, or other contributors. Prioritize impact and risk rather than authorship, file size, or raw function count. Do not equate line coverage with confidence.

## Workflow

1. **Establish the test setup.** Read project instructions, dependency and test configuration, existing tests, and the project's test commands. Reuse its framework, fixtures, naming, and style. For this Python project, prefer the existing pytest setup and `uv run pytest` command.
2. **Map key behavior.** Inspect application entry points and trace important behavior through routes, services, persistence, and external boundaries as relevant. Identify what the software promises to callers or users; do not infer expected behavior from implementation alone when requirements are available.
3. **Prioritize test candidates.** Rank behaviors by user impact and likelihood or cost of failure. Give special attention to authentication and authorization, data creation or mutation, persistence and migrations, API contracts, input validation, error handling, and security-sensitive paths. Prefer a small set of high-value behaviors over superficial tests for every function.
4. **Check existing coverage.** Find tests that exercise each candidate and assess whether they verify meaningful outcomes and important failure cases. Treat code as eligible for testing regardless of its author. Do not duplicate adequate tests just to increase test count.
5. **Agree on uncertain behavior.** If expected behavior cannot be established from requirements, documentation, call sites, or neighboring tests, ask a focused question or clearly record the assumption before encoding it in a test. Never make a destructive database or external-service test use a real shared environment.
6. **Add focused tests.** Cover observable results, side effects, boundaries, and relevant failure paths. Use unit tests for isolated logic and integration tests only where they add confidence to cross-component behavior. Keep setup isolated and deterministic; mock external boundaries only when appropriate, not the behavior under test.
7. **Validate.** Run the narrowest relevant pytest selection first, then `uv run pytest` when practical. If no tests are collected, report that pytest exits unsuccessfully and add an initial high-value test rather than claiming the suite passed. Fix failures caused by the new tests or implementation; distinguish unrelated existing failures.
8. **Report coverage honestly.** Summarize the high-priority behaviors reviewed, tests added or existing tests relied on, commands and results, and significant untested risks. Do not claim exhaustive coverage based on a sample, passing suite, or coverage percentage.

## Test Quality

- Assert public or externally meaningful behavior, not private implementation details, unless the internal contract itself is important.
- Include success and failure cases where both are meaningful; consider boundary values, invalid input, permissions, persistence effects, and regressions relevant to the path.
- Keep each test focused and deterministic. Avoid tests that depend on ordering, live network services, production credentials, or a developer's local database.
- Follow repository documentation requirements for test modules and test functions.
- Keep changes scoped to the requested behavior. Do not refactor production code or introduce new testing dependencies unless needed and justified.
