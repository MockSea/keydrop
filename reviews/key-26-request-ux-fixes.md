# KEY-26 request experience fixes

All four KEY-25 findings are fixed. The local branch is `card/key-26`.

## Review and base

The source was `reviews/key-25-request-ux.md` at
`89aa57f23f0e383e5cccd5d936e216cd1a602002` on `card/key-25`.
The base is `73d90fdad86910df921f11d065abeb6f2f93011c`, the revision
reviewed by KEY-25 and shared by local `main` and cached `origin/main`.
The live remote was outside this check.

KEY-23's `card/key-23` at `8a3131290e74bcb88d569ea3acbc936c9f4e27e4`
has that same commit as its parent and adds only
`reviews/key-23-default-branch-recheck.md`. The KEY-9, KEY-14 and KEY-16
fix heads (`73e2716`, `82c9ec7` and `940657b`) are already ancestors of
the base. Using the base directly retains those fixes. The KEY-25
regressions below reproduce on that base.

## Findings and reproduction

The CLI probe used temporary HOME, state, config and file-backed fake
security, a temporary Tailscale stub and a dummy owner login. For GETs,
the probe used the shipped handler and an owner-header and route fixture
over a socket pair. No browser, tailnet or real Keychain was used. The
probe exited 0. CLI output below omits unrelated xcrun cache warnings.

| Finding | Disposition and rerun |
| --- | --- |
| 1. Bind errors reported as collisions | **Fixed.** Ran `keydrop request demo-secret --note "for the summariser" --ttl 15m` under the loopback bind restriction. Exit 1, empty stdout, stderr `keydrop: Operation not permitted: could not bind to 127.0.0.1:0`. A separate regression injects `EADDRINUSE` and confirms it still reports the port in use. |
| 2. Request help rejected | **Fixed.** Ran `keydrop request --help`. Exit 0 with empty application stderr. Stdout begins `Usage: keydrop request <name> [--note "what it's for"] [--ttl 15m] [--http]`, lists request types and field options, and ends with `Only the configured tailnet owner login can open the link and submit a value.` and `To cancel a pending request, run keydrop cancel <name>.` |
| 3. Plain secret called a credential | **Fixed.** Opened the default request through the owner GET fixture. HTTP 200 included `SECRET REQUEST`. The typed request returned HTTP 200 with `CREDENTIAL REQUEST`. Live opening was unavailable because loopback bind was denied. |
| 4. Deadline lacked a time zone | **Fixed.** Opened the fixture in a process using `TZ=America/Los_Angeles` with a deadline just after UTC midnight. HTTP 200 included `Link ends 2026-12-08 00:02 UTC.`. The spec states this format for one-shot request pages. A cross-device browser run was unavailable because loopback bind was denied. |

## Test results

Each suite was invoked with `python3` and its path below, with a private
temporary home and temporary test storage. The suites used their fake
keychain and Tailscale fixtures where applicable. No dependencies were
installed.

Focused command `python3 tests/keydrop-review-test RequestExperience -v`
ran five tests. The fixed script passed all five (exit 0). Pointing
`KEYDROP_UNDER_TEST` at a temporary copy of the base script exited 1.
The bind wording, help, plain heading and deadline tests failed on the
base, with both help flag subtests failing. The collision control passed.

| Suite | Count | Exit | Result |
| --- | --- | --- | --- |
| `tests/keydrop-test` | 69 passed checks, 1 failed check | 1 | The `ps` watcher control failed with `PermissionError: [Errno 1] Operation not permitted: 'ps'`. The suite then stopped at its first request listener with `Operation not permitted: could not bind to 127.0.0.1:0`. Remaining checks did not run. |
| `tests/keydrop-home-test` | 0 checks | 1 | Setup stopped at `no free port for the test home page` under the loopback bind restriction. |
| `tests/keydrop-review-test` | 46 passed tests | 0 | Completed, including the five focused tests. Used Xcode's Python directly on PATH. |
| `tests/fill-login-test` | 23 passed checks | 1 | Documentation checks passed. The local test server failed to bind with `PermissionError: [Errno 1] Operation not permitted` before the remaining checks, including browser cases. |
| `tests/keydrop-management-test` | 77 run, 73 passed, 4 errors | 1 | The four interactive replacement prompt cases stopped at `pty.openpty()` with `OSError: out of pty devices`. |

The initial `tests/keydrop-review-test` run through the system Python
launcher passed 45 of 46 tests (exit 1). The metadata deadline test
timed out at `reached_meta.wait(0.7)`. Running that test alone against the
base through the same launcher reproduced the timeout (1 test, exit 1).
Using Xcode's Python directly avoided the launcher overhead. The initial
management suite run through the system launcher was stopped after 14
passing tests (interrupted run, exit 130) once its direct-Python rerun had
reported all 77 results.
