# Fixes for the UX review of PR 5 (KEY-7)

- Review file: `reviews/pr-5-run-ux.md`, committed at `acdad492ab9192d4f011d0bae91621dc0701d46b`
  on branch `card/key-4` ("review: UX review of PR 5 (keydrop run and fill-login) at cc194a8").
  It reviewed `cc194a81a5b931b830f5a36cb1bbc7ae4a74db35` and lists 9 findings.
- PR 5 head the fixes are based on: `cc194a81a5b931b830f5a36cb1bbc7ae4a74db35`
  (`origin/feat/run-fill` and `refs/pull/5/head`, read with `git fetch` and `git ls-remote` on
  2026-11-25). It is the same commit the review covered, so every finding was checked against it
  and all 9 still applied.
- Branch: `card/key-7`, one commit on top of that head.

## Findings

| Finding | Severity | Outcome | Change |
|---|---|---|---|
| M1 fill-login usage and stdin hint leave out `--field url` | medium | fixed | `USAGE` and the "stdin is not a JSON object" hint in `contrib/fill-login.mjs` now say `--field username --field password --field url` |
| M2 no local way to store the `url` field | medium | fixed | `put --url SITE` (only with `--username`) stores the credential's `url` field, checked as the form checks it; README, SPEC 6 table and 6.1, `keydrop --help` and the skill describe it |
| M3 the agent skill doesn't mention `run` | medium | fixed | `skills/keydrop-setup/SKILL.md` step 5 puts `run` first, with the fill-login line as the login example, and keeps `get` for consumers that need an environment variable |
| L1 a missing field doesn't say which fields exist | low | fixed | `get --field` and `run --field` on a credential without that field print `Field is absent: <name> has <field ids>.` The `--field` argument is still not echoed |
| L2 "couldn't start the command: not found" gives no hint | low | fixed | message is now `couldn't start the command: not found (the first word after --, run without a shell)`; argv still not echoed |
| L3 README doesn't say where to install Playwright | low | fixed | README names the search order and the three options; `.gitignore` covers `node_modules/`, `package.json`, `package-lock.json` |
| L4 fill-login's exit codes aren't in the README | low | fixed | README lists 0, 1, 2, 3 and how to tell them from keydrop's own codes |
| N1 `run --help` reports a usage error | nit | fixed | `-h`/`--help` before `--` (and not as a `--field` id) prints the `keydrop --help` text, exit 0, for `run` and for `put` (not when it is the value of `--username` or `--note`) |
| N2 `--url must be https` doesn't mention the localhost flag | nit | fixed | for plain http to localhost/127.0.0.1/[::1] without the flag: `--url must be https (or pass --allow-http-localhost for a local test page)` |

Not changed, on purpose: an invalid `--url` on `put` exits 1 (`A URL doesn't look right.`), the
same path and status as any other form-validation failure `put` inherits from `submitted_item`.

## Reproduction steps rerun on card/key-7

Environment as in the review: the suite's fake `security` (`tests/fakes.py`) and a scratch
`KEYDROP_STATE_DIR`, `KEYDROP_CONFIG` and `KEYDROP_TAILSCALE`; policy allows credentials. Dummy
values only: `demo-secret` = `DUMMY-SECRET-zz91` (put --stdin), `demo-cred` = username
`dummy@example.com`, password `DUMMY-PASS-k3` (put --stdin --username, no url). The login page was
a local server on 127.0.0.1:18765 (form at `/login`, posts to `/done`; its log records field
names only). Playwright 1.x was reached through `NODE_PATH` from another local project, as in the
review. `out|` is stdout, `err|` is stderr.

