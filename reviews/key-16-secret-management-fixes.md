# KEY-16: fixes for the KEY-15 secret-management findings

Review used: `reviews/key-15-secret-management-ux.md` on branch `card/key-15`
(commit `b16c962`), which reviewed main at `0340cae`.

Fixes based on: `origin/main` at `0340cae`. That is the commit KEY-15 reviewed,
so every step below was rerun against the same code the review saw, and
`origin/main` had not moved past it when this branch was cut.

## How the steps were rerun

`reviews/key-16-repro.py <keydrop> <scratch-dir>` runs KEY-15's steps for each
finding in a fresh scratch directory: the fake `security` from
`tests/fakes.py` with its own JSON keychain, the `tailscale` stub from
`tests/keydrop-test`, and `HOME`, `TMPDIR`, `KEYDROP_CONFIG`,
`KEYDROP_STATE_DIR`, `KEYDROP_ACCOUNT`, `KEYDROP_SERVICE_PREFIX` and
`KEYDROP_HOME_PORT` all pointing inside it. CLI steps run under
`sandbox-exec` with `reviews/key-16-deny.sb`, which blocks the real
`security` and `tailscale` binaries and the real keychain folder. Prompt
steps run in a pseudo-terminal. Pages are driven over 127.0.0.1 with the
`Tailscale-User-Login` header. Every value is a dummy (`DUMMY-KD16-<tag>`),
and the script prints whether a dummy ever shows up in a page body (it
never did).

It ran once with `0340cae`'s `keydrop` and once with this branch's. Both
runs exited 0. The output for each step is quoted below.

## Findings

| # | Finding | Outcome |
|---|---|---|
| F1 | `put --replace` overwrites silently and says `stored` | fixed |
| F2 | `put --replace` without `--url` drops a credential's website | fixed |
| F3 | `request` on an existing name overwrites with no warning | fixed (warning) |
| F4 | no CLI delete; guesses dump the whole usage | partly fixed: one-line answer; no delete command |
| F5 | a value typed before the prompt is echoed and lost | fixed (drained, with a warning) |
| F6 | delete-confirm works without the confirm screen | fixed |
| F7 | exit codes and error wording are inconsistent | partly fixed: `get` names the rule; exit codes not changed |
| F8 | Ctrl-C at the prompt exits 1 with `Nothing was entered.` | fixed |
| F9 | `list` on an empty store prints nothing | fixed |
| F10 | page wording | partly fixed: `1 key`; other copy not changed |

### F1: replace says what it did (fixed)

`put` now prints `replaced <name>` when the name already existed, and adds
what changed: the username, `website kept`, or `was a secret, now a
credential` (and the reverse). At a terminal the prompt for an existing
name is `new value for <name> (replaces the current one): `.

| Step | 0340cae | branch |
|---|---|---|
| `put demo --stdin --replace` | `stored demo`, exit 0 | `replaced demo`, exit 0 |
| same with `--username user@example.com` | `stored demo (username user@example.com)` | `replaced demo (username user@example.com; was a secret, now a credential)` |
| `put demo --stdin --replace` at a terminal | prompt `value: ` | prompt `new value for demo (replaces the current one): ` |

Tests: `test_replace_says_replaced_and_names_a_type_change`,
`test_replace_prompt_names_the_item_it_replaces`.

### F2: replace keeps the website (fixed)

Replacing a credential without `--url` keeps its stored website, as it
already kept the note and rotate-by. `--url` still sets a new one.

| Step | 0340cae | branch |
|---|---|---|
| `put cred --stdin --replace --username user@example.com` | `stored cred (username user@example.com)` | `replaced cred (username user@example.com; website kept)` |
| `get cred --field url` | `Field is absent: cred has username, password.`, exit 1 | `https://login.example.com`, exit 0 |

Test: `test_credential_replace_keeps_the_website_unless_given_one`.

### F3: request warns before an overwrite (fixed, warning only)

Rotating through `request` is the documented path (README, SPEC 6), so it
still works on an existing name. It now says so on stderr before printing
the link, and still exits 0:

    keydrop: demo already exists: a value stored through this link replaces it, and the old one can't be got back (keydrop cancel demo to keep it)

On 0340cae the same step printed only the link. A request for a new name
prints no warning on either.

Test: `test_request_over_an_existing_name_warns`.

### F4: unknown commands get one line (partly fixed)

An unknown command now prints one line and exits 2, as before. For the
delete guesses (`delete`, `del`, `rm`, `remove`, `unset`, `forget`) it says
where delete lives:

    keydrop: no command 'delete': items are deleted from the vault page (keydrop vault)

Anything else gets `keydrop: no command 'frobnicate': keydrop help lists the commands`.
On 0340cae each printed the full usage (38 lines on stderr).

Not fixed: a CLI `delete` command. Whether removing an item should work
without the tailnet route is a product decision about the trust model,
not a wording fix.

