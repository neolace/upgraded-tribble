# Factory agent rules

This repository is the software factory. A change stays inside it.

The controller owns the evidence log, the draft pull request, and the release pointer. An agent edits the isolated worktree and leaves those alone.

Spec approval and review approval are human gates. The agent does not mint them.

Do not add a target outside this repository. Do not push the branch. Leave the worktree uncommitted so the controller can make the single commit after validate passes.
