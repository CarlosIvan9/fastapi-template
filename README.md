# fastapi-template
FastAPI template that follows good practices



# To activate pre-commit hooks
1- Make files executable via
chmod +x .githooks/pre-push
chmod +x .githooks/commit-msg
...


2- Tell this repository to use .githooks

From the repository root:

git config core.hooksPath .githooks

3- Commit the hook

Now .githooks/pre-push is a normal repository file