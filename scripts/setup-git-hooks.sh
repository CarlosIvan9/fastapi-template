```bash
#!/bin/sh

set -e

REPO_ROOT="$(git rev-parse --show-toplevel)"

cd "$REPO_ROOT"

echo "Setting up Git hooks..."

# Make sure the shared hooks directory exists
if [ ! -d ".githooks" ]; then
    echo "ERROR: .githooks directory not found."
    exit 1
fi

# Make sure hooks are executable
chmod +x .githooks/commit-msg
chmod +x .githooks/pre-push

# Tell this repository to use the shared hooks
git config core.hooksPath .githooks

echo ""
echo "Git hooks configured successfully."
echo ""
echo "Active hooks:"
echo "  ✓ commit-msg"
echo "  ✓ pre-push"
echo ""
echo "Hooks path: $(git config --get core.hooksPath)"
```