Test: `test_unknown_command_is_one_line`.

### F5: keys typed before the prompt are thrown away (fixed)

Before prompting, `put` drains anything already waiting on the terminal.
If something was there it warns:

    keydrop: keys typed before the prompt were thrown away. The terminal showed them as they were typed: if that was a value, clear the screen and scrollback, then type it at the prompt.

On 0340cae the prompt threw them away silently, so they were echoed in
clear and lost with no word. keydrop can't take back what the terminal
already echoed, so the warning says to clear it. Neither run stored `early` (`get early`:
`no key named early`, exit 1).

Test: `test_typed_ahead_input_is_thrown_away_with_a_warning`.

### F6: delete needs its own confirm screen (fixed)

The confirm screen now carries a one-use token tied to the item's name and
its created and updated times. `delete-confirm` deletes only with a token
from a screen for that item, shown since its last change. Anything else
gets 409 `That delete screen is out of date, so <name> was kept. Choose
Delete again.` The token check runs after the item lookup (404) and
before the rate limit, so a stale screen doesn't use up a delete.

| Step on the vault page | 0340cae | branch |
|---|---|---|
| `delete-confirm` for `solo` with no screen shown | 200, `solo` deleted | 409, kept |
| confirm screen has a token | no | yes |
| `cred`'s screen used to confirm `solo` | (no token) | 409, kept |
| `solo` replaced after its screen, then confirmed | (no token) | 409, kept |
| fresh screen, then confirm | (no token) | 200, deleted |
| same screen sent again | (no token) | 404 (`solo` is gone) |

Tests: the `DeleteConfirm` class (4 tests). The positive deletes in
`keydrop-test`, `keydrop-home-test` and `keydrop-review-test` now open the
screen first and use its token.

### F7: `get` names the rule (partly fixed)

`get Bad/Name` now says `name must be [a-z0-9._-], 1-64 chars` (exit 1),
the same message `put` gives. On 0340cae it said `bad name`.

Not fixed: exit codes for input refusals and the usage dump for a missing
or extra argument. These are KEY-6 #4 and #7. KEY-8 left both as
documented behaviour (SPEC 12) with the choice open for the owner, so
changing them here would decide that choice.

Test: `test_get_bad_name_states_the_rule`.

### F8: Ctrl-C at the prompt cancels (fixed)

Ctrl-C at the value prompt prints `Cancelled.` and exits 130. Ctrl-D still
means nothing entered (`Nothing was entered.`, exit 1). On 0340cae both
gave exit 1.

Test: `test_ctrl_c_at_the_prompt_cancels_with_130`.

### F9: empty list says so (fixed)

`list` and `list --long` with nothing stored print `keydrop: nothing
stored` on stderr. Stdout stays empty and the exit code stays 0, so
scripts reading the list see no change.

Test: `test_empty_list_says_nothing_stored`.

### F10: page wording (partly fixed)

The vault metrics say `1 key` (0340cae: `1 keys`).

Not fixed: the "credential" wording for plain secrets, the empty-list line
and "keychain" on the delete confirm. SPEC 12 already lists these as
allowed differences of the reference page from SPEC's copy table. Changing
them is a copy decision, not a bug.

Test: `test_vault_count_is_singular_for_one`.

## Overlap

- KEY-6 #4 and #7 overlap F7 and F4. KEY-8 handled them as docs plus an open
  owner choice. This branch fixes only the wording parts of F4 and F7.
- KEY-9 (README install and plist docs): no overlap.

## Tests

The 14 new tests are in `tests/keydrop-management-test`
(`ManagingStoredSecrets`, `DeleteConfirm`). Run against 0340cae's
`keydrop`, all 14 fail: `Ran 14 tests`, `FAILED (failures=15, errors=3)`,
exit 1. The extra failures are subtests. The 3 errors are `DeleteConfirm`
tests that can't find a token on 0340cae's confirm screen.

Docs updated to match: README, SPEC 6.1, 7.4 and 12, the usage text, and
`skills/keydrop-setup/SKILL.md`.

## Suite runs at b934de9 (this branch's fix commit)

All five suites that 0340cae has, run on this branch one after another on 1 December 2026 at load 3 to 13:

| Suite | Result | Exit |
|---|---|---|
| `tests/keydrop-management-test` | `Ran 71 tests`, OK | 0 |
| `tests/keydrop-review-test` | `Ran 40 tests`, OK | 0 |
| `tests/keydrop-test` | 311 checks, `all passed` | 0 |
| `tests/keydrop-home-test` | 491 checks, `all passed (0 failed)` | 0 |
| `tests/fill-login-test` | 61 checks, `all passed` | 0 |

One skip: `fill-login-test` skips its browser cases because Playwright isn't
installed where the filler looks (the skip is in 0340cae's test and has
nothing to do with this change). No failures.
