# KEY-15: user experience of keydrop's stored-secret management commands

Commit reviewed: `0340cae0fdb64047c428757df03e317c2666c40f` (origin/main, "Merge pull
request #10 from MockSea/card/key-11", 2026-11-30). It was run from a worktree on branch
`card/key-15` with no code changes. Tests ran on 2026-12-01.

This review changes no product code or docs. Every stored value is a dummy that starts
with `DUMMY-KD15-`.

## Commands in scope

These come from `keydrop --help`, which exits 0. A bare `keydrop` exits 2.

| Command | What help says it does | Writes or removes? |
|---|---|---|
| `put <name> --generate\|--stdin [--username U [--url SITE]] [--note N] [--replace]` | Stores a value from the CLI. | Yes. `--replace` overwrites. |
| `get <name> [--field F]` | Prints a value. | No |
| `run <name> [--field F]... -- <cmd>` | Hands a value to a command. | No |
| `list [--long]` | Lists names, and with `--long` the type and dates. | No |
| `vault [--ttl] [--http]` | Opens a session link for listing, adding, replacing and deleting entries. | Yes: add, rotate (replace), delete |
| `request <name>` | Opens a one-shot link that stores a value under `name`. | Yes. It overwrites without a warning (F3). |
| `status`, `cancel <name>` | Pending requests only. | Cancel removes a pending request, not an item. |
| `home` | The long-lived vault page. | Same handlers as `vault` (see Not tried). |

The help lists no CLI delete. `delete`, `rm` and `remove` all exit 2 with the full usage.
The only way to remove an item is the Delete button on a `vault` or `home` page.

## Isolation (set up before any command ran)

- **Store.** `KEYDROP_SECURITY` pointed at the repo's own fake `security` (from
  `tests/fakes.py`). It keeps items as hex in a JSON file in a scratch directory. Per the
  code, `SECURITY` (keydrop:294) is the only route keydrop takes to `security`.
- **Network.** `KEYDROP_TAILSCALE` pointed at the stub from `tests/keydrop-test`, which
  reports a made-up host `kd-review.example.ts.net` and records `serve` calls in a JSON
  file. The real tailnet was never touched.
- **Paths and names.** HOME, TMPDIR, `KEYDROP_STATE_DIR` and `KEYDROP_CONFIG` all pointed
  inside the scratch directory. `KEYDROP_ACCOUNT=kd-review`, `KEYDROP_SERVICE_PREFIX=kd-review.`
  and the port were set away from real values.
- **Belt and braces.** CLI commands ran under `sandbox-exec` with a profile that denies
  exec of `/usr/bin/security` and every tailscale binary, and denies reads and writes
  under `~/Library/Keychains`. A check that ran the real `security` under this profile
  exited 71 (denied). Each run went through a wrapper that refused (exit 99) unless every
  override pointed into the scratch directory.
- **Page commands** (`vault`, `request`) ran with the env overrides but without the
  sandbox, because the sandbox also blocks the `ps` call keydrop uses for its own
  process checks. The overrides alone keep them off the real store. Pages were driven
  over 127.0.0.1 with a forged owner identity header against the stub, never through a
  real browser or tailnet.

No real stored secret was read, changed or removed.

## Not tried

| What | Why |
|---|---|
| Any command against the real login keychain | It can't be isolated, and the card forbids it. |
| Real tailnet links and a real browser | They need the real tailnet and another device. The page handlers were driven over loopback instead. |
| `home` page actions | `HomeHandler` subclasses `VaultHandler` (keydrop:3046) and only overrides admission (login, strikes, lockout), so add, rotate and delete are the same code as `vault`. Home admission is KEY-13's scope. |
| `request` beyond the overwrite check | Its link flow is KEY-4's area. It was run once, to check for the overwrite in F3. |

## Results

Scripts and full logs are kept outside the repo, in the pod's evidence directory (named in
the card report): `cli.sh`/`cli-log.txt` (50 cases), `tty.sh`/`tty-log.txt` (prompts under a
pseudo-terminal), `vault.sh`/`vault-log.txt` (26 page steps), `request.sh`, `urldrop.sh`
and `leak.py`/`leak-log.txt`.

### put