### M1

    $ node contrib/fill-login.mjs --help
      out| usage: keydrop run <name> --field username --field password --field url -- \
      out|   node fill-login.mjs --profile <dir> --url <login url>
      out|     [--user-selector <css>] [--pass-selector <css>] [--timeout <seconds>] [--headless]
      out|     [--allow-http-localhost]   (testing only: also accept http://localhost and 127.0.0.1)
      exit 0
    $ node contrib/fill-login.mjs --url http://127.0.0.1:18765/login --allow-http-localhost
      err| fill-login: --url and --profile are required
      err| usage: keydrop run <name> --field username --field password --field url -- \
      err|   node fill-login.mjs --profile <dir> --url <login url>
      err|     [--user-selector <css>] [--pass-selector <css>] [--timeout <seconds>] [--headless]
      err|     [--allow-http-localhost]   (testing only: also accept http://localhost and 127.0.0.1)
      exit 2
    $ node contrib/fill-login.mjs --profile <scratch>/profiles/x --url http://127.0.0.1:18765/login --allow-http-localhost --headless
      err| fill-login: stdin is not a JSON object (run keydrop with --field username --field password --field url)
      exit 2

### M2

The review's reproduction (the skill's sign-up example, then the README's run line), with
`--url` added and the local page in place of example.com:

    $ keydrop put example-site --generate --username agent@example.com --url http://127.0.0.1:18765
      out| stored example-site (username agent@example.com)
      exit 0
    $ keydrop run example-site --field username --field password --field url -- node contrib/fill-login.mjs --profile <scratch>/profiles/example-site --url http://127.0.0.1:18765/login --allow-http-localhost --headless
      out| filled
      out| signed in
      exit 0
      server log:
        POST /done fields=password,username
    $ keydrop put demo-cred2 --generate --url https://example.com
      err| keydrop: --url goes with --username
      exit 2
    $ keydrop put demo-cred2 --generate --username agent@example.com --url ftp://example.com
      err| keydrop: A URL doesn't look right.
      exit 1

### M3

    $ grep -n keydrop run skills/keydrop-setup/SKILL.md
      out| 214:       keydrop run openai-api-key -- some-command-that-reads-stdin
      out| 215:       keydrop run staging-admin --field username --field password --field url -- \
      exit 0

### L1

    $ keydrop run demo-cred --field url -- cat
      err| keydrop: Field is absent: demo-cred has username, password.
      exit 1
    $ keydrop run demo-cred --field username --field totp -- cat
      err| keydrop: Field is absent: demo-cred has username, password.
      exit 1
    $ keydrop get demo-cred --field url
      err| keydrop: Field is absent: demo-cred has username, password.
      exit 1

### L2

    $ keydrop run demo-secret -- no-such-binary-xyz
      err| keydrop: couldn't start the command: not found (the first word after --, run without a shell)
      exit 127

### L3

`node_modules/`, `package.json` and `package-lock.json` created in the checkout, then removed:

    $ git status --short --untracked-files=all node_modules package.json package-lock.json
      exit 0
    $ git check-ignore node_modules/x package.json package-lock.json
      out| node_modules/x
      out| package.json
      out| package-lock.json
      exit 0

### L4

    $ grep -n Its exit status README.md
      out| 246:Its exit status, which `run` passes back as its own: 0 signed in, 1 didn't
      exit 0

### N1

    $ keydrop run --help
      out| (the full `keydrop --help` text, 39 lines, starting `    keydrop request <name> ...`)
      exit 0
    $ keydrop put --help
      out| (the full `keydrop --help` text, 39 lines, starting `    keydrop request <name> ...`)
      exit 0

### N2

    $ node contrib/fill-login.mjs --profile <scratch>/profiles/n2 --url http://127.0.0.1:18765/login
      err| fill-login: --url must be https (or pass --allow-http-localhost for a local test page)
      exit 2

### Values in output and files

After all of the above, `DUMMY-SECRET-zz91`, `DUMMY-PASS-k3` and the password `put --generate`
made for `example-site` (one line each, in that order) were searched for in the state directory, the Chromium profiles, the server log
and this transcript:

      files holding a dummy value: 0
      files holding a dummy value: 0
      files holding a dummy value: 0

## Tests

New cases: `Put.test_url_stores_the_website_field`, `Put.test_help_prints_usage`,
`Run.test_help_before_the_separator_prints_usage`, the two-field case in
`Run.test_missing_item_or_field_fails_before_the_child_starts`, and three checks in
`tests/fill-login-test` (help, usage on error and stdin hint name `--field url`). Three asserted
strings changed with the messages (L1, L2, N2).

Results on card/key-7 (working tree of this commit), 2026-11-25:

- `tests/fill-login-test`: all passed, 11 checks; the browser cases were skipped because
  Playwright isn't installed next to the checkout. The browser path was exercised by the M2
  rerun above instead.
- `tests/keydrop-management-test`: `Ran 52 tests`, `OK`.
- `tests/keydrop-test`: `all passed`, exit 0.
- `tests/keydrop-home-test`: first run `FAILED 2 (2 failed)`, exit 1, with 476 checks passing:

      FAIL past 60 requests a minute: bare 429
      FAIL flooded wrong-token requests aren't counted

  These are the flood and rate-limit checks, which run against the home page's request
  timing; nothing in this change touches that code. The machine's load average was about 8
  at the time. Rerun right after, on this branch and on a clean checkout of `cc194a8`: both
  `all passed (0 failed)`, exit 0. Read as a timing flake under load, not a regression.

## Fix round 1125a: fill-login no longer loads Playwright from the current directory

The security review of `7b701f7e573c1966b59d9294e1765b120b9a89b8` (the commit above, now
`origin/feat/run-fill`) found one Medium: `loadPlaywright` in `contrib/fill-login.mjs` resolved
Playwright from `process.cwd()` before node's global modules. Started from inside another project
with its own `node_modules/playwright`, the filler imported that project's code into a process
already holding the username and password.

- `contrib/fill-login.mjs`: the `process.cwd()` base is gone. Playwright comes from next to
  `contrib/` (walking up from the file), `NODE_PATH`, or the global prefix, in that order. The
  "Playwright isn't installed" message says where to install it and that the current directory
  isn't searched.
- README: the install paragraph gives that order and says the current directory is never searched.
- `tests/fill-login-test`: new check 4 copies the filler into a temp directory with no
  `node_modules` above it and runs it, with `NODE_PATH` unset, from a temp project whose
  `node_modules/playwright` and `playwright-core` write a marker file on import. The test's own
  "is Playwright available" probe no longer looks in its current directory either.

Reruns, 2026-11-25, dummy values only:

- New check against the `7b701f7` filler (swapped into the worktree, then restored):
  `FAIL doesn't import node_modules/playwright from the current directory (exit 3)`, suite
  `FAILED 1`. The fake was imported, and its throwing `launchPersistentContext` gave exit 3.
- Same check on this commit: `ok   doesn't import node_modules/playwright from the current
  directory (exit 3)`. Exit 3 here is "Playwright isn't installed", with no marker written.
- From inside a local project that has a real Playwright, `NODE_PATH` unset, credential
  `dummy@example.com` / `DUMMY-PASS-k3` / `https://127.0.0.1:9/`:

      err| fill-login: Playwright isn't installed. Install it in the keydrop checkout, e.g.
      err|   npm install playwright && npx playwright install chromium
      err| or globally, or point NODE_PATH at an install. The current directory isn't searched.
      exit 3

Tests on this commit (load average about 9.5):

- `tests/fill-login-test`: all passed, 12 checks, browser cases skipped. With `NODE_PATH` pointed
  at a local Playwright: all passed, 18 checks, exit 0, including "fills, submits and reports
  signed in".
- `tests/keydrop-management-test`: `Ran 52 tests`, `OK`.
- `tests/keydrop-test`: `all passed`, exit 0.
- `tests/keydrop-home-test`: run once as asked, `all passed (0 failed)`, exit 0. The rate-limit
  checks that flaked last time passed.

## Fix round 1125b: merge origin/main

`origin/main` (e824563, which includes PR 7 / KEY-8) is merged into `card/key-7` with a merge
commit on top of 5256ccf. PR 5's commits are unchanged.

Conflicts and how each was resolved:

- `keydrop`, imports: union of both lists (`errno`, `threading` from PR 5; `io`, `math`, `socket`
  from main).
- `keydrop`, exception classes: both kept. `RunStartError` (PR 5) sits above `BAD_FORM`,
  `BadForm`, `FieldError` and `Expired` (main).
- `tests/keydrop-management-test`, imports: union (`signal`, `subprocess` from PR 5;
  `email.message`, `math` from main).
- `README.md`, test list: both kept, `tests/fill-login-test` and `tests/keydrop-review-test`.
- `SPEC.md` 10.2: main's C-29 (file input only on a plain secret or an `"input": "file"` field)
  replaces PR 5's older copy of C-29, and PR 5's C-30 to C-33 follow it.
- `SPEC.md` 12: PR 5's `run` bullet kept, then main's longer exit-codes bullet. `run` is added to
  the commands whose bad arguments print the usage and exit 2 (checked: `keydrop run --bogus`
  and bare `keydrop run` both exit 2). Main's `config` bullet kept.

One change outside the conflict markers: main's form validator now names the field label in its
messages, so an invalid `put --url` prints `keydrop: Website doesn't look right.` (exit 1) where
7b701f7 printed `A URL doesn't look right.`. Main wins. PR 5's
`test_url_stores_the_website_field` now expects `Website` and is otherwise unchanged. The 7b701f7
output quoted above is left as it was observed.

`contrib/fill-login.mjs` and `tests/fill-login-test` are identical to 5256ccf.

Tests on the merge (load average about 9 to 11):

- `tests/keydrop-test`: `all passed`, exit 0.
- `tests/keydrop-management-test`: before the test change, 2 subtest failures (`'URL' not found in
  "keydrop: Website doesn't look right.\n"`); after it, `Ran 52 tests`, `OK`, exit 0.
- `tests/keydrop-review-test`: `Ran 40 tests`, `OK`, exit 0.
- `tests/fill-login-test`: `all passed`, exit 0, browser cases skipped. With `NODE_PATH` pointed at
  a local Playwright: `all passed`, exit 0, including "fills, submits and reports signed in".
- `tests/keydrop-home-test`: run once, `all passed (0 failed)`, exit 0.

## Fix round 1125c: the documented filler command uses an absolute path

Security recheck of 7b701f7..da4a09f (Medium): the README, the setup skill and the filler's own
header and usage showed `keydrop run ... -- node contrib/fill-login.mjs ...`. `run` starts the
command with `subprocess.Popen(cmd, shell=False)` and no `cwd`, so that path resolved against the
caller's current directory, and a cloned project shipping its own `contrib/fill-login.mjs` would
get the credential JSON on stdin.

- Every documented invocation now reads `node ~/src/keydrop/contrib/fill-login.mjs`, the checkout
  path the README's install section already uses. The filler's usage text reads
  `node /absolute/path/to/keydrop/contrib/fill-login.mjs`, since it can't know the clone's path.
- README (filler section), the skill's `run` step and the filler's header comment each say to
  start the filler by absolute path, never a relative `contrib/...`, for the same reason
  Playwright is never loaded from the current directory. The README names
  `git -C <checkout> rev-parse --show-toplevel` for finding the path.
- `keydrop run` is unchanged. Refusing a relative argv[0] would miss this case (argv[0] is
  `node`, found on PATH), and keydrop can't tell which later argument is a script without
  knowing every interpreter's flags. Refusing `./tool` would also break running a trusted local
  script. The command is the caller's choice, as the README already says.
- New check in `tests/fill-login-test`: README, SPEC, CONTRIBUTING, the skill and the filler are
  scanned for `node <path>fill-login.mjs`; each path must start with `/` or `~/`, and README, the
  skill and the filler must show the command at least once. It runs even without node. Against
  the da4a09f docs it fails 3 checks (README, the skill, and the filler's header and usage).

Tests on this round (load average about 5 to 6):

- `tests/keydrop-test`: `all passed`, exit 0.
- `tests/keydrop-management-test`: `Ran 52 tests`, `OK`, exit 0.
- `tests/keydrop-review-test`: `Ran 40 tests`, `OK`, exit 0.
- `tests/fill-login-test`: `all passed`, exit 0, including the 8 new doc checks; browser cases
  skipped (no Playwright where the filler looks).
- `tests/keydrop-home-test`: run once, `all passed (0 failed)`, exit 0. It runs the README
  install block, which this round doesn't touch.

## Fix round 1125d: security recheck Lows and the cold docs review

Base 872242a. Two inputs: the security recheck of 1125c (two Lows) and a cold read of every doc
PR 5 changes (17 items). Each item was checked against the code before any change; the line
references below are to 872242a.

### Security recheck Lows

- **README path hint: fixed.** The `git -C <checkout> rev-parse --show-toplevel` hint is gone.
  The README and the skill now say: if the checkout isn't at the path you were told, ask the
  person who cloned it, and never work it out from the current directory.
- **Doc-drift test misses shapes: fixed.** `filler_paths()` in `tests/fill-login-test` joins
  backslash continuations into logical lines, and on any logical line where `node` is a word
  followed by whitespace, takes every later token naming `fill-login.mjs`, whatever flags or
  `//` comment markers come between. The test now asserts it catches
  `node contrib/fill-login.mjs`, `node --no-warnings contrib/fill-login.mjs`,
  `node \` + newline + `contrib/fill-login.mjs`, and a continued `//` comment form, and accepts a
  `~/` path. Planted into a copy of the README, each of the two new shapes makes the suite print
  `FAIL README.md starts the filler by absolute path (relative: ['contrib/fill-login.mjs'])` and
  exit 1; the 1125c regex (`\bnode\s+(\S*fill-login\.mjs)`) finds neither.

### Cold docs review (17 items)

1. **"Signed in" is a heuristic: fixed.** Checked: `inLoginFlow` is URL-changed plus no visible
   password or one-time-code input. README and the filler header describe exit 0 / `signed in`
   as "appears to have left the login flow", give both failure shapes (error-page redirect
   passes, same-URL sign-in times out), and say to check the session and that reuse depends on
   the site keeping it in the profile. The status string itself is unchanged (tests and callers
   match on it).
2. **Redirect instructions half the change: fixed.** Checked: the stored `url` origin must equal
   `--url`'s (`fill-login.mjs` main). README and filler header define origin once (scheme, host,
   port) and say to store the sign-in origin as the website and pass a `--url` on it.
3. **Credential prerequisites: fixed.** Checked: `put` runs `check_policy` through
   `submitted_item`; a blank optional field isn't stored. README and skill state the policy
   prerequisite next to the examples, tell the owner to fill in Website, use an existing
   account's password for the sign-in walkthrough (`request`, or the owner's own `put --stdin`),
   and keep `--generate` for a password that will be set on a new account.
4. **`run` undoes the `put --replace` assumption: fixed.** README ("Storing a value", and the
   `run` section) and SPEC 6.1 and 6.2 say an unrestricted `run` grant is a free shell and a
   harness relying on the restriction must limit what `run` launches.
5. **Install review covers only `keydrop`: fixed (docs only).** README Install, the new filler
   section and skill step 2 extend the review to `contrib/fill-login.mjs`: read its
   `log -p HEAD.."$sha"` before the `merge --ff-only`, keep the checkout at the reviewed commit,
   and run only that copy. No code change, as the round asked.
6. **Output guarantee scope: fixed.** Skill step 5 says keydrop puts the value on stdin and the
   command's output comes back unchanged, so use a consumer whose output is safe to capture; the
   "redirect that output" advice now says redirecting to a file moves the value into the file.
   SPEC I5 covers output keydrop itself produces, with a paragraph pointing `run`'s child at I14.
7. **stderr prefix can't identify every failure: fixed.** Checked: `status()` writes stdout,
   `fail()` writes stderr. README lists the filler's streams by class (status lines on stdout for
   exit 0 and 1; `fill-login: ` on stderr for 2 and 3) and calls `keydrop: ` a convention a child
   can imitate; SPEC 6.2 says the same.
8. **`run` exit and usage rules disagree: fixed.** Checked: bad `run` args raise `RefusedError`
   (one line, exit 2); `-h` before `--` prints usage, exit 0. SPEC 6.2 now has the full status
   table and says section 6's summary doesn't apply; section 6 points to it; section 12 no longer
   lists `run` among usage-printing commands and exempts it from "everything else exits 1".
   README lists 126 beside 127.
9. **Missing-field behaviour: fixed.** Checked: `run_payload` gives `Unknown field.` (exit 1) for
   a plain secret with a field other than `value`; `envelope_field` names the held fields
   (exit 1). README and SPEC 6.2 document both, and that a blank optional field isn't held.
10. **Typed-item wording: fixed.** README, skill and SPEC 6.2 say "typed item" (any type but
    `secret`, templates and custom fields included); SPEC 5.2 and 5.3 point at 6.2 for `run`'s
    raw bytes and JSON object.
11. **Timing and flags hard to discover: fixed.** The filler's usage text calls `--timeout` a
    post-submit wait with its default, lists `--headless` separately, and lists `localhost`,
    `127.0.0.1` and `[::1]`. README says headed is the default and that finding the form and
    loading pages come before the timeout.
12. **Dependency lookup too broad: fixed.** README and filler header give the order
    (`playwright` before `playwright-core`; upward from `contrib/`, then node's global folders
    including `NODE_PATH`, then the prefix from `process.execPath`), say a relative `NODE_PATH`
    entry resolves against the cwd, and recommend leaving it unset or absolute. The checkout
    install stays the main example.
