---
name: keydrop-setup
description: Set up a "keydrop" on whatever machine the user has, so that secrets (API keys, tokens and, where policy allows, username and password credentials) move from the human into a local vault through a one-shot link instead of being pasted into chat. Use when the user wants to hand an agent a secret safely, when a task needs a credential you don't have, or when asked to install, port or adapt keydrop. Works in any agent harness. Covers taking stock of the machine, choosing or building vault and transport adapters, proving conformance against SPEC.md, the steps only the human can do, and day-to-day use.
---

# keydrop: get secrets without asking for them in chat

The rule this skill exists for: **never ask the user to paste a secret into
the conversation, and never echo one into it.** Assume everything in a chat
transcript, a terminal scrollback or a tool log is kept, synced and read
later. When you need a secret, send a link instead.

A keydrop prints a one-shot link. The page behind it is a small form. The
user opens it on a device they trust, fills it in, and the value goes straight
into a vault on this machine. The page shuts down. You read the value back by
name with a local command and pass it on without printing it.

The repo this skill ships in has:

- `SPEC.md`, which is the authority. It fixes the flow, the item types, the
  page and its exact wording, the invariants, the adapter interfaces and the
  conformance checks. When this skill and the spec disagree, the spec wins.
- `keydrop`, the reference implementation: one Python file for macOS, the
  login keychain and `tailscale serve`, with its test suites in `tests/`.
- `reference/page.html`, a mockup of the request page's screens in spec
  7.2, except S-TOO-LONG and S-TOO-BIG. The vault and home pages aren't in
  it.

Take stock of the machine, choose adapters, set up an implementation,
and verify it before using it. Check a new implementation for conformance.
For the macOS reference, run the smoke checks and report the deviations
listed in SPEC §12.

## 1. Take stock of the machine

Find out what is there before proposing anything. Look; don't install,
unlock, sign in or read any secret while doing it.

Check for:

- **OS and shell.** `uname -a` or `ver`, and which shell you're in.
- **Vault candidates.** Which of these exist and are already in use:
  - macOS: `/usr/bin/security` (login keychain).
  - Linux: `secret-tool` and a running Secret Service (GNOME Keyring,
    KWallet), `pass` with an initialised store, `keepassxc-cli`.
  - Windows: Credential Manager (through `CredWriteW` from PowerShell or a
    language binding).
  - Any OS: `op` (1Password), `bw` (Bitwarden), `keepassxc-cli`, a vault
    server or cloud secret manager the user already uses.
  - What the user's other tools already read from. A vault nothing else uses
    is a vault the user will forget about.
- **Transport candidates.**
  - `tailscale` with `tailscale serve` available and HTTPS certificates on.
  - An identity-aware proxy the user already runs in front of this machine.
- **Runtimes.** Which languages are installed, so an implementation doesn't
  need new ones.

Show the user a short inventory: what you found for vaults, transports and
runtimes, and anything you were unsure about. Ask before probing anything
that would prompt them (an unlock dialog, a sign-in).

## 2. Choose adapters

Use `SPEC.md` sections 8 and 9.

**Vault.** Prefer, in order:

1. the store the user already keeps secrets in, if it can receive values by
   one of the routes in spec 8.2 (stdin, a file descriptor, or an in-process
   API);
2. the OS store (login keychain, Secret Service, Credential Manager);
3. `pass` or KeePassXC, if the user already uses them.

Rule a store out if the only way to write it is a value on a command line
or a temporary file. Check each CLI's actual behaviour on the installed
version. Don't rely on memory for which flags read stdin: read `--help`, and
test with a throwaway value against a scratch store. A scratch store is a
temporary `PASSWORD_STORE_DIR` for `pass`, a throwaway keychain (`security
create-keychain` on a temp path, deleted after) or a new KeePassXC database.
Where the store can't be scratched (a signed-in 1Password or Bitwarden
account), ask the user before touching it, and say exactly what you'll
create and delete. Nothing touches the user's real vault without that yes;
step 4 has the same rule.

**Transport.** Prefer:

1. a tailnet with an identity header (`tailscale serve`, Funnel off);
2. another authenticated proxy that injects a verified identity.

