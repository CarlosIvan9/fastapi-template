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

# Make all hooks filesexecutable
# (equivalent to running: 
# chmod +x .githooks/<hook_file_name> 
# for each file)
find .githooks -maxdepth 1 -type f -exec chmod +x {} \;


# Tell this repository to use the shared hooks
git config core.hooksPath .githooks

echo ""
echo "Git hooks configured successfully."
echo ""
echo "Active hooks:"

# prints all hooks files
# (equivalent to running: 
# echo "  ✓ <hook_file_name>"
# for each file)
for hook in .githooks/*; do
    [ -f "$hook" ] || continue
    echo "  ✓ $(basename "$hook")"
done

echo ""
echo "Hooks path: $(git config --get core.hooksPath)"