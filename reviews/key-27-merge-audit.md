# KEY-27 merge audit

Cached `main` already contains the redesign and all the fixes covered by this
card. No branch or commit needs merging for these fixes. The “redesign merged”
condition is met on cached `main`. The current server state could not be verified.

## Default branch and remote

Local `origin/HEAD` points to `origin/main`. Both local `main` and
`origin/main` were at `f6d30dae0a7070c9396d53f0285d97868e3c2598`,
the merge of PR #15.

Both `git ls-remote --symref origin HEAD` and
`GIT_TERMINAL_PROMPT=0 git fetch --no-tags --no-write-fetch-head --refmap='' origin refs/heads/main`
exited 128 with `Could not resolve host: github.com`. The audit uses the
cached tracking ref.

## What main contains

For each ref below, run `git merge-base --is-ancestor <ref> origin/main`
and `git cherry origin/main <ref>`. An ancestry exit of 0 establishes that
the exact head is reachable. For a head outside the ancestry, `git cherry`
checks for patch-equivalent commits such as those produced by rebases.
Inspect the branch delta and default-branch files for content carried by a
squash, which can combine patches and evade per-commit matching.

| Ref | Head | Ancestry exit | `git cherry` result |
| --- | --- | --- | --- |
| `card/key-23` | `8a3131290e74bcb88d569ea3acbc936c9f4e27e4` | 1 | `+ 8a3131290e74bcb88d569ea3acbc936c9f4e27e4` |
| `card/key-26` | `1cbb8126ad526663678de5e709150cd9e4381c40` | 0 | Empty |
| `card/key-9` | `73e27161e79dc8c8fb5ea4ca237ae8fbe9559589` | 0 | Empty |
| `card/key-14` | `82c9ec735c89b1be2ffac4f44ea8140ba02db233` | 0 | Empty |
| `card/key-16` | `940657bcaf14515eeb5dae325acbbc02d47b826c` | 0 | Empty |
| `origin/ux-redesign` | `c736a22e35c2e0c0fbd421b9f803274147d28487` | 0 | Empty |
| `origin/fix/astra-review` | `7e0b88cca3d2b0cccf1f338c3a6e1a53b62b715a` | 0 | Empty |

- **KEY-23 head is absent.** `git log --oneline origin/main..card/key-23`
  lists one commit. `git diff --name-status origin/main...card/key-23`
  lists only the addition of `reviews/key-23-default-branch-recheck.md`.
  `git ls-tree origin/main reviews/key-23-default-branch-recheck.md` is empty.
  The note audits KEY-9, KEY-14 and KEY-16, whose heads are all on main.
- **KEY-26 head is on main.** PR #15 has the exact head as its second parent.
  `git diff --name-status card/key-26 origin/main` is empty, confirming that
  main also has the same file contents, including the request-flow code,
  specification and regression tests.

No combination was needed, so there were no merge conflicts to resolve.
The five existing suites were out of scope for this audit because the
ticket calls for running them on a combined branch. No suites ran, so
there are no test counts or exit codes. `card/key-27` records this audit.