Never use anything in spec 9.4: no public unauthenticated URL, no Funnel, no
ngrok or cloudflared quick tunnel without authentication, no listener on
`0.0.0.0` or a LAN address, no plain HTTP across a network, and no
"localhost only" page or SSH port forward. A loopback listener can be
reached by tailnet peers under userspace networking and by any local
process, and nothing proves who sent a request (spec 9.4). If nothing on the
machine qualifies, say so and stop. Don't improvise a weaker one.

**Policy.** Ask the user which item types to turn on. `secret` is the
default. `credential` (username, password, optional TOTP seed, website and
notes) is off unless they turn it on, and they can allow credentials while
leaving out fields such as TOTP seeds.

Write the choice down for the user in a few lines: vault, transport, types,
and why. Get a yes before building anything.

## 3. Get an implementation in place

**If the approved vault is the macOS login keychain and the approved
transport is Tailscale Serve,** install the reference implementation:

1. Clone the repo, for example to `~/src/keydrop`.
2. Follow the README's install block in the user's terminal. Have them fetch
   and resolve `$sha` and check the printed SHA. If a required tool is
   missing, the block names it and fails before showing the review. The
   block uses the recorded SHA and blob check to choose the review base.
   It uses Git's empty tree when the record is missing or the installed
   file fails the check.
   If the recorded SHA and installed CLI already match the selected commit,
   the block reports that there is nothing new to install. Continue to the
   checkout block using that SHA. Otherwise have the user finish reading
   the whole-tree diff in their terminal. Leave the review to the user.
   Do not run it, relay it or summarize it. The display makes control bytes
   visible and wraps long lines. If the review cannot be generated or shown,
   the block clears `$sha` and fails. Have the user decline if the diff adds
   a `.gitattributes` file. Let the user answer the prompt. Only an exact
   `y` installs the selected commit. Before writing the CLI, the block
   checks that the checkout is clean and that HEAD is the reviewed commit
   or an ancestor. After the block records the SHA and leaves `$sha` set,
   have the user run the README's checkout block in the same terminal.
   That block verifies HEAD equals `$sha` immediately after the fast-forward
   merge. Then run the repeatable checkout check. If the user declines or
   any review, install, merge or checkout check fails, stop setup, tell
   the user and run nothing from the checkout, including its tests.
3. Create `~/.config/keydrop`, then write `~/.config/keydrop/config.json` with at least
   `{"owner_login": "<the login the user confirmed>"}`. `config.example.json`
   lists every key.
4. Add `~/.local/bin` to PATH as described in the README. Run
   `"$HOME/.local/bin/keydrop" config` and check the output with the user.

The reference has credentials and typed items, off by default. If the user
wants them, turn them on in `policy.json` in the state dir, as the README's
"Credentials and other typed items" says. The page's inputs then work like
this:

- A plain secret (no `--type`, `--fields` or `--schema`) has one input that
  takes a pasted value or a text file, one or the other.
- A field marked `"input": "file"` in a `--fields` or `--schema` list (use it
  for a `.p8` or `.pem` key) is a file picker and nothing else.
- Every other field is the control its `kind` gives it (a text or password
  input, a URL input, or a list for `select`), with no file option.

The request page shows exactly the fields you ask for; the owner can't
change them there.

**Otherwise, build one.** Implement `SPEC.md`:

- the command interface in section 6, with the same names and flags, so that
  this skill and any other harness can drive it;
- the page from section 7 exactly, using the shell, copy and states from the
  spec and `reference/page.html`;
- a vault adapter (8.1) and a transport adapter (9.1) for what you chose.

Use the reference as a guide for the order of checks, lookalike-header
refusal, constant-time token comparison, per-request route check and
teardown ledger. The docstring at the top of `keydrop` explains them.

## 4. Verify the setup

The shell examples use Bash or Zsh. On other platforms, use equivalent
native-shell commands that check exit status and preserve the intended
stdin bytes before handing any value to a consumer.

