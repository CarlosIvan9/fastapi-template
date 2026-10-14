## Mandatory Documentation Standards

### 1. Requirements

* Every new or modified source-code file MUST have a module-level docstring describing its purpose and responsibilities. Add one if missing.
* Every class, function, and method MUST have a detailed docstring, including private/internal code and tests.
* Never omit docstrings because code is simple or self-explanatory. Empty, generic, redundant, or placeholder docstrings are prohibited.
* Type annotations, comments, and README documentation do not replace docstrings.

### 2. Content

* **Modules:** Purpose, responsibilities, and relevant dependencies or interactions.
* **Classes:** Purpose, responsibilities, key attributes/state, and relevant usage constraints.
* **Functions/methods:** Purpose, parameters and constraints, return values, relevant exceptions, side effects, and important implementation details.
* Explain algorithms, assumptions, and edge cases when relevant.

### 3. Format

* Follow language-specific documentation conventions.
* **Python:** Google-style docstrings, with module docstrings before imports and class/function docstrings immediately after their definitions.
* **TypeScript/JavaScript:** Appropriate JSDoc comments.
* Keep documentation accurate, informative, and concise.

### 4. Final Verification

Before completing any task, review all created or modified source-code files. Ensure every module, class, function, and method is documented appropriately, with no missing or inadequate docstrings. Fix any violations before reporting completion.

**Documentation is mandatory, not optional.**
