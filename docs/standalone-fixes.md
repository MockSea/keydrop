# Standalone check: changes made

Report used: `docs/standalone-check.md` at commit
`b2c92f307c185f5b12649015875e6e6cd6a3ca7f` (branch `card/key-5`, KEY-5),
written against main `a699351`.

Based on: default branch `origin/main` at
`e824563927999500f520e6bbe7db960999be912c` ("Merge pull request #7 from
MockSea/card/key-8"). Every reference was checked against this commit
before changing anything.

## References the report marks as needed to build, run or test

| Reference | Report says | State at e824563 | Result |
|---|---|---|---|
| `keydrop:264`, `tailscale` falls back to `/opt/homebrew/bin/tailscale` only | Needed to run; replace with a list of usual install locations, refuse to start when none exists, document it | Unchanged from a699351 | Fixed |
| `keydrop:265` `/usr/bin/security` | Needed to run, macOS system path, no change needed | Unchanged | Not fixed: the report says no change is needed (a stated requirement, present on every Mac) |
| `keydrop:1389` `/usr/sbin/lsof` fallback | Needed to run, macOS system path, no change needed | Unchanged | Not fixed: same reason |

The report found no reference to another repository, a sibling directory or
a path under a specific user's home. Every other row it lists is marked not
needed to build, run or test, and is left alone.

### What the fix does

- `TAILSCALE_CANDIDATES` lists `/opt/homebrew/bin/tailscale` (Homebrew on
  Apple Silicon), `/usr/local/bin/tailscale` (Homebrew on Intel, and where the
  Standalone Tailscale app installs its optional CLI integration) and
  `/Applications/Tailscale.app/Contents/MacOS/Tailscale` (the CLI bundled in
  the App Store app, per Tailscale's macOS CLI docs).
- `find_tailscale()` returns a nonempty `tailscale` setting (config file or
  `KEYDROP_TAILSCALE`) as given, without checking it. Only when the setting is
  empty does it look further: `tailscale` on PATH, else the first candidate
  that is a file and executable, else "". A wrong configured path is not
  caught at startup; commands that talk to Tailscale then fail with
  `tailscale not reachable`.
- When the lookup returns "", `request`, `vault` and `home` refuse to start
  with a message naming the `tailscale` setting; `ts()` raises instead of
  running an empty path; `keydrop config` shows "(not found ...)".
- `ts()` passes `TAILSCALE_BE_CLI=1` in the child's environment, which
  Tailscale documents as the way to make the App Store app's bundled binary
  run in CLI mode. That was not tested against the bundled app (see below).
- The docstring and README "Configure" describe the lookup. The README notes
  that the supplied LaunchAgent sets no PATH, and recommends setting
  `tailscale` to a full path when the job's PATH lacks the Homebrew directory
  and the binary is elsewhere.
- `tests/keydrop-management-test` gains `TailscaleLookup` (5 tests).

Not verified: the Mac app path against a real install (no Tailscale app on
the machine used; it has Homebrew's tailscale).

## Other findings in the report

- Fourth suite missing from README "Tests" and CONTRIBUTING step 4: already
  resolved at e824563 (KEY-8 lists all four suites in both).
- Timing-sensitive checks under load: not a dependency, not changed here.

## Setup and tests from a fresh clone

Clone: `git clone -b card/key-10 /Users/<user>/projects/keydrop` into an empty
scratch HOME as `~/src/keydrop` (a local clone, so `origin` is the local
repository). Every command ran under `env -i` with only `HOME` (the scratch
directory), `PATH=/usr/bin:/bin:/usr/sbin:/sbin`, `TMPDIR` and `LANG`, so
python3 was `/usr/bin/python3` 3.9.6. That PATH does not include
`~/.local/bin`, so the installed copy was run by its absolute path,
`~/.local/bin/keydrop`, rather than as bare `keydrop`. The README install
block was run with `origin/card/key-10` in place of `origin/main`, since this
branch is not on main yet. Checked at commit `36b1935` (this note, committed
after it, is docs only).

| Command | Exit |
|---|---|
| `mkdir -p ~/.local/bin` | 0 |
| `git -C ~/src/keydrop fetch -q origin` | 0 |
| `sha=$(git -C ~/src/keydrop rev-parse origin/card/key-10)` | 0, 36b19356 |
| `git -C ~/src/keydrop log -p HEAD.."$sha" -- keydrop` | 0, empty (first install) |
| `t=$(mktemp) && git ... show "$sha":keydrop > "$t" && install -m 0755 "$t" ~/.local/bin/keydrop` | 0 |
| `git -C ~/src/keydrop merge --ff-only "$sha"` | 0 |
| `~/.local/bin/keydrop config`, no config file | 0; tailscale found at `/opt/homebrew/bin/tailscale` through the candidate list (not on PATH) |
| `~/.local/bin/keydrop config` with `{"owner_login": "you@example.com"}` | 0 |
| `~/.local/bin/keydrop status` | 0, "no pending requests" |
| `tests/keydrop-test` (first run) | 1, 114 s, load about 22: `socket.timeout: timed out` from urllib after "kdtest-outside-* item deleted" (the 5-second HTTP timeout) |
| `tests/keydrop-home-test` (first run) | 1, 533 s: `FAIL past 60 requests a minute: bare 429`, `FAIL flooded wrong-token requests aren't counted`, then `socket.timeout: timed out` |
| `tests/keydrop-management-test` | 0, 46 tests OK, 131 s |
| `tests/keydrop-review-test` | 0, 40 tests OK, 37 s |
| `tests/keydrop-test` (rerun, new clone at 586459e) | 1, 64 s, load about 17: same `socket.timeout` at the same submit (test line 536) |
| `tests/keydrop-home-test` (rerun, new clone at 586459e) | 1, 295 s: `socket.timeout: timed out` |
| Control: `tests/keydrop-test` in the same clean environment at `e824563` (origin/main), `2701b06` and `586459e` | 1, 1, 1 (load 15 to 24); each a `socket.timeout` from the 5-second HTTP timeout, at different steps (test lines 676, 676, 984) |

Both first-run failures are the load flake the repo's test notes describe
(5-second HTTP timeout; `test_flood`'s two rate-limit checks); other test
suites were running on the same machine at the time. The only change since
`2701b06`, where all four suites passed, is comments and the module
docstring: the parsed code of `keydrop` is identical and `tests/` is
unchanged. origin/main fails the same way under the same load, and the
failing step moves between runs. keydrop-test and keydrop-home-test still
need a clean run on a quiet machine (load under about 15) before merge.