1. **Fakes first.** Use a fake vault and a stub transport (SPEC §10.1).
   For a new implementation, run each applicable §10.2 check and compare
   the status and copy of any remaining C-19 page states with §7.2.
   For the reference, run `tests/keydrop-test`, `tests/keydrop-home-test`,
   `tests/keydrop-management-test` and `tests/keydrop-review-test`. Run
   `tests/fill-login-test` if using the filler. Report the known reference
   deviations in §12, including page copy and the reference's 409 response
   for a changed target. No automated test points at a real vault or
   transport.
2. **One real round trip.** Get the user's approval before writing to the
   real vault (SPEC §10.3). Choose an enabled item type, a fresh test name
   and fresh nonsecret test values that satisfy the fields' checks. Confirm
   a supported way to delete the test item. If there is no cleanup method,
   skip the write and report why. Check that the name is absent from
   `keydrop list` and `keydrop status` and stop if either check fails.
   Set `name` to the test name. For a plain secret, use
   `keydrop request "$name" --note "submit the test string"`. For a typed
   item, request the enabled type and fields you want to test. If the
   command warns of an existing item, cancel and pick a different name.
   Send the link and the test values, and ask the user to report when the
   page says “Stored”. Compare the retrieved bytes without displaying
   them. Set `expected` to the plain secret's test value. The suffix
   preserves trailing newlines through command substitution.

       actual=$(keydrop get "$name" && printf .) && [ "$actual" = "$expected." ] && printf '%s\n' match

   For a typed item, repeat the comparison with `get "$name" --field "$field"`
   and the corresponding expected value for each submitted field. For
   credentials, do one round trip per enabled optional field.

   After every attempted submission, check for the fresh test item, even
   if the page never says “Stored”, a read fails or the values differ. If
   the request is still open, close it and wait for it to end before
   checking. Delete only the item created by this test, using the method
   you confirmed. For the reference, have the user choose **Delete…** for
   that item on the vault or home page. Verify the item is gone and report
   a cleanup failure if you cannot establish that it is absent.
3. **Report the results.** For a new implementation, use SPEC §10.4 to
   record adapters, versions, each check and the round trip. Claim full
   conformance only when every applicable check passes. For the reference,
   report the suite and round-trip results alongside the applicable known
   deviations in §12. Resolve unexpected failures before relying on the
   setup.

After any upgrade of the OS, the vault tool or the transport, do the round
trip again. The fakes copy today's output formats, so the tests keep passing
when the real tools change.

## Steps only the human can do

Say so plainly and wait. Don't try to work around any of these.

- **Confirm the owner's login.** Ask which login is allowed to submit values
  (for a tailnet, something like `you@example.com` or `someone@github`).
  Don't guess it from git config, an email address or `tailscale status`.
  Those are fine places to show the user where to look, but the user decides.
  A wrong login either locks them out or lets someone else in. Show them what
  you are about to set and get a yes.
- **Turn on the transport.** For Tailscale: enable Serve and HTTPS
  certificates in the admin console, and open the approval URL the first
  `tailscale serve` may print. For a proxy: configure its authentication.
- **Unlock prompts.** Keychain dialogs, vault master passwords, `op signin`,
  `bw unlock`, GPG passphrases: the human answers all of them. Never script
  around them and never ask for the master password in chat.
- **Choosing policy.** Which item types are on is the user's call. The
  transport is not: the refusals under "Transport" above hold whatever the
  user says, including the reference's `request --http` and `vault --http`
  (plain HTTP). If nothing qualifies, stop.
- **Loading a service.** An always-on page (`keydrop home` under launchd, a
  systemd user unit, a Windows scheduled task) stays up as a way into the
  vault, so the user loads it themselves. Hand them the rendered file and the
  command.
- **Refusing to save in the browser.** If the browser or a password manager
  offers to save what they typed into a keydrop page, tell them to choose
  "Never" for that site. Most pages ask it not to, but browsers don't always
  listen. The card, address and login pages don't ask, because that would also
  turn autofill away.
- **Bookmarking the home link.** `keydrop home --new-link` prints the link
  once. Have the user run it in their own terminal, or relay it over a channel
  they trust. Don't store it anywhere yourself.

## Using it

The `keydrop` skill (`skills/keydrop/SKILL.md`) is the short everyday version
of this section. Offer to install it wherever this skill is installed, as the
README's "Agent skills and hook" shows: from the copy of the reviewed commit, never as
a link into the checkout.

