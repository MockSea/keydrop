# First-time setup review follow-up

KEY-29 fixed both findings in the [first-time setup review](key-28-first-time-setup-ux.md). No finding remains open. This commit records the verification only.

The review commit is `c03fda2a51f48a121c206715c32fadd1ffeb2b1f`. The KEY-29 head is `89dac6ffaa244493488f421d331d225638301cff`. The base is `cdfa30e822e1058678fed29fb322e69b6a01ee8d`, the cached `origin/main` tip and the local `main` tip. The default branch already contains KEY-29. `git merge-base --is-ancestor card/key-29 origin/main` exited 0, so the default branch includes the fixes under review. The check used local refs.

| Review finding | Disposition | Regression test |
| --- | --- | --- |
| 1. The install block exits 0 when its required pager is missing. | Fixed by KEY-29. The preflight names the missing tool, returns 1 and clears the selected SHA. | `InstallTest.test_missing_less` |
| 2. A repeat install with no changes reaches the approval prompt without explaining the empty diff. | Fixed by KEY-29. A matching recorded SHA and installed blob produce an explanatory message and skip approval. | `InstallTest.test_repeat_install` |

The tests are in `tests/keydrop-install-test`. All five passed with the base README. Running the same test file against the README at the original reviewed revision (`f6d30dae0a7070c9396d53f0285d97868e3c2598`) exited 1 with five failures. The missing-pager test observed exit 0 where it expected 1. The repeat test saw the approval prompt where it expected the already-installed message.

## Reproduction

I ran the base README blocks in Zsh with a temporary HOME, TMPDIR and tool-only PATH. The clone used a local bare origin seeded from a Git bundle of the base, with Git system config and automatic maintenance disabled. The clean install used the real pager with captured output and a scripted `y`. The dummy config used `owner@example.com`. The installed CLI's `config` command exited 0 and printed that owner and the state directory under the temporary HOME. The repeat consumed no approval input. I then removed the `less` symlink from the scratch PATH and ran the block in both the installed home and a fresh home, seeding the selected SHA with a stale value to check that it cleared.

| Trial | Install, checkout, verify exit codes | Output and file checks |
| --- | --- | --- |
| Clean install | 0, 0, 0 | Selected the base SHA, rendered the whole-tree diff and printed `install cdfa30e822e1058678fed29fb322e69b6a01ee8d? [y/N]`. Checkout printed `Already up to date.` Verification was silent. |
| Repeat at the same SHA | 0, 0, 0 | Printed the base SHA and `This commit is already installed. There is nothing new to install.` No diff or prompt appeared. Checkout printed `Already up to date.` Verification was silent. The CLI, SHA record and dummy config retained the same bytes. |
| Missing pager, installed home | 1, 1, 0 | Printed `keydrop install: missing required tool: less` to stderr with no diff or prompt. The selected SHA cleared, checkout was silent and verification of the existing install was silent. The CLI, SHA record and dummy config retained the same bytes. |
| Missing pager, fresh home | 1, 1, 1 | Same diagnostic and empty SHA. Checkout was silent. Verification reported `No such file or directory` for the SHA record. Both install artifacts were absent. |

The reproduction used scripted input and local Git. Interactive paging, public fetch, real keychain and Tailscale operations, launchd and browser setup were outside these two findings. The installations stayed in temporary homes. Tests used dummy data.

## Existing suites

Each suite ran with its own temporary HOME and TMPDIR. Counts for the general, home and filler suites are completed checks before the first environmental error. The other suites report unittest totals.

| Command | Count | Exit | Result |
| --- | ---: | ---: | --- |
| `tests/keydrop-install-test` | 5 | 0 | Passed using the Command Line Tools Git executable directly to avoid the Xcode shim cache restriction. |
| `tests/keydrop-review-test` | 46 | 0 | Passed. |
| `tests/keydrop-management-test` | 77 | 1 | Four PTY cases errored with `OSError: out of pty devices`. The other 73 passed. |
| `tests/keydrop-test` | 69 | 1 | Stopped at `could not bind to 127.0.0.1:0` with `Operation not permitted`. Later checks did not run. |
| `tests/keydrop-home-test` | 0 | 1 | Stopped at `no free port for the test home page` under the loopback bind restriction. |
| `tests/fill-login-test` | 23 | 1 | The local test server bind raised `PermissionError: [Errno 1] Operation not permitted`. Browser cases did not run. No browser dependencies were installed. |