| Case | Exit | Output |
|---|---|---|
| New name, `--stdin` | 0 | `stored demo` |
| Same name again, no `--replace` | 2 | `demo already exists (--replace to overwrite it)` |
| `--replace` | 0 | `stored demo` (the same text as a new store; `get` then shows the new value) |
| `--replace` on an absent name | 0 | `stored fresh` |
| `--generate --replace` over an existing item | 0 | `stored demo` |
| `--username u --replace` over a plain secret | 0 | `stored demo (username u)`. The type silently changes from secret to credential. |
| Credential stored with `--url`, then `--replace` without `--url` | 0 | `stored site (username ...)`. `get site --field url` then gives `Field is absent` (F2). |
| `--replace` on an item the page added or rotated | 2 | `... was not stored by put, so put can't replace it (change it from the page)` |
| No name | 2 | usage |
| Bad name | 2 | `name must be [a-z0-9._-], 1-64 chars` |
| Empty stdin, or a newline only | 1 | `Nothing was entered.` |
| No mode, or both modes | 2 | usage error |
| `--length abc` | 2 | argparse error |
| `--length 3` or `100000` | 2 | `between 12 and 128` |
| Value given on argv | 2 | refused; the value is not echoed |
| Value too long | 2 | `Value is too long.` |
| `--url` without `--username` | 2 | error |
| Credential with a bad url | 1 | `Website doesn't look right.` |
| `--username` with no value | 2 | argparse error |
| 201-character note | 1 | error |

### put at a terminal (no `--stdin` pipe)

| Case | Exit | What happened |
|---|---|---|
| `put fresh --stdin --replace`, type a value, Enter | 0 | Prompt is only `value: `. It names neither the item nor the overwrite. Stored. |
| Same, Ctrl-D | 1 | `Nothing was entered.` The old value was kept (checked with `get`). |
| Same, Ctrl-C | 1 | `Nothing was entered.` The old value was kept. The exit is not 130. |
| Same, empty Enter | 1 | `Nothing was entered.` The old value was kept. |
| Value typed before the prompt appears | 1 | The typed value is **echoed to the screen** in clear and then dropped. Nothing is stored. |

### get, run, list, cancel