When a task needs a secret you don't have:

1. Pick a name: lowercase letters, digits, `.`, `_`, `-`, up to 64
   characters. For `request` and `put`, the first character must be other
   than `-`. Reserve `vault` for vault sessions because `cancel vault`
   selects those sessions. For example, use `openai-api-key`.
2. Run `keydrop list` first. If the item is already there, use it.
3. Otherwise ask for it:

       keydrop request openai-api-key --note "for the summariser in ~/proj"

   or, for a login where policy allows credentials (and the `url` field):

       keydrop request staging-admin --type credential --fields url --note "staging dashboard"

   or, for something their phone can autofill (where policy allows the type):

       keydrop request travel-card --type card --note "to book the train"

   `--type address` and `--type login` work the same way. For a login, say which
   site it is in `--note`: the phone can't tell. Read one field at a
   time, such as `keydrop get travel-card --field exp`. A card also has
   `--field network` (`Visa`, `Mastercard` and so on), which keydrop fills in.

   If `request` warns that 1Password isn't available, tell the user before you
   send the link: the value would go to the keychain and stay there.

   Send the user the printed link with one line saying what it's for. Don't
   say anything that suggests they could paste the value to you instead. For
   a login you will sign in with, ask them to fill in Website (the page shows
   it as optional) with the site's sign-in origin.
4. Wait until the name drops out of `keydrop status`. `request` returns
   once the page is up, so poll gently or ask the user to tell you when it's done. The
   link expires after 15 minutes by default (`--ttl`, an hour at most). A name
   leaving `status` means the request ended, not that anything was stored: it
   also ends on expiry, cancel or bad requests. A name shown as `teardown
   failed` has also ended; stop polling and treat it the same way. Before using a value just
   submitted, ask the user whether the page said "Stored", and carry on only
   when they say yes. "Stored. Its note or type may be wrong" counts too. "Stored,
   but the old copy may still be there" counts: the
   new value is saved. Ask them to delete the older copy in 1Password only if
   step 5 fails with `1Password has more than one item named`. For any other
   error, try again later. Don't run `get` just to check: it prints the value.
   Tell them that if 1Password shows only one item with that name, they should
   delete nothing: it's the new value. `keydrop list` can't confirm it: an entry
   stored earlier under the same name still shows there, and nothing says which
   submission it holds. If they didn't see "Stored", send a new request.
5. Consume the value without printing it. If the implementation has `run`
   (spec 6.2; `keydrop --help` lists it) and the consumer can read the value
   from stdin, use `run`: keydrop puts the value on the command's stdin, never
   in argv, the environment or keydrop's own output. The command's stdout and
   stderr come back to you unchanged, so use a command whose output is safe
   for you to capture.

       keydrop run openai-api-key -- some-command-that-reads-stdin
       "$HOME/.local/bin/keydrop" run staging-admin --field username --field password --field url -- \
         node ~/src/keydrop/contrib/fill-login.mjs --profile ~/.local/state/browser-profiles/staging-admin \
           --url https://staging.example.com/login

   A typed item goes as one JSON object of the fields you name. The second
   line fills a site's login form in a browser profile. Start the filler by
   the absolute path of the keydrop checkout the user told you about
   (`~/src/keydrop` is the README's example), never a relative `contrib/...`,
   and if you don't know where the checkout is, ask; never work it out from
   the current directory. Run it only while the repeatable checkout check in the README's
   Install section passes. The example uses the reference install path.
   For another install, use the verified absolute CLI path. The README's "Filling a login
   form with fill-login.mjs" covers the rest: the credential it needs, what
   its `signed in` does and doesn't prove, and where it finds Playwright.
   When the consumer needs the value in an environment variable instead, use
   `get`, and start the consumer only if `get` succeeded. `$(...)` drops
   trailing newlines. Use these examples only for values without significant
   trailing newlines:

       key="$(keydrop get openai-api-key)" && OPENAI_API_KEY="$key" some-command
       pass="$(keydrop get staging-admin --field password)" && PASS="$pass" some-command

   If the implementation has no `run` and the consumer reads the value only
   from stdin, feed it the same way, from a checked assignment through
   `printf`, a shell builtin, so the value is never in a process's argv (the
   same trailing-newline loss applies):

       key="$(keydrop get openai-api-key)" && printf %s "$key" | some-command-that-reads-stdin

   For newline-sensitive values, use `run` with a stdin consumer. If
   `run` is unavailable, use an exact-byte stdin handoff. For example, in
   a local helper, capture `get` stdout as bytes with stderr separate,
   check its exit status, then pass those bytes as the consumer's stdin.
   Use a consumer with a suitable stdin interface before proceeding.

   Don't `echo` it, don't `cat` a file containing it, and don't put it in a
   file in the repo. If a command would print it, pick a different command;
   redirecting its output to a file only moves the value into that file. To
   check it exists, look for the name in `keydrop list` (`get` on a credential
   without `--field` fails even when the item is there).

