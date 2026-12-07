# First-time setup review

Clean and same-commit repeat setup worked at `f6d30dae0a7070c9396d53f0285d97868e3c2598`. The install block can report success after a missing prerequisite, even though it skips installation and gates checkout.

The [standalone check fixes](../docs/standalone-fixes.md#setup-and-tests-from-a-fresh-clone) exercised an older install block for dependencies. KEY-9's cold reads and install regression checks informed the current instructions. The existing run, home-link, secret-management and request reviews cover their respective flows. I found no review covering clean and repeat first-time setup with a missing prerequisite at the reviewed revision.

## Written setup path

- [README Requirements and Install](../README.md#requirements) lists macOS, the login keychain, Tailscale Serve with HTTPS and Python 3.9+. Clone to `~/src/keydrop`. In Bash or Zsh, fetch and print the selected `origin/main` SHA. Use the recorded SHA as the diff base if the installed CLI matches its blob, otherwise review the whole tree against Git's empty tree. Read the diff, decline additions of `.gitattributes`, and enter exactly `y` to install. Fast-forward the clean checkout to the selected commit in the same shell and run the repeatable checkout verification before using the filler or installing its dependencies.
- [README Configure](../README.md#configure) and [setup skill §§1–3](../skills/keydrop-setup/SKILL.md#1-take-stock-of-the-machine) start with a machine inventory and a choice of vault, authenticated transport and allowed item types. The skill keeps owner confirmation, tool approval and the diff approval with the human. For the macOS reference, create `~/.config/keydrop/config.json` with the confirmed `owner_login`, add `~/.local/bin` to PATH and check `keydrop config`. Credential policy and the filler are optional.
- [Setup skill §4](../skills/keydrop-setup/SKILL.md#4-verify-the-setup) runs the four core suites with fakes, plus the filler suite if applicable. A real verification round trip requires approval, a fresh test name and a confirmed cleanup path. Check absence, request and submit dummy data over the approved transport, compare the retrieved bytes, delete the test item and verify it is gone. Report the results and known reference deviations from [SPEC §12](../SPEC.md#12-the-reference-implementation-against-this-spec).
- [README home page under launchd](../README.md#the-home-page-under-launchd) describes optional always-on setup. Clear overrides, verify the installed blob, render and lint the reviewed plist, mint and bookmark the home link, bootstrap the job and confirm the link opens.

## Isolation and scope

I started Zsh with an empty environment and temporary `HOME`, `TMPDIR` and XDG directories. The checkout, install, SHA record, config and default state path resolved inside that temporary home. I used a local Git bundle of `main` at the reviewed SHA as origin in place of the GitHub URL, then used the README install, checkout and verification blocks. I disabled system Git config and automatic maintenance for the scratch clone. The install prompt got scripted `y` after the pager command, with the real `less` output redirected to a scratch transcript. That exercises the shell gates and rendered output. I read through interactive paging and the human approval steps in the instructions. A standalone PTY allocation failed with `OSError: out of pty devices`.

The dummy owner was `owner@example.com`. CLI checks used `KEYDROP_SECURITY` pointing to a nonexistent scratch path. The test suites set up fake vaults and stub transports or patched handlers with temporary storage. The config check found a Tailscale executable by path, without executing it.

Steps skipped include the public clone and fetch, real keychain access or scratch keychain creation, vault sign-in and unlock, Tailscale admin settings or Serve approval, and the real request, submission, retrieval and cleanup round trip. I skipped the launchd block, including the launchd environment and job checks, plist installation, home-link minting and bootstrap. Job restart, stop and removal were also skipped. I did not edit shell startup files, install Playwright, or start the browser filler.

## Observed results

The trials used macOS Zsh, Git from Xcode and Python 3.9.6. Output below abbreviates the scratch path as `$HOME` and the SHA as `f6d30da`. Xcode shims also emitted pod-specific cache permission diagnostics. Git and Python still returned the statuses shown.

| Trial | Exit | Output and checks |
| --- | --- | --- |
| Clone the local bundle to `~/src/keydrop` | 0 | `Cloning into '…/src/keydrop'...`. HEAD was the reviewed commit. |
| Clean install, with `y` | 0 | Printed the full SHA, an additions diff beginning with `.gitignore`, and `install f6d30da…? [y/N]`. The captured output had 19,136 newline-terminated lines plus the prompt. |
| Clean checkout and repeatable verification | 0 each | `Already up to date.` from checkout. Verification was silent. |
| Create the documented config and run `"$HOME/.local/bin/keydrop" config` | 0 | `owner_login      owner@example.com`, `state_dir        $HOME/.local/state/keydrop`, and `tailscale        /opt/homebrew/bin/tailscale`, alongside the other effective settings. |
| Repeat install, checkout, verification and config at the same SHA | 0 each | Install printed the SHA and prompt with an empty diff. Checkout printed `Already up to date.` Verification stayed silent and config output matched. SHA-256 checks returned `OK` for the config, installed CLI and SHA record. |
| Install with `less` absent | 0 | With a scratch PATH containing the other tools, it printed the selected SHA and `./install-block:8: command not found: less`. It skipped the prompt and cleared `$sha`. Checksums of the existing CLI, SHA record and config still matched. |
| Fresh home with the same missing pager | 0 | Printed the SHA and the same pager error. There was no prompt, the selected SHA was empty and both install artifacts were absent. |
| Checkout after the missing pager | 1 | Silent in both homes. The repeatable verification of the existing install still exited 0. |
| With the config file temporarily moved aside, run `keydrop config` | 0 | `config file      $HOME/.config/keydrop/config.json (not found)` and `owner_login      (not set: request, vault and home will refuse to start)`. |
| With the config still absent, run `KEYDROP_TAILSCALE="$HOME/no-tailscale" keydrop request key28-dummy` using the installed binary | 1 | `keydrop: no owner login configured. Set owner_login in …`, followed by the config path, environment override and places to confirm the login. The request stopped before calling the transport or writing a value. |

## Findings

1. **Medium. The install block exits 0 when its required pager is missing.** Reproduce by cloning the reviewed commit to `~/src/keydrop` in a temporary home and running the README install block with a PATH containing the other tools but omitting `less`. The pager error clears `$sha` and safely skips the write. The trailing temporary-file cleanup command returns success, which makes the whole block look successful. The following checkout block fails silently. This also makes the skill's instruction to stop on install failure hard to implement using the block's status. List the install tools up front, give a specific message when review cannot be shown, and preserve a failure status after cleanup while retaining the empty-SHA gate. [README Install](../README.md#install) · [Setup skill §3](../skills/keydrop-setup/SKILL.md#3-get-an-implementation-in-place)
2. **Low. A repeat install with no changes reaches the approval prompt without explaining the empty diff.** Reproduce by completing setup, then rerunning Install against the same commit with the SHA record and CLI intact. The diff is empty and the same prompt appears as on a first install. After creating the diff successfully, print that the recorded commit is already installed and there are no changes to review when the same-SHA and matching-blob checks pass. Explain in the instructions what to expect on a repeat. [README Install](../README.md#install)

## Fake-adapter verification

Adding the temporary `~/.local/bin` to the session PATH made `command -v keydrop` resolve to the installed binary. Running `keydrop config` that way also exited 0 with the configured dummy owner.

| Command | Exit | Result |
| --- | --- | --- |
| `tests/keydrop-test` | 1 | One run stopped at `PermissionError: [Errno 1] Operation not permitted: 'ps'`. A rerun reached `keydrop: Operation not permitted: could not bind to 127.0.0.1:0` and stopped there. |
| `tests/keydrop-home-test` | 1 | `no free port for the test home page`. A separate loopback bind also exited 1 with `PermissionError: [Errno 1] Operation not permitted`. |
| `tests/keydrop-review-test` | 0 | `Ran 46 tests`, `OK`. |
| `tests/keydrop-management-test` | 1 | `Ran 77 tests`, `FAILED (errors=4)`. The Ctrl-C, echo, replacement prompt and type-ahead tests all stopped with `OSError: out of pty devices`. |

The reference deviations listed in SPEC §12 still apply, including the reference page copy and HTTP 409 when the target changes during a request. The shell setup trials did not exercise those page states. The general, home and management suites still need a run in an environment that permits their system calls. The filler was out of scope for the core setup trials.