13. **"Nowhere else" overstated: fixed.** README and filler header scope the claim to how the
    filler receives the credential and what it prints, and say separately that the page receives
    the fields and the profile keeps session data.
14. **Test lists disagree: fixed.** README labels the four core suites and gives the filler suite
    its own line with when to run it and what it skips without Node, Playwright or Chromium.
    CONTRIBUTING and the skill name it for filler changes.
15. **`run` conformance reporting: fixed.** SPEC 10.4 marks C-30 to C-33 not applicable without
    `run`; 10's intro and section 12 call the suites mostly white-box, with the `run` checks
    starting the CLI in subprocesses (`tests/keydrop-management-test` 754, 868).
16. **Disappearing from `status` isn't a store: fixed.** README and skill step 4 say it means the
    request ended, to confirm the owner saw "Stored" when the new value matters, and to treat a
    name missing from `list` as not stored.
17. **Rationale and history: fixed.** README gives `run` a short generic example and moves the
    browser workflow under its own heading ("Signing a browser in with fill-login.mjs"); the
    skill states the absolute-path rule and links there instead of repeating the rationale. SPEC
    6.2 opens with the stdin contract; section 12's `run` bullet no longer restates that the
    reference implements 6.2, and the vault-copy bullet states the current copy without the
    redesign narrative or the "should be rewritten" note. CONTRIBUTING's turnaround TODO is
    removed.

Tests on this round, each at umask 022 and 077 (load average 8 to 15). `keydrop` itself is
unchanged from 872242a.

- `tests/keydrop-test`: 077 `all passed`, exit 0. 022 first run exit 1, a `TimeoutError: timed
  out` reading a socket in `test_vault_local` at load average 14.7; rerun at 022 `all passed`,
  exit 0.
- `tests/keydrop-management-test`: `Ran 52 tests`, `OK`, exit 0, both umasks.
- `tests/keydrop-review-test`: `Ran 40 tests`, `OK`, exit 0, both umasks.
- `tests/fill-login-test`: `all passed`, exit 0, both umasks, browser cases skipped. With
  `NODE_PATH` pointed at a local Playwright install: `all passed`, exit 0, including "fills,
  submits and reports signed in" and the four new drift-check self-tests.
- `tests/keydrop-home-test`: 022 `all passed (0 failed)`, exit 0; 077 the same.

## Fix round 1125e: Playwright from the checkout's history, drift shapes, cold re-read

Base 0e9b15a on `card/key-7`. Inputs: a security recheck (one Medium, one Low) and a cold re-read
of the docs (12 items). Each claim was checked against the code before anything changed.