When the value starts on this machine instead (a password for an account
you are signing up for, a token another local tool prints), use `put` if
the implementation offers it (SPEC §6.1). Otherwise use the owner-mediated
request flow. No link, no page, the value never touches argv, and
`put` never prints it:

    keydrop put example-site --generate --username agent@example.com --url https://example.com
    some-tool --print-token | keydrop put example-token --stdin

With `--username`, `put` needs policy to allow credentials. `--url` stores
the credential's website, which `contrib/fill-login.mjs` needs; leave it off
for a credential nothing will sign in with. `--generate` makes a password no
site knows yet: set it on the account you are creating. For an existing
account, ask the user for the credential with `request` instead.

Use `put` only for values you own. In the reference, replacing an item
requires `--replace` and a current vault revision that matches the revision
recorded by `put`. A page write clears that permission. A replacement prints
`replaced <name>`, keeps the website unless you pass `--url`, and says if
the type changed. `request` for
a name that exists warns that the link's value will replace it: say so to
the user. If a site rejects the generated password, try a
different `--length`, and ask the user before falling back to `request`.

If the user pastes a secret into the chat anyway, don't repeat it. Tell them
it is now in the transcript and suggest they rotate it, then offer a link for
the new one.

## Gotchas

- **`ps` shows argv to everyone, and environments to the same user.** A
  value passed as `--key=VALUE` is visible to every local process while that
  process runs. An exported value is visible to anything running as the user.
  The reference tests check every argv keydrop passes to `security`, and poll
  the process table while test writes run against a fake `security`, until
  they have caught one mid-write, to show the value doesn't appear there.
- **Exit codes lie.** Some vault CLIs report success for a failed or no-op
  write. The reference's `security -i` returns only the low 8 bits of an
  OSStatus. That's why every store is read back and compared.
- **Tools echo their input.** Some CLIs repeat what they were given in an
  error. Never pass a tool's stderr to the page or a log unchecked.
- **The vault's ACL may trust its creator.** On macOS, an item created from
  Python prompts on every later read by `security`; one created by `security`
  doesn't. Other stores have their own version of this. Find out which binary
  should create items.
- **Output formats differ.** `security find-generic-password -g` prints
  `password: "text"` for printable ASCII and `password: 0xHEX "..."` for
  anything else. Other CLIs have their own quirks. Parse every format the
  tool can produce.
- **Listing without decrypting.** Prefer a list call that returns names and
  times without reading values (`security dump-keychain` without `-d`, for
  example), so listing never prompts.
- **What reaches the listener when the route is missing.** Under userspace
  networking, tailscaled forwards unclaimed tailnet ports to
  `127.0.0.1:<same port>`. That's why the reference binds, adds the route,
  then listens, on the same port number, checks the route on every request,
  and offers no `--local` mode. Ask the same question of any transport.
- **Transport CLIs can block.** `tailscale serve` can hang forever when Serve
  isn't enabled. Run transport commands with a timeout.
- **Requester notes aren't secret.** They're shown on the page and stored in
  plain text. Tell users not to put secrets in a note. (A credential's own
  `notes` field is a different thing and is stored as part of the item.)
- **A kill switch has to check the route.** Stopping the home page must check
  the transport's real state as well as its own records, and report success
  only once nothing points at the page. In the reference, run home's
  `--stop`, `--new-link` and `--unlock` with `KEYDROP_*` variables unset.
