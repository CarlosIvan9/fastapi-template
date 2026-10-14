---
name: migrate-prints-to-logging
description: "Find and migrate existing Python print() statements to appropriate logging calls across the repository. Use when cleaning up debugging output or standardizing application logging."
---

# Migrate Prints to Logging

## Workflow

1. Scan the entire repository for Python `print()` calls, including files not created or modified by the agent.
2. Inspect each occurrence and determine its purpose and the appropriate log level.
3. Replace every `print()` call with an appropriate logging call, including intentional CLI or user-facing output. Do not retain a print merely because it is part of a CLI; only retain one if the user explicitly requests it.
4. Use a module-level logger: `logger = logging.getLogger(__name__)`.
5. Choose an appropriate log level (`debug`, `info`, `warning`, `error`, or `exception`) based on the context.
6. Preserve useful diagnostic information, exception tracebacks, and existing behavior.
7. Do not log credentials, tokens, secrets, or sensitive personal information.


## Completion

Report:

* The files modified and the types of changes made.
* Any remaining `print()` calls and why they were retained at the user's explicit request.
* The Ruff and test results.
