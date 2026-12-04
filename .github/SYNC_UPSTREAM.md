<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
<!-- Copyright (C) 2026 GNX contributors -->

# Upstream synchronization

`Sync upstream` checks `mayas-alas/quetzal` main against `pithings/unkernel`
main daily at **06:17 UTC** (`17 6 * * *`). The schedule starts only after the
workflow lands on the default branch; GitHub can delay scheduled runs and
disable schedules in inactive public repositories. Manual dispatch defaults
to `dry_run: true`. PRs touching the synchronization files also run the
read-only checks. No release or browser tests run.

PR rehearsals report known merge conflicts as a blocked integration outcome
without failing the automation's syntax/fixture checks. Scheduled/manual
runs fail on conflicts. Both paths stop without a candidate or publication;
other errors always fail the run.

The verifier fetches full histories into a temporary repository, starts at
the fork's current main, and creates a deterministic two-parent merge. It
checks both ancestors and exact parents, `git diff --check`, and parses the
root package manifest and changed JSON files. It does not install dependencies
or execute upstream scripts. These are integration checks, not kernel/runtime
validation. Conflicts or failed checks stop publication with a diagnostic in
the job summary. Upstream conflicts require a separately reviewed manual merge;
the automation never chooses a conflict resolution.

The verifier has `contents: read` and no user secrets. A separate runner job
gets `contents: write` and `pull-requests: write` only for the main schedule or
an explicit manual dispatch with dry run disabled. It checks out control code
at the workflow's immutable commit, reads the bundle without checking out its
files, verifies its checksum, merge ancestry and lightweight checks again,
and checks that both remote tips are still current. A PR run cannot publish.

Publication uses the Git Data API to upload identical objects and **create**
an immutable branch named `sync/upstream/<fork-sha>-<upstream-sha>`. It never
updates/deletes existing branches or uses force, rebase, or squash. It reuses
an identical candidate/PR, stops if that branch has another commit, and stops
if an earlier synchronization PR is still open or that candidate's PR was
closed (review/reopen it rather than duplicate it). Concurrent ref creation fails
safely. Main and upstream are checked before/after publication; GitHub cannot
atomically lock both remote tips while creating a ref or PR. A detected race
leaves any already-created immutable branch/PR for review and fails the run;
no cleanup, overwrite, or merge follows. Recheck the parents before merging.

## Permissions and manual review

`GITHUB_TOKEN` permissions do not offer `workflows: write`. If the integrated
tree changes `.github/workflows/`, publication stops before any object/ref/PR
write, retaining the verified bundle for human review. The automation does
not strip these changes, because doing so would break the merge's meaning.
GitHub's [Git reference API permissions](https://docs.github.com/en/rest/git/refs#create-a-reference)
include a separate Workflows permission for relevant ref writes; the workflow
does not introduce a PAT or change repository settings to bypass this boundary.

The repository's **Allow GitHub Actions to create and approve pull requests**
setting is currently disabled. `pull-requests: write` alone does not override
that [repository policy](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository#preventing-github-actions-from-creating-or-approving-pull-requests).
For a candidate without workflow changes, the publisher attempts PR creation
and reports the actual API denial with a comparison link when blocked. It
leaves the checked branch for a maintainer to propose manually. Unexpected API
or write failures fail the job. No settings or secrets are changed. Events
created with `GITHUB_TOKEN` also have [workflow triggering limits](https://docs.github.com/en/actions/concepts/security/github_token);
do not assume a bot-created branch/PR ran other CI.

For blocked publication or a dry run, download the run's `upstream-candidate`
artifact (retained 14 days). Its `review.md` records exact commits, checksum,
checks, workflow changes, and commands to verify/import the bundle into a new
local review branch. Review all source/workflow changes before running code;
use your own authorized credentials if you choose to publish that branch.
Recheck current main tips. Open the PR against the fork's main and integrate
with **Create a merge commit** to preserve both histories. No auto-merge,
approval, or merge operation is performed by this workflow.

## Small offline tests

```sh
python3 -m unittest discover -s .github/scripts -p test_sync_upstream.py -v
python3 .github/scripts/sync_upstream.py prepare --directory /tmp/quetzal-candidate
```

The first command uses local temporary Git repositories and a fake API to
cover divergent histories, fast-forward ancestry, no-op, conflicts, repeat
runs, bundle tampering, invalid JSON, branch ownership, duplicate/earlier PRs,
workflow writes, disabled PR creation, and concurrent main movement. The
second only fetches public refs and prepares a local candidate; it never
publishes. Workflow syntax is checked with checksum-pinned actionlint 1.7.12.
