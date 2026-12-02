# KEY-14: fixes for the KEY-13 home link review

Five of KEY-13's seven findings are fixed on `card/key-14`. Finding 4 (a
confirm screen for Stop) is left as a product call, and finding 7 (the plist
comment's section name) is already fixed on KEY-9's branch.

## Inputs and base

| What | Commit |
|---|---|
| Review | `reviews/key-13-home-link-ux.md` at `7c60eaf` on `card/key-13` (the only commit on that branch past `0340cae`) |
| Base | `0340cae0fdb64047c428757df03e317c2666c40f`, `origin/main` after `git fetch origin` on 2026-12-01 ("Merge pull request #10 from MockSea/card/key-11") |
| KEY-12 | `9b2dc5b` on `card/key-12`: one note on top of `0340cae` |
| KEY-9 | `d87d476` on `card/key-9`, forked from `e824563`, 4 commits not on `0340cae`, docs only |

Why `0340cae`: it is what KEY-13 reviewed, and it is the newest default
branch. KEY-12 checked that the KEY-7, KEY-8 and KEY-10 fixes are all
ancestors of `0340cae` and built no combined branch, so `card/key-12` adds
only its own note and has no code to carry. Basing on it, or on `card/key-13`,
would add another card's review note to this branch and nothing else.
`card/key-9` is not on `origin/main` and only changes docs, so it was left
out; its overlaps are listed below. The local `main` branch (`a699351`) lags
`origin/main` and was not used.

    $ git log --oneline -1 origin/main
    0340cae Merge pull request #10 from MockSea/card/key-11
    $ git log --oneline 0340cae..card/key-12
    9b2dc5b KEY-12: KEY-7, KEY-8 and KEY-10 are all on main at 0340cae; no combined branch needed
    $ git log --oneline 0340cae..card/key-13
    7c60eaf KEY-13: review of the home link flow's user experience at 0340cae
    $ git merge-base 0340cae card/key-9
    e824563927999500f520e6bbe7db960999be912c

## Findings

| # | Finding | Status |
|---|---|---|
| 1 | A replaced or mistyped bookmark shows a blank page and quietly counts toward the lockout (medium) | Fixed |
| 2 | "PRIVATE / TAILNET" and README's opening say tailnet; the code admits one login | Fixed |
| 3 | A lockout or a Stop leaves nothing in the launchd log | Fixed |
| 4 | Stop takes one tap and only the Mac can undo it | Not fixed: product call |
| 5 | "Stays down until --unlock" messages leave out the kickstart | Fixed |
| 6 | An unreadable `serve status` is reported as a route that went away | Fixed |
| 7 | The plist template names a README section that doesn't exist | Not fixed here: already fixed on KEY-9's branch |

### 1. Fixed

On home, a request that has passed the login pin and is strike-eligible
(exactly one `Sec-Fetch-Site` of `same-origin` or `none`) and has a wrong
token or method now gets a 404 page: "This link isn't valid. It may be an old
bookmark that keydrop home --new-link replaced, or mistyped. That was bad
request 2 of 5 in 24 hours; at 5 this page locks until keydrop home --unlock
is run on the Mac." The strike that locks it says the page is now locked and
how to bring it back. Strangers, requests without Fetch Metadata and
auto-fetch paths still get the empty 404, so nobody but the owner's own
browser sees it (`HomeHandler._not_found`, `render_bad_link`). Each strike is
logged as `strike n/5` (`Home.bad` setter). `--new-link` over an existing
link says the old one now counts as a bad request.

SPEC gains state S-BAD-LINK in 7.1, a paragraph after "Wrong user is
S-REFUSED", S-BAD-LINK in 7.2's bad requests, and check C-34. README's
threat model and "Stopping and unlocking" describe it.

### 2. Fixed

The header on every page reads `PRIVATE / OWNER ONLY` (every page pins the
owner's login; no product code builds a server without the pin). README's
opening says the device must be signed in as the owner and that any other
login gets a blank page. `--new-link` adds "It opens only on a device signed
in to the tailnet as <owner_login>."

### 3. Fixed

When the page exits 0 because it is locked or stopped (lockout, Stop button,
`--stop`, a stop flag), it prints the same line `keydrop home` prints at
start-up when locked or stopped, for example `keydrop home: locked (5 bad
requests); bring it back with keydrop home --unlock on the Mac, then the
launchctl kickstart line it prints`. Under the supplied plist that lands in
`home.launchd.log`. README "Stopping and unlocking" now names `keydrop
status`, that stderr line and the strike lines in `keydrop.log`.

### 4. Not fixed: product call

KEY-13 says whether a kill switch should take one more tap is a product
call. It changes what a visible button does, so it is Mo's. Ask (kind
`single`) is in the pod report; nothing was changed.

### 5. Fixed

The Stopped page, `--stop`, `home` at start-up while stopped or locked, and
`status` all say "bring it back with keydrop home --unlock on the Mac, then
the launchctl kickstart line it prints" (one constant, `HOME_BACK`). The
kickstart command itself stays in `--unlock`'s output, the one place that
knows the label. `--new-link` with no page running adds "If the LaunchAgent
is already loaded, start the page with: launchctl kickstart
gui/$(id -u)/<label>". SPEC 7.4's "after stop (home)" row matches.

### 6. Fixed

When the page ends with `route-gone`, `keydrop home` reads `serve status`
again. If that can't be read, it says "couldn't read `tailscale serve
status` (is tailscaled up?), so the serve route for :<port> couldn't be
confirmed"; otherwise "went away or was repointed while the page was up".
Exit code (1), the log outcome (`route-gone`) and teardown are unchanged.

### 7. Not fixed here: KEY-9

KEY-9's commit `2c717e5` on `card/key-9` makes exactly this change ("The
home page under launchd") and is not on `origin/main` yet. Changing the same
line here would only make the two branches conflict.

### Overlap with KEY-9

`card/key-9` also rewrites README "Stopping and unlocking" and the launchd
section. This branch adds one paragraph after that section's `bootout`
paragraph and extends the `--new-link` paragraph, so a merge of both may
need a hand-resolved hunk there. The threat model's home strike bullet is
also touched by both.

## Reproduction, rerun

`repro.py` (kept with the KEY-14 pod's report, outside this repo) installs a tree's
`keydrop` as `~/.local/bin/keydrop` in a scratch `HOME` with only a config
file (owner `owner@example.com`, a free `home_port`, the stub `tailscale`
from `tests/keydrop-home-test`) and runs KEY-13's steps under a minimal
environment, with the fake `security` passed only to `keydrop home`. It ran
against `0340cae` and against this branch; both runs exited 0. Link tokens
are redacted; no secret value was stored.

Both scripts exited 0. Key lines, with `<tab>` for a tab (`0340cae` first, then this branch; port
41001 on the old run, 41000 on the new):

| Step (KEY-13 case) | `0340cae` | `card/key-14` |
|---|---|---|
| `home --new-link` stderr, first link (02) | `Bookmark it. ... --new-link again replaces it.` | adds `It opens only on a device signed in to the tailnet as owner@example.com.` and `If the LaunchAgent is already loaded, start the page with: launchctl kickstart gui/$(id -u)/local.keydrop.home` |
| Header on the owner's page (07) | `PRIVATE / TAILNET` | `PRIVATE / OWNER ONLY` |
| Right link, other login (14) | 404, 0 bytes | 404, 0 bytes (unchanged) |
| `--new-link` while up (17) | same one line | adds `The old link no longer works, and each visit to it counts as a bad request: 5 in 24 hours lock the page.` |
| Old bookmark, owner's browser (18) | 404, 0 bytes; strikes 1 | 404, 3790 bytes: `This link isn't valid. It may be an old bookmark that keydrop home --new-link replaced, or mistyped. That was bad request 1 of 5 in 24 hours; at 5 this page locks until keydrop home --unlock is run on the Mac.`; strikes 1 |
| New link, last character changed (20) | 404, 0 bytes | same page, `bad request 2 of 5` |
| Old bookmark 3 more times (21) | 404, 0 bytes each; strikes 5, locked | `3 of 5`, `4 of 5`, then `That was bad request 5 of 5 in 24 hours, so this page is now locked. To bring it back, run keydrop home --unlock on the Mac, then the launchctl kickstart line it prints.`; strikes 5, locked |
| `[home]` lines in `keydrop.log` after 21 | `new link`, `requested`, `refused: login`, `new link`, `locked-out` | the same plus `strike 1/5` to `strike 5/5` before `locked-out` |
| Page exit after lockout (50) | exit 0, stderr 0 bytes | exit 0, stderr: `keydrop home: locked (5 bad requests); bring it back with keydrop home --unlock on the Mac, then the launchctl kickstart line it prints` |
| `status` while locked (23) | `... (5 bad requests)<tab>keydrop home --unlock clears it` | `... (5 bad requests)<tab>bring it back with keydrop home --unlock on the Mac, then the launchctl kickstart line it prints` |
| `home` while locked (24) | exit 0, `` `keydrop home --unlock` on the Mac clears it`` | exit 0, `bring it back with ... kickstart line it prints` |
| Stop button (28) | 200, `Stopped. It stays down until keydrop home --unlock is run on the Mac.`; page exit 0, stderr 0 bytes | 200, `Stopped. To bring it back, run keydrop home --unlock on the Mac, then the launchctl kickstart line it prints.`; page exit 0, stderr `keydrop home: stopped (the page's Stop button); bring it back with ...` |
| `home` after Stop (04) | exit 0, `` `keydrop home --unlock` on the Mac clears it`` | exit 0, `bring it back with ...` |
| `--stop` while up (33) | exit 0, ``home page stopped; it stays down until `keydrop home --unlock` ``; page stderr 0 bytes | exit 0, `home page stopped; bring it back with ...`; page stderr `keydrop home: stopped (home --stop); bring it back with ...` |
| `home` with `serve status` failing (46) | exit 1, `the serve route for :41001 went away while the page was up; ...` | exit 1, ``couldn't read `tailscale serve status` (is tailscaled up?), so the serve route for :41000 couldn't be confirmed; ...`` |
| `--unlock` (25) | exit 0, `unlocked. Start it again with: launchctl kickstart gui/$(id -u)/local.keydrop.home` | unchanged |

Both runs' outputs contain no 43-character token-shaped string, and the
scratch directory was removed at the end of each.

Not tried, as in KEY-13: a phone or other device with a real browser
(Fetch Metadata, bookmarks), a real tailnet with a second user, real
`tailscale serve` and its own error pages, and loading the LaunchAgent so
`home.launchd.log` is written by launchd itself. Each needs another device,
a private network or a change to the machine's services.

## Tests

Each fixed behaviour has checks in `tests/keydrop-home-test`
(`test_bad_link` new; added checks in `test_units`, `test_new_link`,
`test_lockout`, `test_new_link_replaces`, `test_stop`,
`test_route_check_home`). Run against `0340cae`'s `keydrop` with this
branch's test file, they fail.

The run with `0340cae`'s `keydrop` and this branch's test file (in a
detached worktree, removed afterwards) ended `FAILED 22 (22 failed)`, exit
1, 495 checks passing, 8 min 32 s. Every failure is a new check:

| Finding | Checks that fail on `0340cae` |
|---|---|
| 1 | owner's browser, wrong link: 404 says it isn't valid, strike 1 of 5; keydrop.log records the strike; the next one says 2 of 5; and logs strike 2/5; an unsupported method from the owner's browser too; the strike that locks the page says so, and how to bring it back; --new-link over an existing link says the old one now counts as a bad request |
| 2 | unit: the page header says owner only, not tailnet; --new-link names the one login the link opens for |
| 3 | a lockout leaves its reason on stderr for launchd's log; --stop leaves the page's reason on stderr for launchd's log; the Stop button leaves the page's reason on stderr for launchd's log |
| 5 | first --new-link with no page up: says to kickstart a loaded LaunchAgent, no old link; the locked start-up message names the kickstart too; status names the kickstart as well as --unlock; --stop's message names --unlock and the kickstart; the stopped start-up message names the kickstart too; the Stopped page names --unlock and the kickstart |
| 6 | route check, removed / repointed: stderr says 'went away or was repointed'; route check, status garbled / unreadable: stderr says 'is tailscaled up?' |

The README and SPEC wording (finding 2's README line, finding 3's
`keydrop status` paragraph, S-BAD-LINK and C-34) is docs and has no test.

Suites on this branch:

Run one after another on 2026-12-01 from the worktree, load average 9 to
16 throughout (above the runbook's flake threshold of about 15 for the home
run; nothing flaked):

| Suite | Result | Exit | Time |
|---|---|---|---|
| `tests/keydrop-home-test` | 517 checks, `all passed (0 failed)` | 0 | 8 min 37 s |
| `tests/keydrop-test` | 310 checks, `all passed` | 0 | 3 min 24 s |
| `tests/keydrop-management-test` | `Ran 57 tests`, `OK` | 0 | 1 min 35 s |
| `tests/keydrop-review-test` | `Ran 40 tests`, `OK` | 0 | 28 s |
| `tests/fill-login-test` | 68 checks, `all passed` | 0 | 55 s |

No failures and no skips. `fill-login-test` ran with `NODE_PATH` pointing at a local Playwright
install, so its browser cases ran; it printed no skip line.
