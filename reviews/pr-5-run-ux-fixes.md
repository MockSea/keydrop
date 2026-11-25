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
