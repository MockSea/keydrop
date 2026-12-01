# KEY-11: are the KEY-7, KEY-8 and KEY-10 fixes on main?

All three are on main. Each card's branch head is an ancestor of `origin/main`
at `89c88ab`, merged by a pull request merge commit (no squash or rebase), and
nothing has been reverted. KEY-9's wait on KEY-7 and KEY-10 being merged is
satisfied. No trial merge was needed for the three cards, since none is
missing or partly there.

Checked 2026-11-30, read-only. No branch was merged into, nothing was pushed,
and the temporary worktree used for the checks was removed.

## Default branch and fetch

    $ git fetch origin --prune
    From https://github.com/MockSea/keydrop
     - [deleted]         (none)     -> origin/card/key-8
       c97043e..89c88ab  main       -> origin/main
    rc=0
    $ git ls-remote --symref origin HEAD
    ref: refs/heads/main	HEAD
    89c88ab0719620091a3abf3f27b6d8514bd9715c	HEAD

The remote could be fetched. Default branch `main`, checked at
`89c88ab0719620091a3abf3f27b6d8514bd9715c` ("Merge pull request #9 from
MockSea/card/key-10"). The local `main` branch is behind (`a699351`); it was
not updated, and every check below uses `89c88ab`.

## Branches and heads found

| Card | Branch | Head | Where found |
|---|---|---|---|
| KEY-7 | `card/key-7` | `6f950ab` | local branch, `origin/card/key-7`, `refs/pull/8/head` |
| KEY-8 | `card/key-8` | `f9c1f3c` | `refs/pull/7/head`; `origin/card/key-8` was deleted on the remote (the fetch above pruned it); no local branch |
| KEY-10 | `card/key-10` | `7df8540` | local branch, `origin/card/key-10`, `refs/pull/9/head` |

    $ git ls-remote origin 'refs/pull/*/head'
    ...
    f9c1f3cfd64031407eb9beb8916ed124d1515586	refs/pull/7/head
    6f950ab1951c163121d220bf92347cd34a003349	refs/pull/8/head
    7df854054fc0409c10c825cf774d5e5eadc1b7dd	refs/pull/9/head

The heads match the card pods' reports: KEY-8 reported `f9c1f3c`; KEY-7
reported `ec61175..6f950ab`. KEY-10 reported `bcf8b76`; the branch head
`7df8540` is a merge of `origin/main` on top of it. KEY-7's earlier work on
`feat/run-fill` (`5256ccf`, PR 5's head) is part of `card/key-7`.

## On main, partly there or missing

    $ for h in 6f950ab 7df8540 f9c1f3c bcf8b76 ec61175 5256ccf; do
        git merge-base --is-ancestor $h 89c88ab && echo "$h ancestor"; done
    6f950ab ancestor
    7df8540 ancestor
    f9c1f3c ancestor
    bcf8b76 ancestor
    ec61175 ancestor
    5256ccf ancestor

    $ git log -1 --format='%h %p %s' --grep='pull request #N ' 89c88ab   # N = 7, 8, 9
    e824563 a699351 f9c1f3c Merge pull request #7 from MockSea/card/key-8
    c97043e e824563 6f950ab Merge pull request #8 from MockSea/card/key-7
    89c88ab c97043e 7df8540 Merge pull request #9 from MockSea/card/key-10

Each head is the second parent of its merge commit, and each merge commit's
tree is identical to the head's tree, so the merges took the branches as they
were:

    $ git diff --quiet f9c1f3c e824563 && echo identical   # identical
    $ git diff --quiet 6f950ab c97043e && echo identical   # identical
    $ git diff --quiet 7df8540 89c88ab && echo identical   # identical

    $ git log --oneline -i --grep=revert e824563..89c88ab   # (no output)
    $ git log --all --not 89c88ab --oneline -i -E --grep='KEY-(7|8|10)\b'   # (no output)

No ref holds a KEY-7, KEY-8 or KEY-10 commit that main lacks. Because the
heads are ancestors, a squash or rebase check is not needed; as a content
check, each card's own diff (from its branch base to its head) was compared
with main's files:

    KEY-10 (c97043e..7df8540): git apply -R --check on 89c88ab passes; 171/171 added lines present
    KEY-7  (e824563..6f950ab): 3458/3458 added lines present
    KEY-8  (a699351..f9c1f3c): 139/156 added lines present

KEY-8's 17 absent lines are in CONTRIBUTING.md (3), README.md (5), SPEC.md (7)
and skills/keydrop-setup/SKILL.md (2). `git log -S` puts every one of them in
a later KEY-7 commit made after KEY-7 merged KEY-8 (`da4a09f`): `0e9b15a`,
`c5c676a`, `ffa20e9` and `a79b6f8`. They are rewrapped or reworded, not lost.
For example, KEY-8's suite list in CONTRIBUTING.md is on main as:

    39-     passing: `tests/keydrop-test`, `tests/keydrop-home-test`,
    40:     `tests/keydrop-management-test` and `tests/keydrop-review-test`; for
    41-     changes to `contrib/fill-login.mjs` or a doc that shows its command,

| Card | Head | Status on `89c88ab` |
|---|---|---|
| KEY-7 | `6f950ab` | on main (PR 8, `c97043e`) |
| KEY-8 | `f9c1f3c` | on main (PR 7, `e824563`); 17 lines later reworded by KEY-7 |
| KEY-10 | `7df8540` | on main (PR 9, `89c88ab`) |

Files each merge brought in (`git diff --name-only <merge>^1 <merge>`):

- KEY-8: CONTRIBUTING.md, README.md, SPEC.md, keydrop, reviews/key-8-fixes.md, skills/keydrop-setup/SKILL.md
- KEY-7: .gitignore, CONTRIBUTING.md, README.md, SPEC.md, contrib/fill-login.mjs, keydrop, reviews/pr-5-run-ux-fixes.md, skills/keydrop-setup/SKILL.md, tests/fill-login-test, tests/keydrop-home-test, tests/keydrop-management-test
- KEY-10: README.md, docs/standalone-fixes.md, keydrop, tests/keydrop-management-test

## Missing or partly present changes

None, so no trial merge was run for KEY-7, KEY-8 or KEY-10.

## KEY-9

KEY-9 waits on KEY-7 and KEY-10 being merged. Both are on main at `89c88ab`,
so that wait is satisfied.

Beyond what the card asked: `card/key-9` (`d87d476`, 4 commits not on main,
based on `e824563`) was trial-merged into a detached temporary worktree at
`89c88ab` with `git merge --no-commit --no-ff d87d476`. It conflicts in
README.md, SPEC.md and skills/keydrop-setup/SKILL.md; CONTRIBUTING.md and
launchd/keydrop-home.plist.template merge cleanly. The merge was aborted and
the worktree removed. KEY-9's next round starts from current main and resolves
those three files.

Other branches not on main, not checked here: `card/key-4`, `card/key-5`,
`card/key-6` (review reports), `detect-need`, `spec-portable`, `pages-site`,
`redesign-port`.