| Case | Exit | Output |
|---|---|---|
| `get` ok | 0 | the value |
| `get` missing name | 1 | `no key named nosuch` |
| `get` bad name | 1 | `bad name` (doesn't give the rule) |
| `get` no name, or an extra argument | 2 | the full 47-line usage on stderr, with no specific error |
| `get` credential without `--field` | 1 | lists the fields |
| `get --field` bad | 1 | lists the fields |
| `get --field` on a secret | 1 | `Unknown field.` |
| `run` ok | 0 | the command's output |
| `run` missing name | 1 | `no key named ...` |
| `run` without `--`, or with no command | 2 | usage |
| `run` command not found | 127 | |
| `run` credential with no field | 2 | |
| `run` bad field | 1 | |
| `list` on an empty store | 0 | prints nothing |
| `list --long` | 0 | name, type, created, updated |
| `list --all` | 2 | the full usage |
| `delete`, `rm`, `remove <name>` | 2 | the full usage, with no specific error |
| `cancel <stored name>` | 1 | `nothing pending for fresh`. The item is untouched. |

### vault page (session from `vault --ttl 10m`)

| Step | HTTP | Result |
|---|---|---|
| List | 200 | names and dates, no values |
| Delete button | 200 | confirm screen: `Delete demo? It goes from the keychain for good.` [Delete demo] [Keep it] |
| Keep it | 200 | back to the list; the item is kept |
| Delete on a missing name | 404 | `There's no nosuch.` |
| Delete on a bad or empty name | 400 | `Names are a-z, 0-9, . _ - and up to 64 characters.` |
| Confirm posted for a missing name | 404 | `There's no nosuch.` |
| **Confirm posted directly, with no confirm screen first** | 200 | `Deleted cred.` (F6) |
| Confirm after the confirm screen | 200 | `Deleted demo.` |
| The same confirm again | 404 | `There's no demo.` |
| Stale form token | 403 | `That form is stale. Reload the page.` Nothing was deleted. |
| Rotate form on a missing name | 400 | `Item no longer exists.` |
| Rotate with an empty value | 400 | `Nothing was entered.` |
| Rotate ok | 200 | `Stored fresh.` There is no confirm step and no "the old value is gone" note. |
| Rotate on a missing name | 404 | `There's no nosuch.` |
| Add an existing name | 409 | `fresh already exists. Use Rotate on it instead.` |
| Add a bad or empty name, or an empty value | 400 | specific errors |
| Add ok | 200 | `Stored pagekey.` |
| Done | 200 | `Closed. The link is dead now.` The stub serve route was cleared, `status` shows no pending requests, and no keydrop process was left. |

### request on an existing name

`put existing` then `request existing --ttl 5m` exited 0 with an empty stderr and just
printed the link. Submitting the page answered `Stored. You can close this.`, and
`get existing` then returned the requested value. The old value was gone with no warning
at either end. The log reads `put stored`, `requested`, `stored`.

## Confirmation for destructive and overwriting actions

| Action | Asks first? | Declined | No terminal |
|---|---|---|---|
| `put --stdin --replace` | No. It needs only the `--replace` flag. At a terminal the prompt is just `value: `. | Ctrl-C, Ctrl-D or an empty Enter exits 1 with `Nothing was entered.`, and the old value is kept. | It overwrites at once from the pipe. An empty pipe exits 1 and keeps the old value. |
| `put --generate --replace` | No | There's nothing to decline. | It overwrites at once. |
| `put --replace` on an item the page wrote | It refuses (exit 2). | n/a | It refuses (exit 2). |
| `vault` Delete | Yes, through the confirm screen. | Keep it returns to the list, and the item is kept. | n/a (page only). A confirm posted directly skips the screen (F6). |
| `vault` Rotate | No. Typing the new value is the action. | Leaving the form, or an empty value (400), keeps the old value. | n/a |
| `vault` Add on an existing name | It refuses (409). | n/a | n/a |
| `request` on an existing name | No, at both ends. | Cancel before the page is submitted. | The CLI prints the link with no warning. |
| CLI delete | It doesn't exist. | n/a | n/a |

## Dummy values in output, errors and leftover files

- **Errors and page bodies:** no dummy value appeared in any stderr, any error message or
  any page body. A value given on argv is refused without being echoed.
- **Logs and state:** `keydrop.log`, `home-audit.log`, `items.json`, `meta.json`,
  `routes.json`, `policy.json` and the stub serve file were scanned as text, hex and base64.
  All were clean. They record names and events only.
- **Expected copies:** the fake keychain holds the values as hex. That is the store.
  `get` and `run` print values to stdout by design.
- **One leak:** the typed-ahead case (F5) echoed `DUMMY-KD15-early` to the terminal. My
  harness captured it in `tty.out`. keydrop wrote no file with it. The leak is to the
  screen and to whatever records the terminal (scrollback, tmux history, `script`).
- **Leftover files:** HOME and TMPDIR in the sandbox were empty after the run.

## Findings

Severity: **medium** means it can lose a secret or show one; **low** means it confuses or
slows the user; **nit** is wording.

### F1 (medium): `put --replace` overwrites silently and says the same as a new store

Steps: `printf one | keydrop put demo --stdin`, then `printf two | keydrop put demo --stdin --replace`.
Both print `stored demo`. A `--generate --replace` overwrites with no chance to read the old
value first. `--username u --replace` over a plain secret turns it into a credential and
says nothing. At a terminal the prompt is only `value: `. There is no undo.

Suggested change: print `replaced demo (was secret, now credential)` when an item
existed and `stored demo` only when it was new. At a terminal, with `--replace` and an
existing item, name the item in the prompt (`new value for demo (replaces the current one): `).
Consider refusing a type change unless it is asked for.

Overlap: none with KEY-6 or KEY-9.

### F2 (medium): `put --replace` without `--url` drops a credential's website

Steps: `put site --stdin --username user@example.com --url https://login.example.com`,
then `put site --stdin --username user@example.com --replace`. The output is the same as
before, but `get site --field url` now exits 1 with `Field is absent: site has username, password.`

A replace rebuilds the whole credential, so any field not passed again is lost. SPEC 6.1
says a replace keeps the rotate-by date and says nothing about the other fields.

Suggested change: keep `url` (and `note`) from the old item unless a new one is given,
or say in the output which fields were dropped. Write the chosen rule into SPEC 6.1.

Overlap: none.

### F3 (medium): `request` on an existing name overwrites it with no warning

Steps: `put existing --stdin`, then `request existing`, then submit the page. Exit 0,
empty stderr, `Stored. You can close this.`. `get existing` returns the new value.

`put` refuses an existing name without `--replace`, and the page Add refuses with 409,
but `request` replaces it without a word to either the owner or the person filling the
link.

Suggested change: have `request` refuse an existing name unless given `--replace`, the
same as `put`. At minimum, print a warning on stderr when the name exists.

Overlap: none with KEY-6 or KEY-9. The `request` flow belongs to KEY-4's area, so this
may also belong there.

### F4 (low): no CLI delete, and the guesses dump the whole usage

Steps: `keydrop delete demo`, `keydrop rm demo`, `keydrop remove demo`. Each exits 2 and
prints the 47-line usage with no line saying the command doesn't exist or where delete is.

Removing an item needs a `vault` session and the tailnet route. Someone at the machine
with no tailnet up has no way to remove one.

Suggested change: either add `delete <name>`, which asks for the name to be typed back at
a terminal and needs `--yes` without one, or answer an unknown command with
`no command "delete"; delete entries from keydrop vault`.

Overlap: KEY-6 #7 (no per-command help) covers the bare usage dump, not the missing
command.

### F5 (low): a value typed before the prompt is echoed in clear and lost

Steps: at a terminal, run `keydrop put fresh --stdin --replace` and start typing at once,
before `value: ` appears (easy on a loaded machine). The typed characters show on screen,
because echo is still on, and getpass then reads an empty line: exit 1, `Nothing was entered.`.

The value is now in the terminal scrollback and in anything recording the session.

Suggested change: turn echo off (or flush typed-ahead input with `termios.tcflush`)
before anything else runs, and say so if input was thrown away.

Overlap: none. KEY-6 #1 (a traceback on Ctrl-D) is fixed at 0340cae.

### F6 (low): delete-confirm works without the confirm screen and isn't tied to the item

Steps: in a vault session, POST `action=delete-confirm&name=cred` with the page's form
token, without first posting `action=delete`. The response is `Deleted cred.`.

SPEC 7.4 says "The page offers delete only through the confirm screen". The page does
offer it that way, but the server doesn't enforce it. The token is per session, so a
confirm form left open, or resubmitted from history after the name was deleted and added
again, deletes the new item.

Suggested change: put the item's updated stamp, or a one-use nonce, in the confirm form,
and refuse the confirm if it doesn't match.

Overlap: none.

### F7 (low): exit codes and error wording are inconsistent

- An empty stdin, a bad url, a long note and `get` with a bad name all exit 1. Other
  argument and value refusals exit 2. SPEC 6.1 says 2 for a refusal.
- `get` says `bad name` while `put` gives the rule (`name must be [a-z0-9._-], 1-64 chars`).
- `get` or `put` with a missing or extra argument prints the full usage instead of a
  one-line error.

Suggested change: use 2 for every input refusal, give one name-rule message everywhere,
and make argument errors one line plus `keydrop <cmd> --help`.

Overlap: KEY-6 #4 (inconsistent exit codes) is still present at 0340cae. KEY-6 #7 (no
per-command help) covers the usage dump.

### F8 (nit): Ctrl-C at the value prompt exits 1 with `Nothing was entered.`

Suggested change: exit 130 with `Cancelled.`, so scripts and people can tell "gave up"
from "sent nothing".

Overlap: none.

### F9 (nit): `list` on an empty store prints nothing

Suggested change: print `nothing stored` on stderr (keeping stdout empty for scripts).

Overlap: none.

### F10 (nit): page wording

- `1 keys` (no plural handling).
- "Credentials" heading, "Add a credential" and "Rotate credential" are used for plain
  secrets too. The Add form also shows "Rotation replaces the complete credential...".
- The empty list says `No matching keys. Add your first credential below.` SPEC's copy
  table says `Nothing stored yet.`
- The delete confirm says `It goes from the keychain for good.` SPEC says `vault`. The
  difference is allowed for the reference, but it is a second word for the same thing.
- Rotate has no confirm, which is fine, but the form could say the old value can't be
  got back.

Overlap: none with KEY-9, which covers README home-link wording and the plist.

## Overlap summary

- KEY-6: #4 (exit codes) overlaps F7. #7 (per-command help) overlaps F4 and F7. #1 is
  fixed at this commit.
- KEY-9: no overlap found.