**Medium: the filler could load Playwright from a commit the filler review didn't show: fixed in
code.** `createRequire(import.meta.url).resolve("playwright")` walks up from `contrib/`, so a
tracked `contrib/node_modules/playwright/`, a top-level `node_modules/`, or a tracked
`package.json` named `playwright` with `exports` (self-reference) would run in the process
holding the credential. Before loading Playwright, `trackedModuleSource()` finds the nearest
`.git` above the filler, runs `git ls-files -z` there with `GIT_*` variables removed, and
refuses with exit 3 if any tracked path has a `node_modules` component or is a `package.json`
in a directory from `contrib/` up to the checkout root. It refuses too if git can't list the
files. Outside a git checkout nothing is tracked and the check passes. Untracked installs (the
README's `npm install playwright` in the checkout) are still used. The documented review is now
`git log -p HEAD.."$sha" -- contrib package.json`, and README Install says why. New test
`test_tracked_module_files_are_refused` builds fixture repos offline: tracked
`contrib/node_modules/playwright`, `node_modules/playwright`, `tests/node_modules/left-pad`,
root `package.json` and `contrib/package.json` each exit 3 with a fixed message and the fake's
import marker absent; an untracked `contrib/node_modules/playwright` is imported (marker
present, `couldn't start the browser: fake playwright`, exit 3).

**Low: drift test missed shapes: fixed.** `filler_paths()` now takes every `fill-login.mjs`
token on a logical line that contains `keydrop run` or has `node` as a word (so
`/opt/homebrew/bin/node` and `"node"` count), and joins backslash continuations before LF or
CRLF. Self-tests catch `/opt/homebrew/bin/node contrib/...`, `./contrib/fill-login.mjs` run
directly, `"node" contrib/...`, a CRLF continuation and a bare `node fill-login.mjs`; they
accept absolute and `~/` forms of each and a prose mention without `node` or `keydrop run`.
Each of the first four shapes, appended to a copy of README.md, makes the suite exit 1 naming
the relative path. The filler header line that said "a relative contrib/fill-login.mjs" next to
`keydrop run` was reworded so the wider scan doesn't flag prose.

Cold re-read (`sol-review-1125d.md`):

1. **Filler run copy can differ from the reviewed one: fixed.** README Install now requires,
   after the merge, `test "$(git rev-parse HEAD)" = "$sha"` and an empty
   `git status --porcelain -- contrib package.json`, and says what each catches (a checkout
   already past `$sha`, a local edit). The filler section and skill step 2 link to it. Kept in
   the docs, not the filler: the filler can't know `$sha`, and refusing on a dirty `contrib/`
   would stop the test suite while someone edits the filler.
2. **Request guidance can lead to the wrong value: fixed.** Confirmed in code: the page store
   writes, then reads back and checks the type marker, then writes metadata, with no rollback.
   README and skill step 4 now require the owner to confirm "Stored" before a fresh value is
   used, say `list` can't tell which submission an entry holds, and say a failed store may
   already have replaced the old value.
3. **Filler stderr contract narrower than documented: fixed.** Code: a failed Playwright import
   and a profile directory that can't be created now fail with a `fill-login: ` line and exit 3
   instead of a Node diagnostic. README says failures start `fill-login: `, that usage and
   install guidance add lines, lists every exit 3 cause, and lists `--help` as usage on stdout,
   exit 0. The source's exit-code comment lists the same causes.
4. **Heuristic described more precisely than implemented: fixed.** README and header now say
   the URL compared is the one after `--url` loaded (before a two-step form's second page) and
   that only the first password input and the first one-time-code input are checked. The
   heading is now "Filling a login form with fill-login.mjs" and the opening says it fills and
   submits; the advice to check the session stays. References in README, skill and header
   updated.
5. **What the example passes vs what the filler needs: fixed.** README says the example passes
   both for a conventional form, the filler needs `url` plus either field, what it does with
   only a username, only a password, or both when no username input is recognised, and that
   detection is a fixed selector list.
6. **The two `example-site` walkthroughs conflict: fixed.** The `put --generate` example now
   passes `--url https://example.com`, so it already has what the filler needs. The filler
   section says so, and says how to add a website to an existing item (`--replace` for
   `put`-made items, the vault page for others).
7. **`run` exit table omits vault-read failures: fixed.** Confirmed: `vault_keychain()` raises
   exit 1 ("Couldn't find the login keychain."), and `keychain_get` has no handler for
   `subprocess.TimeoutExpired`, so a hung `security` gives a traceback, exit 1. SPEC 6.2's
   table gains "the vault couldn't be read: 3"; section 12 records the reference's 1 and the
   traceback; README's `run` list states both. The help rule in SPEC and README now says `-h`
   or `--help` as an argument of its own before `--`, and a field id after `--field`. The
   traceback itself is left as is (a `keydrop` change, outside this docs round).
8. **`put` audit and exit codes overstated: fixed.** Confirmed: argument, policy, field and
   size refusals happen before the lock, and the pending and already-exists refusals in
   `put_check` don't audit. SPEC 6.1 and README list the audited events (stored, replaced,
   failed, keychain check failed, refused for origin) and the unaudited refusals. Section 12
   now lists `--url` without `--username` as exit 2 and an invalid website or empty username
   as exit 1; README says the same.
9. **Skill env-var fallback runs the consumer after `get` fails: fixed.** The examples are now
   `key="$(keydrop get ...)" && VAR="$key" some-command`. For an implementation without `run`
   and a consumer that reads stdin, the skill shows a checked assignment piped through
   `printf`, a shell builtin, so the value stays out of argv.
10. **Test docs: fixed.** README says the browser cases run whenever a Playwright package
    resolves and are skipped only when none does, that a missing Chromium then fails them, and
    calls the path check a scan of command examples in the five named files. README and
    CONTRIBUTING say a skipped browser run covers a doc change and a filler code change needs
    them run.
11. **Playwright lookup duplicated and implies too much isolation: fixed.** The header now
    points to the README's "Playwright" paragraph instead of repeating the order. That
    paragraph says the lookup is anchored to the filler's file and Node's module paths, that
    directories above the checkout are searched, and that the current directory is searched
    only when it is one of them or through a relative `NODE_PATH`.
12. **Unrestricted-`run` warning repeated and inconsistent: fixed.** README (in the `put`
    section) and SPEC 6.1 each state the condition once: no other way to change keydrop's
    state or write to the vault, including through a permitted command, its arguments or its
    configuration. README's `run` section and SPEC 6.2 refer back to it.

Tests on this round, each at umask 022 and 077 (load average about 7.5); no rerun was needed.

- `tests/keydrop-test`: `all passed`, exit 0, both umasks.
- `tests/keydrop-home-test`: `all passed (0 failed)`, exit 0, both umasks.
- `tests/keydrop-management-test`: `Ran 52 tests`, `OK`, exit 0, both umasks.
- `tests/keydrop-review-test`: `Ran 40 tests`, `OK`, exit 0, both umasks.
- `tests/fill-login-test`: `all passed`, exit 0, both umasks, browser cases skipped. With
  `NODE_PATH` pointed at a local Playwright install: `all passed`, exit 0, including "fills,
  submits and reports signed in", the six tracked-module cases and the new drift self-tests.

## Fix round 1125f: case-folded module check, npm files, cold re-read

Base c5c676a. Inputs: the security recheck (one High, one Medium) and Sol's cold re-read of
1125e (29 items). Each Sol claim was checked against the code before any doc changed.

### Security High: the tracked-module check was case-sensitive

The filler compared tracked paths against `node_modules/` byte for byte. The Mac's
filesystem is case-insensitive (the checkout has `core.ignorecase=true`), so Node loads a
tracked `Node_Modules/playwright` as `node_modules/playwright`. On c5c676a a tracked
`Node_Modules/playwright` in a fixture checkout was loaded: its marker file was written and the
filler reported "couldn't start the browser: fake playwright". Fixed: `trackedModuleSource()`
lowercases every tracked path and every watched name before comparing, so any letter case
of `node_modules` and of the npm files below is refused with exit 3 and no load.

New fixtures in `tests/fill-login-test`, each expecting exit 3 and the matching message:
top-level `Node_Modules/playwright`, `contrib/NODE_MODULES/playwright`, and a tracked
`Package.json` (self-reference package) at the top level. Break-it: the new test file run
against the c5c676a filler exits 1 with 9 FAILs (the two mixed-case module cases, the
mixed-case `Package.json`, the changed npm-file message on the existing package.json cases,
and the new npm-file cases below). On the new filler it passes.

### Security Medium: `npm install` reads files no review covered

`npm install` in the checkout reads a project `.npmrc` (registry, scripts, hooks) and a
`package-lock.json` can pin where a tarball comes from. The documented review covered only
some paths. Fixed in two parts:

- The README "Install" review is now the whole tree diff, `git diff HEAD "$sha"` (the empty
  tree `4b825dc642cb6eb9a060e54bf8d69288fbee4904` on a first install), so every file at
  `$sha`, npm files included, is in front of the reviewer. The checkout is then moved with
  `merge --ff-only` and checked to be exactly `$sha` with a clean status. The keydrop install
  line stays ahead of those checks and independent of them, because
  `tests/keydrop-home-test` `test_install_line` runs it against a checkout with an unpushed
  commit and a dirty edit and expects it to install `$sha`.
- The filler refuses, case-folded with exit 3, a tracked `package.json`,
  `package-lock.json`, `npm-shrinkwrap.json` or `.npmrc` in `contrib/` or any directory
  above it up to the top of the checkout. Fixtures: top-level `.npmrc`, `contrib/.NPMRC`,
  top-level `package-lock.json` and `npm-shrinkwrap.json`, plus the package.json cases.
  `package-lock.json` and `npm-shrinkwrap.json` weren't in the brief's list; npm reads both,
  so they're in.

Install wording: Playwright is installed in the checkout after both checks pass, with
`npm install --prefix . playwright`. `--prefix .` stops npm walking up to an ancestor that
has its own `package.json` or `node_modules`. The checkout stays the recommended place
because the filler finds it there with no `NODE_PATH`; installing elsewhere means a
`NODE_PATH` the agent's environment also has to carry, and a wrong one fails as "not
installed" rather than loading something else. README notes that npm still reads the
user's `~/.npmrc`, which no review here covers.

### Cold re-read (sol-review-1125e.md)

1. Install review misses snapshot differences: fixed with the tree diff above.
2. The checkout checks verify less than stated: fixed. README says what `status --porcelain`
   covers (ignored files don't show), that a failed check leaves the installed keydrop at
   `$sha` but the checkout elsewhere, and that the filler's own check reads only the index.
3. Shutdown and strike rules incomplete: fixed. README lists the failed store and the 50
   request cap, `status` includes ended requests whose teardown is retried, the vault's end
   conditions (TTL, Done, five bad requests, 400 requests), and the threat model names every
   failure that counts and what an uncounted one is answered with.
4. `$(...)` drops trailing newlines: fixed in README `get`.
5. `--length 0`, stdin normalization and the picker limit: fixed. README says 0 means the
   default, that a piped plain secret is also trimmed of surrounding whitespace, and that a
   file at the shown limit can still be refused. `--length 0` taking the default is the code's
   behaviour, left as is.
6. `put` audit and exits: fixed. The origin refusal is audited with or without `--replace`
   (it is checked first); a keychain-lookup error or timeout is audited; a missing login
   keychain at that check exits 1 unaudited; the exit 2 and exit 1 lists name size, piped
   input over 8192 bytes, and field limits.
7. "A refused request exits 2": fixed, tied to policy and schema refusals, with a bad TTL, a
   pending name and a missing owner login at exit 1.
8. `run` diagnostics: fixed in part. The traceback applies once the login keychain is found
   (a timeout finding it is the one-line message), and the one-line rule now excepts that
   traceback. Not changed: the claim that an empty executable string raises an uncaught
   `ValueError`. `keydrop run name -- ""` gets `PermissionError` from `Popen` and exits 126,
   which README already says.
9. Form detection and submission: fixed. README "What it does" gives the selector order, the
   waits, the two-step flow and the submit click or Enter.
10. Output and setup exceptions: fixed in README "What it reports" and the filler header:
    `--help` on stdout, the stderr lines that add usage, install text or Playwright's first
    line, "browser closed" for any error after filling, and the full exit 2 and 3 lists,
    git listing failure included.
11. Lookup and test claims: fixed. Package self-reference is in the lookup order; the cwd test
    and the probe are described as what they check (resolution, no browser launch).
12. Stop, deadlines and route ownership: fixed. `--stop` succeeds only with no route on the
    home port; the Stop button answers before teardown; a failed teardown is retried; the
    deadline bounds reading and a running store can finish; outside the sweep a page's own
    teardown and `home --stop` remove a route by shape without the ledger.
13. Link possession equated with device compromise: fixed. The bullet is a compromised device
    signed in as the owner; the link alone also needs the owner's tailnet login or a local
    process.
14. Read-back wording: fixed in SPEC flow step 7 and the `get` table row.
15. Crash cleanup and deadlines: fixed. A killed process's route is closed by the next reap;
    §12 has the deadline and teardown differences.
16. Strike eligibility vs admission: fixed. I10 and C-26 say such a failure is not a strike and
    a right-token request is still served; auto-fetches "are not strikes"; §12 notes the
    request cap and home's S-REFUSED answer to cross-site Fetch Metadata.
17. Plain-HTTP exception: fixed, new §12 bullet.
18. Format details: fixed for `id` or `name`, the stray "`select` is an extra field kind", and
    "used" for the filename. Not changed: 5.4's "reads it back after every store". The reference does
    read the label back and classifies it as typed or plain; saying how it classifies is
    precision an implementer of another adapter doesn't need.
19. `max_bytes`: fixed in 5.4 and §12.
20. `Single secret` always offered: fixed, §12.
21. `put` origin and audit: fixed in 6.1 (origin before `--replace`) and §12 (note-write
    failure, `run` "except as noted above", `status` in the usage list).
22. `run` exceptions: fixed in §12 (both keychain messages, `no key named`, the traceback only
    after discovery, `-- ""` exits 126). Not changed: `--field` before the name. The command table
    shows the name first, and accepting another order as well refuses nothing the spec
    allows, so it isn't a difference a caller can trip on.
23. Page and state differences: fixed. §8 says which screens `reference/page.html` omits;
    §12 has the page shell and copy bullet and the ignored shared form fields.
24. Vault writes and delete: fixed in 7.4 (where each refusal returns, delete offered only via
    confirm), C-24 ("no item"), and §12 (the server doesn't check the confirm was shown).
25. Persistence and adapter: fixed in C-26 (the hourly write limit persists), §12 (`get` and
    `list` shapes, home's per-minute limit resets on restart).
26. History framing: fixed. The raw-storage, `Rotate`, suites, userspace-forwarding,
    temporary-file and TTL passages state the current facts.
27. Filler header too absolute: fixed with the header rewrite (output streams, the waits'
    errors, lookup bases, git listing failure in the exit comment).
28. "Fixed" summaries in 1125e overstate: not edited in place, since that section is a dated
    record (item 29). Corrections, current as of this round: the checkout checks have the
    scope in items 1 and 2 above; README's exit 3 list and the source comment now include git
    listing failure; the `run` timeout distinction is item 8; the `put` ordering is item 6;
    the Playwright resolution test confirms a package resolves, not that a browser starts.
29. Review log as history: left as is. This file is a dated record of each round by design.

Tests on this round, each at umask 022 and 077:

- `tests/keydrop-test`: `all passed`, exit 0, both umasks.
- `tests/keydrop-home-test`: `all passed (0 failed)`, exit 0, both umasks.
- `tests/keydrop-management-test`: `Ran 52 tests`, `OK`, exit 0, both umasks.
- `tests/keydrop-review-test`: `Ran 40 tests`, `OK`, exit 0, both umasks.
- `tests/fill-login-test`: `all passed`, exit 0, both umasks, browser cases skipped
  (Playwright isn't installed where the filler looks). The new tracked-file fixtures don't
  need a browser and ran.

## Fix round 1125g: non-ASCII paths, review diff flags, pinned Playwright, cold read

Base ffa20e9 on card/key-7. Inputs: the security re-review of c5c676a..ffa20e9 and a cold
read of the docs at ffa20e9 (59 items, 19 marked wrong).

### Security Medium: non-ASCII letters folded to ASCII got past the check

Fixed. `trackedModuleSource()` in `contrib/fill-login.mjs` now refuses any tracked path with
a non-ASCII character before the node_modules and npm-file checks, with exit 3 and
`the checkout tracks a path with a non-ASCII character; not loading Playwright from it`. I
picked the refusal over NFKC plus a case round trip: keydrop tracks no non-ASCII path
(`git ls-files -z` has none), and the refusal also covers folds nobody has listed. With
non-ASCII refused first, the remaining checks only ever lowercase ASCII.

Checked on this volume which lookalikes APFS folds: `node_moduleſ` (U+017F) and `pacKage.json`
(U+212A, Kelvin sign) resolve as `node_modules` and `package.json`. A zero-width joiner and a
fullwidth `ｓ` do not.

New fixtures in `tests/fill-login-test`, each expecting exit 3 and that message:
`node_moduleſ/playwright`, a top-level `package.jſon` (self-reference), and `contrib/pacKage.json`
with the Kelvin sign. Run against the ffa20e9 filler, the new test exits 1 with
`FAILED 3`. The first two load the planted module there. The Kelvin one already exited 3 at
ffa20e9 (JavaScript's `toLowerCase` maps U+212A to `k`) and fails only on the message.

Repro by hand: a git checkout tracking `node_moduleſ/playwright` with a fake module that
writes a marker file when imported, filler run with `--url https://127.0.0.1:9/login` and a
dummy credential on stdin.

- ffa20e9 filler: `fill-login: couldn't start the browser: fake playwright`, exit 3, marker
  written (the planted module was imported).
- This round's filler: `fill-login: the checkout tracks a path with a non-ASCII character;
  not loading Playwright from it`, exit 3, no marker.

README "Install" and "Reviewing and starting it" now say what the code does: refused for any
non-ASCII path, and node_modules and the npm files in any letter case.

### Security Lows

- Playwright-missing error printed the old install command: fixed. It now points at the
  README "Playwright" paragraph and gives no command, so there is one install command to keep
  current. README's stderr description says the same.
- `.gitattributes` could hide contents from the review diff: fixed. README's review line, its
  empty-tree variant and skills/keydrop-setup step 2 use `git diff --text --no-textconv
  --no-ext-diff`.
- Playwright installed unpinned: fixed. The README command installs `playwright@1.64.1`
  (`playwright` pins its `playwright-core` exactly). It is a stable release installed
  elsewhere on this machine (1.65.1 is too); no registry was queried, so bumping it is a
  one-line change in README whenever the owner picks a newer one.

### SKILL step 2: the human runs the review

Fixed. The agent resolves `$sha`, gives the user the diff command to run in their own
terminal, doesn't run, relay or summarise it, and installs only after their yes.

### Cold read: the 19 items marked wrong

3. README `merge --ff-only` wording: right. Rewritten: it fails if the checkout diverged, does
   nothing if the checkout already contains `$sha`, and the `test` line catches both a wrong
   commit and local changes.
4. Status check misses ignored files: right about the doc. Decided doc side: ignored files
   (`node_modules/`, `package.json`, `package-lock.json`, `__pycache__/`) can't arrive by fetch
   or merge, only from a command run in the checkout, so they aren't part of what a review
   covers. README says that, and no longer claims npm reads only reviewed files ("any tracked
   npm file there is one you reviewed").
7. Request caps: right. README says requests for another host name aren't counted, and adds
   route loss to both lists and `cancel vault` to the vault list.
11. `--note` over 200 exits 1: right. README names it as the exception to "bad arguments exit 2".
20. Two-step needs a password: right. README says so, and that a username-only credential is
    filled and submitted once.
22. A single failure line doesn't mean nothing was filled: right. README rewritten;
    `stopped` is said to apply once the browser is up.
23. Playwright search order: right. README describes the three starting points, each a full
    Node resolution, the skip for a package without `chromium` and the stop on a load failure.
29. Verification inside the adapter: right. §12 "Partial adapter seam" says `store` reads back,
    compares digests and checks the label itself.
30. No route read-back before listening: right. New §12 bullet "Route start".
35. §8.1 promised a file within `max_bytes` always fits: right. 8.1 now says the whole-item
    check (I13) can still refuse it.
40. `put` audit on a discovery failure: right, and the README line was wrong too. Login-keychain
    discovery is cached after the first call, and the size check makes it first, so a discovery
    failure always shows as "too long for the keychain", exit 2, no log line. Fixed in §12
    `put` audit and README (also covers item 10).
41. Stale-form rules: right. §12 "Strikes and limits" adds home's bare 404 for a bad token on a
    request that isn't strike-eligible, home's pre-start token treated as aged out, and the
    fixed per-page token on one-shot and vault pages.
43. Route refusal and I10: right on both. 7.2 "Bad requests" excludes a lost route (it ends the
    page), and §12 points at 7.2 instead of I10. The prefix point (`/favicon` matches more than
    `/favicon.ico`) is not changed: the spec's three paths are what a browser fetches.
44. `type="password"` on file inputs: right. 7.3 says every typed input for a `secret` field.
47. Smoke test: right. SPEC 10.3 and SKILL 4.2 say a string without surrounding spaces, delete
    with the implementation's own delete (the reference: the vault page, no CLI), and
    `get --field` per credential field.
48. `run` and `Couldn't read the keychain.`: partly false. `run` can print it: `item_typed()`
    calls `STORE.list()`, and `keychain_entries()` raises that message when `dump-keychain`
    fails. What was wrong is the parenthetical "(no login keychain found)"; §12 now names both
    causes.
49. `reference/page.html` "every screen": right. SKILL says the request page's screens except
    S-TOO-LONG and S-TOO-BIG, and not the vault or home pages.
54. `$(...)` drops trailing newlines: right. SKILL says so and sends such values through `run`.
58. Filler header on errors: right. Header says errors after `filled` print `browser closed`
    and before it `couldn't fill the form`.

Item 51 (filler doesn't recheck HEAD equals `$sha`): doc side. The filler has no record of which
commit was reviewed, so it can't check it. README and SKILL now say the checks must still pass
when the filler is used, and the filler doesn't recheck them.

### Cold read: misleading and unclear items

Fixed, cheap or in a paragraph already being edited: 2 (first clone: the diff shows at most what
landed since cloning), 9 (README says a credential's username is printed), 10 (with 40), 25
("the serving process exits 0"), 42 (`Link ends` only on a surface with a deadline), 45 (C-02
names the fake `security`), 50 (the "same rule as step 4.1" sentence removed), 51, 52 (`select`
fields), 53 (SKILL: a name shown as `teardown failed` has ended), 55 (`put` never prints it,
instead of "never touches stdout"), 56 (fake `security`, "checking" not "prove"), 59 (header points
at `loadPlaywright()` for the bases and names the non-ASCII refusal).

Not fixed, non-blocking. Each is a real edge Sol found; the reason is why the doc stays as is:

- 1: the intro is a two-line summary; the file picker and the form returning on a bad submit are
  in the request section.
- 5: the loader lowercasing `owner_login` makes "exactly as" stricter than needed, not wrong;
  which `home` subcommands skip the owner check is in the `home` paragraph.
- 6, 14, 36: how `--type`, `--template`, `--schema` and `--fields` combine, and the schema
  limits, come back as error messages; listing them would double the synopsis.
- 8, 13, 16, 17, 18: ordering and boundary edges (note write after store, an earlier config
  failure exiting 1, the two size limits, a repeated `--field value`, non-OSError startup
  failures). Each fails with a plain message, and the docs give the rule a caller relies on.
- 12, 15, 37: field policy reaching custom names and `put --url`, and where the type is
  stored, matter to an implementer of another vault adapter; worth a §12 pass of their own,
  not a line each here.
- 19: "with `--replace`" already means a new write; adding that it replaces the whole item
  would restate it.
- 21: the completion check is documented as a heuristic that doesn't prove the login worked.
- 24: true that the plist only lacks an environment block; the effect for a launchd job is
  the same, since launchd gives it no keydrop overrides.
- 26, 31, 43 (prefixes): the full screening order is a §12 rewrite; the docs give the order
  that decides an outcome a reader sees.
- 27, 28, 32, 34: reap, watchdog and deadline internals; §12 "Deadlines and teardown" holds the
  guarantees and these are implementation detail below them.
- 33: optional surfaces' writes keep the listener up by design (3, "Optional surfaces"); I7's
  store trigger is read with that section.
- 38, 39: `status` running reap first and stdin trimming are both in README.
- 46: C-17's citation is incomplete (the request and vault `--http` tests aren't named); fixing
  it means checking test names against the conformance list, left for the next renumbering.
- 57: the filler reports each bad input with its own line; the header names the keys.

Tests on this round, each at umask 022 and 077:

- `tests/keydrop-test`: `all passed`, exit 0, both umasks.
- `tests/keydrop-home-test`: `all passed (0 failed)`, exit 0, both umasks.
- `tests/keydrop-management-test`: `Ran 52 tests`, `OK`, exit 0, both umasks.
- `tests/keydrop-review-test`: `Ran 40 tests`, `OK`, exit 0, both umasks.
- `tests/fill-login-test`: `all passed`, exit 0, both umasks, browser cases skipped
  (Playwright isn't installed where the filler looks). The new non-ASCII fixtures need no
  browser and ran.

## Fix round 1125h: checkout rules that rewrite the filler, rename detection

Base 689b8b0 on card/key-7. Input: two findings from the security re-review of 689b8b0.

### Medium: a `.gitattributes` rule made the checked-out filler differ from the reviewed blob

Fixed in the filler, with a limit stated below. `trackedModuleSource()` is now
`checkoutProblem()` and runs before stdin is read, not after. In the nearest git checkout
above the filler it refuses, exit 3, with `...; not running from it`:

- the filler's file on disk differing from its index blob: `git hash-object --no-filters
  contrib/fill-login.mjs` against `git rev-parse --verify -q :contrib/fill-login.mjs`, or the
  filler not being in the index;
- any tracked `.gitattributes` (basename compared ASCII-lowercased);
- the earlier checks (non-ASCII paths, node_modules, npm files), unchanged.

I kept the `.gitattributes` refusal although the byte check covers the filler's own bytes:
the filler runs from the checkout and is the one place that inspects it before the credential
arrives, a rule can rewrite every other checked-out file too, and keydrop tracks none, so the
refusal costs nothing today. `.lfsconfig` isn't refused separately: lfs needs a `filter=lfs`
attribute, and a tracked `.gitattributes` is refused.

The limit: the check runs inside the file it checks. A changed filler whose payload sits above
the check (top level, or before `checkoutProblem()` in `main()`) runs it anyway. Only the
review diff can catch that, so README and SKILL step 2 now say a diff that adds a
`.gitattributes` is a reason not to install. Not tested; it follows from the order code runs.

The brief's SHIFT_JIS shape doesn't apply to this filler as written: iconv's SHIFT_JIS has no
byte for ASCII backslash or tilde, and the filler has both, so git prints `error: failed to
encode 'contrib/fill-login.mjs' from UTF-8 to SHIFT_JIS`, leaves the file in UTF-8 and still
exits 0. The same attack works with CP932, which keeps ASCII: the katakana `ソ` (U+30BD) is
bytes `83 5C`, so `const s = "ソ"; // "; <payload>` reads as a comment in the diff and Node
runs the payload. That is the fixture.

New fixtures in `tests/fill-login-test`, each a second commit that adds the rule, then the
filler is checked out again:

- `working-tree-encoding=CP932` with the payload after `readCredential()`: exit 3, byte check
  message, no marker.
- `eol=crlf`: exit 3, byte check message.
- `ident` with a `$Id$` line: exit 3, byte check message.
- a harmless tracked `.gitattributes` (`*.md linguist-documentation`): exit 3, `the checkout
  tracks a .gitattributes; not running from it`.

The fixture doesn't assert `git status` is clean: in a checkout written in the same second as
the index, git re-reads the file and reports ` M`; otherwise it reports nothing. So `status`
can't be relied on either way.

Break-it: the new test against the 689b8b0 filler exits 1, FAILED 19 (the 15 older refusals
fail on the changed message suffix, the four new ones on outcome). With the 689b8b0 filler's
one non-ASCII character (`ſ` in a comment, which CP932 can't encode) replaced by `s`, the CP932
fixture there exits 3 with the Playwright-missing message and the marker written: the payload
ran. The `eol` and `ident` fixtures exit 3 with the Playwright-missing message. I also made the
filler pure ASCII (the comment now writes `ſ`), so nothing in it blocks an encoding.

Repro by hand, dummy credential `{"username":"u@example.com","password":"dummy-pw",...}`, a
checkout with the CP932 rule and payload as above, `--url https://127.0.0.1:9/login`:

- 689b8b0 filler (ſ replaced): `fill-login: Playwright isn't installed where this script
  looks. ...`, exit 3, marker written.
- This round's filler: `fill-login: this file differs from its blob in the checkout's index (a
  .gitattributes or core.autocrlf rule, or an edit); not running from it`, exit 3, no marker.

A side effect for anyone editing the filler: an unstaged edit now counts as a difference, so
`git add` it before running it. README says so.

Docs: README's review paragraph says the diff shows files as git stores them, names the rules
that change checked-out bytes, and says not to install a commit whose diff adds a
`.gitattributes`. README "Install" and "Reviewing and starting it", the exit 3 list, SKILL
step 2 and the filler header say what the filler now checks and that the byte check can't
catch code running before it.

### Low: rename detection hid a moved file's content

Fixed. `--no-renames` is on the README upgrade command, its empty-tree variant and SKILL step 2.

Repro: a commit that renames a tracked `notes.txt` holding
`contrib/fill-login.mjs working-tree-encoding=CP932` to `.gitattributes`.

- `git diff --text --no-textconv --no-ext-diff HEAD~1 HEAD`: `similarity index 100%`,
  `rename from notes.txt`, `rename to .gitattributes`, no content, exit 0.
- With `--no-renames`: `new file mode 100644` for `.gitattributes` with the
  `+contrib/fill-login.mjs working-tree-encoding=CP932` line, and the deletion of `notes.txt`,
  exit 0.

Tests on this round, each at umask 022 and 077 (load average about 15 during the run):

- `tests/keydrop-test`: at 022 the first run stopped with `TimeoutError: timed out` on the
  vault `replace` POST (the test allows 5 s per request; `keydrop` is unchanged this round);
  rerun alone, `all passed`, exit 0. At 077 `all passed`, exit 0.
- `tests/keydrop-home-test`: `all passed (0 failed)`, exit 0, both umasks.
- `tests/keydrop-management-test`: `Ran 52 tests`, `OK`, exit 0, both umasks.
- `tests/keydrop-review-test`: `Ran 40 tests`, `OK`, exit 0, both umasks.
- `tests/fill-login-test`: `all passed`, exit 0, both umasks, browser cases skipped
  (Playwright isn't installed where the filler looks). The four new fixtures need no browser
  and ran.

## Fix round 1125i: escape bytes in the review diff, Sol cold read of fa2f9bc

Base fa2f9bc on card/key-7. Input: one Medium from the security re-review of fa2f9bc, and
Sol's cold read of the fa2f9bc docs (items cited by number from that read).

### Medium: the review diff passed terminal escape bytes through raw

Fixed in the docs and in the filler.

- Every review command now ends `| LC_ALL=C cat -v | less`: the README upgrade command, its
  empty-tree form and SKILL step 2. One sentence in each says why: `cat -v` prints control and
  non-ASCII bytes as `^[` and `M-` sequences, so an escape code can't hide a line, whatever
  `LESS` is set to.
- The filler refuses its own source, exit 3, if it holds any byte other than printable ASCII
  (0x20 to 0x7e) and newline: `this file holds a byte other than printable ASCII and newline;
  not running from it`. The filler has no tabs, so none are allowed. This also refuses a CR
  and a bidi override (U+202E). Like the byte check, it can't stop a payload placed above it;
  the `cat -v` in the review command is what covers that.
- CP932 and CRLF rewrites are now refused by this check, since it runs first; the `ident`
  fixture still reaches the index comparison.

Repro, a commit adding `/* ESC[8m */ evil(); /* ESC[0m */`:

- raw `git diff --text --no-textconv --no-ext-diff --no-renames HEAD~1 HEAD`: the bytes `033 [ 8
  m` pass through (seen with `od -c`), exit 0.
- piped through `LC_ALL=C cat -v`: `+/* ^[[8m */ evil(); /* ^[[0m */`, exit 0.

Filler repro, dummy credential `{"username":"u@example.com","password":"dummy-pw",...}`, a
checkout whose committed filler has that concealed line after `readCredential()` writing a
marker:

- fa2f9bc filler: `fill-login: Playwright isn't installed where this script looks. ...`, exit
  3, marker written (the payload ran).
- this round: `fill-login: this file holds a byte other than printable ASCII and newline; not
  running from it`, exit 3, no marker.

### Sol items

- **8, fixed (doc command).** `test -z "$(git status --porcelain)"` passed when `git status`
  failed with nothing on stdout. Repro with `git -C /nonexistent`: old form exit 0. The test
  line is now `s=$(git -C ~/src/keydrop status --porcelain) && test -z "$s"`; same repro, exit
  128. The README now says the line fails unless `git status` succeeds and prints nothing, and
  that git compares files after its own conversions, so it can call clean a file whose bytes
  differ; the filler checks its own bytes without conversions. SKILL step 2 matches.
- **13 and 30, fixed.** README and SKILL now say the review diff shows changes committed
  between its two commits, and the byte check catches disk against index for the filler, if
  the filler reaches it.
- **37, fixed.** The exit-code comment says 1 covers SIGINT, SIGTERM or SIGHUP after the
  browser starts, and a signal that kills the filler shows as 128 plus its number from
  `keydrop run`. README item 17 (`stopped`) says the same.
- **39, fixed in code.** The filler now refuses, exit 3, when no `.git` is above it after Node
  resolves symlinks: `this file isn't inside a git checkout; not running from it`. Nothing
  documented running it standalone. A tracked symlink to a copy outside the checkout is
  refused the same way. The comment at `main()` and the function comment now say the checks
  can't tell whether the checkout is the reviewed commit. Repro: a loose copy of the filler,
  fa2f9bc: Playwright-missing message, exit 3 (the checks were skipped); this round: the new
  message, exit 3. `test_cwd_playwright_is_not_loaded` now puts its copy in a git checkout
  and asserts it wasn't refused on checkout grounds, so it still tests module resolution.
- **1, fixed.** README says the diff says nothing about local edits or a commit HEAD moved to
  without the review.
- **4, fixed.** README says the filler refuses a checkout that tracks a `.gitattributes`
  anywhere, not only one the diff adds.
- **9, 10, fixed.** Ignored files show nowhere "whoever wrote them"; on a failed check the
  installed `keydrop` is "whatever the `install` line wrote".
- **14, fixed.** "The filler's path checks skip untracked and ignored files."
- **21, 22, fixed.** The `.gitattributes` refusal stops a tracked rule; `.git/info/attributes`
  and git config aren't checked. "An unstaged edit to the filler counts as a difference."
- **25, 31, fixed.** README's Playwright paragraph says npm reads tracked npm files before the
  filler runs any check, and names `package.json` and `package-lock.json` instead of
  `package*.json`, matching `.gitignore`.
- **27, fixed.** The Tests section lists the new refusals.
- **28, fixed.** SKILL step 2 tells the agent to give the user the command with the resolved
  SHA written out.
- **32, fixed.** SKILL says the filler doesn't recheck HEAD or `git status`.
- **36, 38, fixed.** Header and function comment rewritten to claim only what the code checks.
- **15, 34, not fixed, non-blocking.** "Never prints it" is about the filler's own output; the
  browser-start line is already named, and output from pinned Playwright is out of scope.
- **20, 24, not fixed, non-blocking.** Repetition between Install and "Reviewing and starting
  it" is kept so each section reads alone.

Break-it: the new `tests/fill-login-test` against the fa2f9bc filler exits 1, FAILED 7. The
three content fixtures (ESC, CR, U+202E), the tracked symlink and the loose copy fail on
outcome (each ran past the check). The CP932 and CRLF fixtures fail on message only: fa2f9bc
refused them through the index comparison.

Tests on this round, each at umask 022 and 077, load average 19 to 29 throughout:

- `tests/keydrop-management-test`: `OK`, exit 0, both umasks.
- `tests/keydrop-review-test`: `OK`, exit 0, both umasks.
- `tests/fill-login-test`: `all passed`, exit 0, both umasks, browser cases skipped
  (Playwright isn't installed where the filler looks). The new fixtures need no browser and
  ran.
- `tests/keydrop-test`: exit 1 in all four runs (batch and alone, both umasks), `TimeoutError:
  timed out` in `http.client` on the first localhost request after `log: store-failed`; one
  run also failed the ps-watcher positive control, which only fails when sampling is too
  slow. The fa2f9bc tree, run alone at load 20, fails the same way at the same point.
  `keydrop` and this test are unchanged this round.
- `tests/keydrop-home-test`: exit 1 in all four runs: `nonnumeric port: 'None'` (home didn't
  register within the test's 10 s), `KeyError: 'Web'` and `TimeoutError: timed out`. This
  suite is unchanged and doesn't run the filler. Both suites need a rerun on a quiet host.

## Fix round 1125j: long lines in the review pager, Sol cold read of 0694cb3

Base 0694cb3 on card/key-7. Input: one Low from the security re-review of 0694cb3, and the
seven wrong claims and nine misleading passages in Sol's cold read of 0694cb3 (cited by
number from that read).

### Low: a long printable line could hide its end in the pager

Fixed in the docs. `cat -v` passes tabs raw, so a comment padded with spaces and tabs could
push a top-level `await import(...)` past the right edge when the reviewer's `less` runs with
`-S`.

- Every review command now runs the diff into a temporary file and pages it with
  `LC_ALL=C cat -vt "$d" | fold -w 80 | less`: the README install block, its empty-tree form
  (now described as "replace `HEAD` with the empty tree") and SKILL step 2.
- `fold` was picked over `less -+S` because it holds whatever the pager does, including `-S`
  typed while reading, which `-+S` doesn't cover. The width is 80 rather than the suggested
  120: with `-S` on an 80-column terminal, a 120-column line still hides columns 81 to 120.
- README now says the content check has the same limit as the index check: both run in
  `main()`, after any top-level code has run.

Repro in a throwaway repo, a commit adding `// harmless comment`, 150 spaces, 30 tabs, then
`await import("data:text/javascript,PAYLOAD_MARKER");`. Run in a pseudo-terminal with `script`,
`LESS=-S`, quitting with `q`, then counting `PAYLOAD` in the captured screen:

- old pipeline (`| LC_ALL=C cat -v | less`), 120 columns: the line shows as `+// harmless
  comment` and blanks, `PAYLOAD` count 0 (hidden). The `cat -v` output line is 252 bytes.
- new pipeline, 80 and 120 columns: count 1 in each. The tail shows as a run of `^I` then
  `await impo` / `rt("data:text/javascript,PAYLOAD_MARKER");` on the folded line.

### Sol wrong claims

All seven checked against 0694cb3; all seven hold.

- **1, fixed (doc command).** The review pipeline returned `less`'s status, and a failed
  lookup left `$sha` set. Repro in a repo with no `origin`: `sha=$(git rev-parse origin/main)`
  exits 128 and leaves `sha='origin/main'` (rev-parse echoes its argument); the old diff
  pipeline exits 0 with an empty pager. With `sha` empty, `git show "$sha":keydrop` reads
  `:keydrop`, the index blob. Now: the first line is `sha= && git fetch ... && sha=$(git
  rev-parse --verify -q 'origin/main^{commit}') && echo "$sha"` (same repro: exit 128,
  `sha=''`); the review line writes the diff to a temp file and pages it only if git succeeded
  (same repro: exit 128, no pager); the install line starts `test -n "$sha" &&` (exit 1,
  nothing installed). `keydrop-home-test`'s install-block test runs the new block.
- **2, fixed (doc command).** `status.showUntrackedFiles=no` hid an untracked file. Repro with
  an untracked `stray.mjs` and that setting: old test line exit 0; with `--untracked-files=all`,
  exit 1 and `?? stray.mjs`. README now lists `.gitignore`, `.git/info/exclude` and the global
  excludes file as what hides an untracked file. SKILL step 2 matches.
- **3, fixed.** `check_policy` runs in `submitted_item` when storing; `run` and the filler
  never check it. README now says storing the credential needs the policy, and that `run` and
  the filler read an item already stored whatever the policy says now.
- **4, fixed.** README gives the default selector as `input[type="password"]`, in both places.
- **5, fixed.** README says the heuristic doesn't check the origin, and that an error page on
  any site passes it when that page shows no password or code input.
- **6, fixed.** Handlers are installed after the browser starts and before `goto`, so `stopped`
  can be the only line. README now says that, and that before then (or for another signal)
  `run` reports 128 plus the signal's number. The exit-code comment says the same. Not
  changed: a signal during the shutdown after `signed in` still prints `stopped` with exit 0;
  the README wording ("or follow any of the others") covers it.
- **7, fixed.** README says the filler writes nothing to stderr for operational outcomes but
  Node and Playwright can. "the others are one fixed line" is now "each of the others is one
  fixed line". `couldn't read this file` is in the exit-3 list in README and the comment. The
  stdin loop is now inside a `try`, failing with `fill-login: couldn't read stdin`, exit 2;
  README's exit 2 now says "stdin that can't be read". Not reproduced: a directory on stdin
  (`< /` in bash) reads as empty and gets the existing `not a JSON object` line, exit 2, and
  no other way to make the read throw was found. The guard only changes what an exception
  would print.

### Sol misleading passages

- **1, fixed.** README calls the diff the net change between the two commits, as changed lines
  with context, and the empty-tree form a diff of additions. SKILL step 2 now has the agent
  write out both the base (`git rev-parse HEAD`) and the target SHA.
- **2, fixed.** README and SKILL call the `merge` a one-time step and the `test` line the check
  to repeat; "both lines/checks pass" is now "the `test` line passes". Not changed: the filler
  checks the index, so a staged byte-identical edit passes it; README already says no check
  compares the checkout with the reviewed commit.
- **3, fixed.** README says `run` stops before starting the filler if a named `--field` isn't
  stored, so a one-field item needs only that field and `url`.
- **8, fixed.** README says ignored `package.json`, lockfile and `node_modules` don't show in
  `git status`, the filler allows them, and to delete any you didn't make before installing
  Playwright.
- **4, not fixed, non-blocking.** The http rule is already in "The site"; repeating it in the
  storage instructions adds a cross-reference for a test-only flag.
- **5, not fixed, non-blocking.** The search order is described; the gap between the element
  check and the Playwright fill is an implementation detail with the origin rechecked first.
- **6, not fixed, non-blocking.** README says the timeout starts after the two-second wait and
  excludes loading; browser shutdown is short and not a promise anyone relies on.
- **7, not fixed, non-blocking.** "skipped" versus "moves to the next base" is a wording
  difference with the same outcome for anyone installing Playwright.
- **9, not fixed, non-blocking.** Sol calls the existing `status` text accurate shorthand; the
  reap is internal.

## Fix round 1125k: pager width, install prompt

Base ea0d025 on card/key-7. Input: two Lows from the security re-review of ea0d025, both in
the documented commands, and the leftover `cat -v` in a filler comment.

### Low 1: `fold -w 80` only covered terminals at least 80 columns wide

Fixed in the docs (README install block and prose, SKILL step 2). The pager line is now
`LC_ALL=C cat -vt "$d" | fold -w "$(tput cols || echo 80)" | less -+S`, so both fixes the
review offered are in, because each covers a case the other misses:

- `fold` to the terminal width holds if `-S` is typed while reading.
- `less -+S` holds when `LESS` has `-S` together with `-N`: line numbers take about eight
  columns, so a line folded to the full width is still cut.
- Not covered, and README says so: typing `-S` with line numbers on, or narrowing the window
  while reading.

`tput cols` is written without `2>/dev/null`. macOS's `tput` reads the window size from its
stderr, so with stderr sent to `/dev/null` it falls back to terminfo's 80 on any terminal.
Checked in a 70-column pseudo-terminal: `$(tput cols 2>/dev/null || echo 80)` prints 80,
`$(tput cols || echo 80)` prints 70. With no `TERM`, `tput` fails and the `|| echo 80` branch
gives 80 (its error goes to stderr).

The "whatever your `LESS` setting" claim is gone. README now says what each part covers and
what still hides a line end.

Repro: a file whose one line is 63 or 72 `x` then `PAYLOAD`, paged in a 70-column
pseudo-terminal (Python `pty`, `TERM=xterm`), quit with `q`, counting `PAYLOAD` on screen:

| pipeline | LESS=-S | LESS=-SN |
|---|---|---|
| `fold -w 80 \| less` (ea0d025), 72 x | 0 (hidden) | 0 (hidden) |
| `fold -w "$(tput cols 2>/dev/null \|\| echo 80)" \| less`, 72 x | 0 (hidden) | 0 (hidden) |
| `fold -w "$(tput cols \|\| echo 80)" \| less`, 63 x | 1 | 0 (hidden) |
| `fold -w "$(tput cols \|\| echo 80)" \| less -+S`, 72 x and 63 x | 1 | 1 |

### Low 2 (pre-existing): installing didn't depend on the review

Fixed in the README install block:

- The `diff` line ends `|| sha=`, so a failed `mktemp`, git or pager empties `$sha`.
- The install line is now `test -n "$sha" && printf 'install %s? [y/N] ' "$sha" && read -r a
  && test "$a" = y && ...`, so it installs only after a typed `y`.
- SKILL step 2 is unchanged: the agent already waits for the user's yes.

Repro, zsh on a 70-column pseudo-terminal: a throwaway HOME, a clone, and an origin with a
commit adding `bad`. The README block runs as one `zsh -f -c` script. The driver quits the
pager with `q` once the diff shows, then answers the prompt.

- ea0d025 block, answer `n`: no prompt, installed `bad`, exit 0. Same with `y`.
- New block, answer `n`: prompt `install <sha>? [y/N]`, nothing installed, exit 1.
- New block, answer `y`: prompt, installed `bad`, exit 0.

`keydrop-home-test`'s `test_install_line` now feeds `y` on stdin and adds four cases, each in
its own throwaway HOME: answers `n`, empty and `yes` install nothing, and a `git` function
that fails only `diff` gets no prompt and no install. Against the ea0d025 README the test
reports 5 failures (the prompt check, the three answers, the failed diff); against this
README, 0.

### Filler comment

`contrib/fill-login.mjs` line 190 now says the review command pipes through `cat -vt`.

### Tests

Run on 29d09bb (this round's code commit). A first run on the uncommitted tree failed three
fill-login-test checks with exit 3: the filler refuses its own file when it differs from the
index, which is the behaviour under test. They pass once committed.

| suite | umask 077 | umask 022 |
|---|---|---|
| fill-login-test | exit 0 | exit 0 |
| keydrop-management-test | exit 0 | exit 0 |
| keydrop-review-test | exit 0 | exit 0 |
| keydrop-test | exit 1 (load 26 to 37); retry exit 1 (load 13 to 30) | exit 1 (load 30 to 43) |
| keydrop-home-test | exit 1 (load 26 to 29); retry exit 1 (load 13 to 23) | exit 1 (load 28 to 34) |

- The load averages in this run were two to three times those of the 1125j run.
- keydrop-test: the first runs time out on a localhost request in `test_local_flow`. On the
  retry, the only failure is the ps watcher control, which polls `ps` for 5 seconds for a
  canary on argv.
- keydrop-home-test: timeouts on localhost requests in `test_stale_after_restart` (077),
  a `get` (022) and `test_route_check_home` (retry). None of these read the README or the
  filler.
- `test_install_line`, the one test that runs the changed README block, was never reached in
  a full home run. Run on its own at umask 077 it passes all nine checks.

## Fix round 1125l: wording from Sol's cold read of 29d09bb

Base b62a14a on card/key-7. Input: Sol's cold read of the 1125k README and SKILL changes,
two BLOCKING and two NIT, all about what the documented commands claim.

### 1 (BLOCKING): the pager pipeline's status is the pager's

Fixed in wording, not with `pipefail`. README now says the `diff` line empties `$sha` if
`mktemp`, git or the pager fails, and that it doesn't check `cat` or `fold` because the
pipeline's status is the pager's. SKILL step 2 says the review command doesn't check `cat`
or `fold`.

Why not `pipefail`: quitting `less` before the end of a long diff kills `cat` or `fold` with
SIGPIPE, so with `pipefail` the `diff` line would empty `$sha` and refuse the install after a
normal review. Checked in zsh: `setopt pipefail; cat -vt big | fold -w 80 | head -1` returns
141. Setting it in the pasted block would also change the user's shell for the rest of the
session.

The `; rm -f "$d"` at the end masks the line's status, but `|| sha=` runs before it, so the
install line still sees the failure. No change there.

### 2 (BLOCKING): SKILL claimed padding cannot push text off screen

Fixed. SKILL step 2 now says what README does: `fold` uses the width measured when the
command starts, `less -+S` turns off a `-S` in `LESS`, and typing `-S` with line numbers on,
or narrowing the window while reading, can still hide the last columns of a line.

### 3 (NIT): `read -r a` trims spaces, so ` y ` approved

Fixed: the install line uses `IFS= read -r a`, and README says it installs only if the whole
answer is `y`. Checked in zsh and bash: with input ` y `, `read -r a` approves and
`IFS= read -r a` refuses.

`test_install_line` adds the answer ` y ` to the answers that must install nothing. Run alone
at umask 077 (load 18): against the b62a14a README, 1 failure (` y ` installed); against this
README, 0 failures, exit 0.

### 4 (NIT): "first line" pointed at `mkdir -p`

Fixed: README says "the line beginning `sha=`", and SKILL step 2 says "its line beginning
`sha=`".

## Fix round 1125m

Base d3cb291 on card/key-7. Input: Sol's cold review of d3cb291, three BLOCKING and three NIT.
Fixes in a79b6f8.

### 1 (BLOCKING): declining the install still let the merge advance the checkout

Fixed. The install line now ends in `|| sha=`, so any run that doesn't install (an empty
`$sha`, an answer other than `y`, or a failed `mktemp`, `git show` or `install`) empties
`$sha`. The merge line is now `test -n "$sha" && git -C ~/src/keydrop merge --ff-only "$sha"`.
The `test` line already failed on an empty `$sha` (HEAD never equals the empty string); README
now says so. README also says that after a declined install the checkout and the installed
`keydrop` are as they were.

`test_install_line` runs the install block and then the merge block from a clean clone that
origin is ahead of:

- Answer `y`: exit 0, `keydrop` installed as the reviewed commit, checkout HEAD is that commit.
- Answer `n`: exit 1, nothing installed, checkout HEAD unchanged.

Run alone at umask 077: against the d3cb291 README the `n` case fails (exit 0, HEAD moved);
against this README all 12 checks pass, exit 0.

### 2 (BLOCKING): the SKILL review command's status was `rm -f`'s

Fixed. The command now ends `less -+S; rc=$?; rm -f "$d"; echo "review exit $rc"`. The user
runs it in their own terminal, so its exit status never reaches the agent; the printed line
does. SKILL step 2 tells the agent to ask for that line and install only on `review exit 0`
plus a yes, and to run the merge only after the install succeeds.

Checked in zsh and bash against this repo: a valid base prints `review exit 0`; a base that
doesn't exist prints `review exit 128`.

### 3 (BLOCKING): "path checks skip untracked and ignored files"

Fixed. The filler lists paths with `git ls-files -z`, so a tracked file is checked even when
an ignore rule matches it. README now says "The path checks inspect tracked paths."

### 4 (NIT): the pipeline's status is the pager's only by default

Fixed in README and SKILL: by default the line doesn't check `cat` or `fold`, and with
`pipefail` set their status counts too.

### 5 (NIT): the test paragraph called every suite loopback

Fixed. README now says keydrop-test and keydrop-home-test run pages on 127.0.0.1 ports;
keydrop-review-test binds no port and uses socket pairs; keydrop-management-test uses no
sockets. keydrop-home-test needs `plutil`, `git` and `/usr/sbin/lsof`, and its install case
pipes `less` output, so it checks the printed diff and the prompt, not paging in a terminal.

### 6 (NIT): SKILL implied the suites cover every Spec 10.2 check

Fixed. SKILL step 4 says the suites cover C-19 (exact copy and status of every 7.2 state)
only in part, and to check the rest by hand by opening each state's page and comparing it
with 7.2.

### Tests (a79b6f8, umask 077, load 12 to 21)

All five exit 0: fill-login-test, keydrop-management-test, keydrop-review-test, keydrop-test,
keydrop-home-test (including both new merge checks).

## Fix round 1125n

Base 9517a9d on card/key-7. Input: Sol's recheck (all six 1125m items fixed) and one new
blocker. Fix in 324696e.

### 1 (BLOCKING): a failed `rm -f "$t"` emptied `$sha` after a good install

`... && install ... && rm -f "$t" || sha=` ran `sha=` when the install succeeded and only the
removal failed, so the merge was skipped though the binary had been replaced. The line is now
`t=; test -n "$sha" && ... && install -m 0755 "$t" ~/.local/bin/keydrop || sha=; test -z "$t" || rm -f "$t"`.
It empties `$t` first, so a `$t` left from an earlier run is never removed, and it never calls
`rm` with an empty argument. README's description says the removal doesn't affect `$sha`.
SKILL doesn't repeat the install line, so it is unchanged.

`test_install_line` adds a case: `rm` fails on the temp file after an install, run without
`bash -e` as in an interactive shell. Run alone at umask 077:

- Against the 9517a9d README: it fails (exit 1, binary installed, merge skipped).
- Against this README: every check passes, exit 0.

### Tests (324696e, umask 077, load 15 to 24, with another pod's keydrop suites running)

- fill-login-test, keydrop-management-test, keydrop-review-test: exit 0.
- keydrop-home-test: the first run had 3 rate-limit timing failures and passed every install
  check, including the new one. The retry exited 0.
- keydrop-test: exit 1 both times, `TimeoutError` on a localhost request, first in
  `test_vault_local`, then in `test_spec_credential`. This round changes only README.md and
  keydrop-home-test, and keydrop-test reads neither. It passed on a79b6f8 at load 12 to 21.

## Fix round 1125o

Base 3b94df2 on card/key-7. Input: Sol's recheck of 324696e. README prose under the install
commands only. The command lines and tests are unchanged.

- "removes its temporary file afterwards" now says the line tries to remove it and that the
  attempt never changes `$sha`, whether or not it works. The sentence about emptying `$t`
  first, so it only targets a file the line made, stays.
- "installs only if the whole answer is `y`" now says it installs only if the answer `read`
  returns is `y`, which is what `test "$a" = y` checks.
- Sol's blocker 2 (`~/.local/bin/keydrop` being a directory) is out of scope by decision and
  not acted on.

Tests: not run. keydrop-home-test reads only the README's indented command blocks, and those
are byte-identical to 3b94df2 (checked by diffing the indented lines before and after).

## Round 1129

Base ec61175 on card/key-7. Input: the 2026-11-29 review sweep's KEY-7 items and Sol's blocker 2
from the 1125n recheck, which this round no longer treats as out of scope.

### 1. An inherited DEBUG reached Playwright and the browser

`DEBUG=pw:api` logs each `fill()` with its argument, and `DEBUG_FILE` writes that log to disk.
Checked against playwright-core 1.64.1 with a dummy value: the log line is
`pw:api   fill("dummy-secret-9f3a")`. The filler now deletes `DEBUG`, `DEBUG_FILE`, `PWDEBUG`
and `PWDEBUGIMPL` from `process.env` before `loadPlaywright()`. The browser inherits that
environment. The README's filler section says so.

fill-login-test adds two checks:

- `test_debug_env_is_dropped`: a fake playwright in an untracked node_modules records which of
  the four variables it sees at import and in the environment given to the browser. Both lists
  must be empty.
- In `test_in_the_browser`: a real login under `DEBUG=pw:*` and `DEBUG_FILE`. Neither value may
  appear in stderr or the debug file.

Break-it, with the delete line removed: both fail. The fake saw all four variables at import
and at launch, and the debug file grew to 1,280,646 bytes. With the line in place, all pass and
the test read nothing from the debug file (the run reports 0 bytes, which the test also reports
when no file was made).

### 2. `~/.local/bin/keydrop` as a directory let the install "succeed"

macOS `install` has no `-T`, so a directory target gets the file put inside it and exits 0.
`$sha` stayed set and the merge ran. The install line now has two guards:

- When `$sha` is set, before the prompt, it refuses with
  `~/.local/bin/keydrop is a directory; not installing` when the path is a directory or a link
  to one.
- After a `y` and a successful `install`, it runs `cmp -s "$t" ~/.local/bin/keydrop`. Any failed
  comparison empties `$sha` and skips the merge, and nothing is rolled back. If the path became
  a directory while the prompt was open, the copy `install` put inside it stays there.

test_install_line adds three cases: a directory, a link to a directory, and a directory created
by an overridden `read` at the prompt. Break-it:

- On the ec61175 README the first two fail: exit 0, a `tmp.*` file inside the directory, HEAD
  moved.
- On the 5310abb README, which had only the pre-prompt check, the third fails: exit 0, HEAD moved.

### 3. run's no-field test matched any exit 2

`test_credential_without_field_is_refused` now asserts the exact stderr,
`keydrop: Credentials require run <name> --field <name> (one or more).`. That message is printed
only at keydrop:2813.

### Sol

- sol-1129 (5310abb), with A and C clean:
  - Blocker: the directory check ran only before the prompt. Fixed in cde7dbd with the `cmp`.
  - Nit: "only ever targets a file it made" was too strong. Narrowed to the path this run's
    `mktemp` returned.
- sol-1129-recheck (cde7dbd): the prompt-time race is closed, and the new case fails on 5310abb.
  - Blocker against the claim "`$sha` is set iff an executable is at the path": declined.
    It names a byte-identical 0644 file swapped in between `install` and `cmp`, or a removal
    or `chmod` after `cmp`. Each is the user changing their own `~/.local/bin` during or after
    the line, which no line can rule out. The README doesn't make the "iff" claim.
  - Nits: say the directory check runs before the prompt, and that a failed comparison leaves
    the copied file in the directory and skips the merge. Both done, in prose only (27af360).
- sol-1129-head (27af360), prose only. The SHAs, test names and keydrop:2813 check out.
  - Blocker: the prose read as if only the directory case cleared `$sha`, when any failed
    `cmp` does, with no rollback. Reworded.
  - Nits: the directory check needs `$sha` set, and the copy into the directory needs a `y` and
    a successful `install`. "The debug file is 0 bytes" also covered no file being made.
    All reworded, in prose only.

### Tests (final tree, umask default)

The host load didn't stay under 8. It dropped to 7.87 at 22:05 and was back to 9.5 by the time
keydrop-test started.

| suite | load (1 min) | result |
|---|---|---|
| fill-login-test, Playwright 1.64.1 via absolute NODE_PATH, chromium-1248 | 10 to 13 | exit 0, 68 ok, 0 skipped |
| keydrop-home-test (cde7dbd, same command blocks) | 9.6 to 13.4 | exit 0, 490 ok |
| keydrop-test (cde7dbd) | 9.5 to 9.6 | exit 1 after 161 ok: `TimeoutError`, the 5 s urlopen on a vault `delete-confirm` POST in `test_vault_local` |
| keydrop-test, urlopen timeout raised to 30 s locally (not committed) | 11.8 to 13 | exit 0, 310 ok |
| keydrop-management-test | about 12 | exit 0, 52 tests |
| keydrop-review-test | about 12 | exit 0 |
