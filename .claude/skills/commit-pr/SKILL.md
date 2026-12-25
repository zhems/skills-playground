---
name: commit-pr
description: Commit the current work and open a pull request for it.
disable-model-invocation: true
---

1. Check the repo state: `git status`, `git diff HEAD`, and the commits not yet on the default branch.
2. If on `master` or `main`, create an appropriately named branch for the work. Otherwise, stay on the existing branch.
3. If there are uncommitted changes, commit them with a clear message. Leave out secrets and files unrelated to the work, and mention anything left out.
4. Push the branch and open a PR with `gh pr create`. Base the title and description on all the commits in the branch, not just the latest. If the branch already has an open PR, push to it and update its title and description if they are out of date.
5. Reply with the PR link.

If there are no changes and no unmerged commits, say so and stop.
