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

Your job has four parts: take stock of the machine, choose adapters, get a
conforming implementation in place, and prove it conforms. Then use it.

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
test with a throwaway value against a scratch store, never the user's real
vault. A scratch store is a temporary `PASSWORD_STORE_DIR` for `pass`, a
throwaway keychain (`security create-keychain` on a temp path, deleted
after) or a new KeePassXC database. Where the store can't be scratched (a
signed-in 1Password or Bitwarden account), ask the user before touching it,
and say exactly what you'll create and delete.

**Transport.** Prefer:

1. a tailnet with an identity header (`tailscale serve`, Funnel off);
2. another authenticated proxy that injects a verified identity.

Never use anything in spec 9.4: no public unauthenticated URL, no Funnel, no
ngrok or cloudflared quick tunnel without authentication, no listener on
`0.0.0.0` or a LAN address, no plain HTTP across a network, and no
"localhost only" page or SSH port forward. A loopback listener can be
reached by tailnet peers under userspace networking and by any local
process, and nothing proves who sent a request (spec Q1). If nothing on the
machine qualifies, say so and stop. Don't improvise a weaker one.

**Policy.** Ask the user which item types to turn on. `secret` is the
default. `credential` (username, password, optional TOTP seed, website and
notes) is off unless they turn it on, and they can allow credentials while
leaving out fields such as TOTP seeds.

Write the choice down for the user in a few lines: vault, transport, types,
and why. Get a yes before building anything.

## 3. Get an implementation in place

**If the machine is macOS with Tailscale,** install the reference
implementation:

1. Clone the repo, for example to `~/src/keydrop`.
2. Install with the README's steps, into `~/.local/bin/keydrop`. Run its
   line beginning `sha=` to fetch and resolve `$sha`, and stop if it prints nothing.
   Then give the user the review command to run in their own terminal and
   read there, with the checkout's current commit (`git -C ~/src/keydrop
   rev-parse HEAD`) in place of `<base>` and the resolved SHA in place of
   `<sha>`, both written out, since your shell variables don't exist in
   their terminal: `d=$(mktemp) && git -C ~/src/keydrop diff --text
   --no-textconv --no-ext-diff --no-renames <base> <sha> > "$d" && LC_ALL=C
   cat -vt "$d" | fold -w "$(tput cols || echo 80)" | less -+S; rc=$?; rm -f
   "$d"; echo "review exit $rc"`. Its last line, `review exit 0`, means
   `mktemp`, git and the pager all succeeded; any other number means the
   review failed.
   On a first install, use git's empty tree
   `4b825dc642cb6eb9a060e54bf8d69288fbee4904` as `<base>`. `cat -vt` shows
   escape codes and tabs as visible text, so an escape code can't hide a
   line. `fold` breaks lines at the screen width measured when the command
   starts, and `less -+S` turns off a `-S` in their `LESS` setting, so lines
   wrap instead of running off screen. Typing `-S` with line numbers on, or
   narrowing the window while reading, can still hide the last columns of a
   line. If git fails they see its error rather than an empty pager. By
   default the command doesn't check `cat` or `fold`, since the pipeline's
   status is the pager's (with `pipefail` set, theirs counts too). Don't run it
   yourself and don't relay or summarise the diff. Tell them the diff shows
   files as git stores them, and a `.gitattributes` rule can change the
   bytes a checkout writes; keydrop tracks none, so a diff that adds one is a
   reason not to install. The diff shows the net change between the two
   commits; the filler's own checks compare its file on disk with git's
   index and refuse a tracked `.gitattributes`, and can't see a change
   placed above them. Ask them for the command's last line and whether to
   install. Install only if they report `review exit 0` and say yes, and
   then only that `$sha`, never the working tree; otherwise stop. Check that
   `~/.local/bin` is on PATH. Only after the install succeeds, run
   the README's `merge --ff-only` once and its `test` line (HEAD is exactly
   `$sha`, and `git status --porcelain --untracked-files=all` succeeds and
   prints nothing). If either fails, stop and tell the user;
   `contrib/fill-login.mjs` runs from the checkout and receives the
   credential, so don't use it until the `test` line passes. Install
   Playwright for it only after that, with the README's command.
3. Write `~/.config/keydrop/config.json` with at least
   `{"owner_login": "<the login the user confirmed>"}`. `config.example.json`
   lists every key.
4. Run `keydrop config` and check the output with the user.

The reference has credentials and typed items, off by default. If the user
wants them, turn them on in `policy.json` in the state dir, as the README's
"Credentials and other typed items" says. Mark a field that arrives as a
file (a `.p8` or `.pem` key) `"input": "file"`: it then takes only a file.
Other typed-item fields take a typed value, or a choice for a `select`. The request page shows
exactly the fields you ask for; the owner can't change them there.

**Otherwise, build one.** Implement `SPEC.md`:

- the command interface in section 6, with the same names and flags, so that
  this skill and any other harness can drive it;
- the page from section 7 exactly, using the shell, copy and states from the
  spec and `reference/page.html`;
- a vault adapter (8.1) and a transport adapter (9.1) for what you chose.

Port the reference's request handling, checks and teardown instead of
writing them from memory: the order of checks, the lookalike-header refusal,
the constant-time token comparison, the route check on every request, and the
teardown ledger each exist because of a real failure. The docstring at the
top of `keydrop` explains them. Keep the implementation small, and keep its
dependencies to what the machine already has.

## 4. Prove conformance

Before the user relies on it:

1. **Fakes first.** Build a fake vault and a stub transport (spec 10.1) and
   run every check in spec 10.2 that applies. For the reference, the suites
   are `tests/keydrop-test`, `tests/keydrop-home-test`,
   `tests/keydrop-management-test` and `tests/keydrop-review-test`, plus
   `tests/fill-login-test` if you will use the filler. They cover C-19 (the
   exact copy and status of every state in spec 7.2) only in part: check
   the rest by hand, opening each state's page and comparing its copy and
   status with 7.2. Never
   point a test, or any experiment of yours, at the real vault or the
   real transport.
2. **One real round trip** with a throwaway name (spec 10.3): `keydrop
   request keydrop-smoke-test --note "test, paste anything"`, have the user
   submit a short string with no leading or trailing spaces, check that
   `keydrop get keydrop-smoke-test` returns it by comparing in a script
   without printing it, then have the user delete it from the vault page
   (`keydrop vault`; there is no delete command). For credentials, do one
   round trip per enabled optional field, reading each back with `get
   --field`.
3. **Write the report** in the shape of spec 10.4 and show it to the user:
   adapters and versions, every check with pass, fail or not applicable, and
   the round trip. A failed check means it isn't ready. Fix it or tell the
   user what's left; don't ship around it.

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
- **Choosing policy.** Which item types are on, and whether a weaker
  transport is acceptable, are the user's calls.
- **Loading a service.** An always-on page (`keydrop home` under launchd, a
  systemd user unit, a Windows scheduled task) stays up as a way into the
  vault, so the user loads it themselves. Hand them the rendered file and the
  command.
- **Refusing to save in the browser.** If the browser or a password manager
  offers to save what they typed into a keydrop page, tell them to choose
  "Never" for that site. The page asks it not to, but browsers don't always
  listen.
- **Bookmarking the home link.** `keydrop home --new-link` prints the link
  once. Have the user run it in their own terminal, or relay it over a channel
  they trust. Don't store it anywhere yourself.

## Using it

When a task needs a secret you don't have:

1. Pick a name: lowercase letters, digits, `.`, `_`, `-`, up to 64
   characters. For example, `openai-api-key`.
2. Run `keydrop list` first. If the item is already there, use it.
3. Otherwise ask for it:

       keydrop request openai-api-key --note "for the summariser in ~/proj"

   or, for a login where policy allows credentials (and the `url` field):

       keydrop request staging-admin --type credential --fields url --note "staging dashboard"

   Send the user the printed link with one line saying what it's for. Don't
   say anything that suggests they could paste the value to you instead. For
   a login you will sign in with, ask them to fill in Website (the page shows
   it as optional) with the site's sign-in origin.
4. Wait until the name drops out of `keydrop status`. `request` returns
   immediately, so poll gently or ask the user to tell you when it's done. The
   link expires after 15 minutes by default (`--ttl`, an hour at most). A name
   leaving `status` means the request ended, not that anything was stored: it
   also ends on expiry, cancel or bad requests. A name shown as `teardown
   failed` has also ended; stop polling and treat it the same way. Before using a value just
   submitted, ask the user whether the page said "Stored", and carry on only
   when they say yes. `keydrop list` can't confirm it: an entry stored
   earlier under the same name still shows there, and nothing says which
   submission it holds. If they didn't see "Stored", send a new request.
5. Consume the value without printing it. If the implementation has `run`
   (spec 6.2; `keydrop --help` lists it) and the consumer can read the value
   from stdin, use `run`: keydrop puts the value on the command's stdin, never
   in argv, the environment or keydrop's own output. The command's stdout and
   stderr come back to you unchanged, so use a command whose output is safe
   for you to capture.

       keydrop run openai-api-key -- some-command-that-reads-stdin
       keydrop run staging-admin --field username --field password --field url -- \
         node ~/src/keydrop/contrib/fill-login.mjs --profile ~/.local/state/browser-profiles/staging-admin \
           --url https://staging.example.com/login

   A typed item goes as one JSON object of the fields you name. The second
   line fills a site's login form in a browser profile. Start the filler by
   the absolute path of the keydrop checkout the user told you about
   (`~/src/keydrop` is the README's example), never a relative `contrib/...`,
   and if you don't know where the checkout is, ask; never work it out from
   the current directory. Run it only while the README's `test` line from step 2 of
   "Get an implementation in place" still passes; the filler doesn't recheck
   HEAD or `git status`. The README's "Filling a login
   form with fill-login.mjs" covers the rest: the credential it needs, what
   its `signed in` does and doesn't prove, and where it finds Playwright.
   When the consumer needs the value in an environment variable instead, use
   `get`, and start the consumer only if `get` succeeded. `$(...)` drops
   trailing newlines, so a value that needs them (some PEM files) has to go
   through `run`:

       key="$(keydrop get openai-api-key)" && OPENAI_API_KEY="$key" some-command
       pass="$(keydrop get staging-admin --field password)" && PASS="$pass" some-command

   If the implementation has no `run` and the consumer reads the value only
   from stdin, feed it the same way, from a checked assignment through
   `printf`, a shell builtin, so the value is never in a process's argv (the
   same trailing-newline loss applies):

       key="$(keydrop get openai-api-key)" && printf %s "$key" | some-command-that-reads-stdin

   Don't `echo` it, don't `cat` a file containing it, and don't put it in a
   file in the repo. If a command would print it, pick a different command;
   redirecting its output to a file only moves the value into that file. To
   check it exists, look for the name in `keydrop list` (`get` on a credential
   without `--field` fails even when the item is there).

When the value starts on this machine instead (a password for an account
you are signing up for, a token another local tool prints), store it with
`put` (spec 6.1). No link, no page, the value never touches argv, and
`put` never prints it:

    keydrop put example-site --generate --username agent@example.com --url https://example.com
    some-tool --print-token | keydrop put example-token --stdin

With `--username`, `put` needs policy to allow credentials. `--url` stores
the credential's website, which `contrib/fill-login.mjs` needs; leave it off
for a credential nothing will sign in with. `--generate` makes a password no
site knows yet: set it on the account you are creating. For an existing
account, ask the user for the credential with `request` instead.

`put` is only for values you own. It can replace an item only if `put` made
it and you pass `--replace`; anything the user stored or changed through a
page is out of its reach. A replace prints `replaced <name>`, keeps the
website unless you pass `--url`, and says if the type changed. `request` for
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
  The reference tests poll the process table during writes through a fake
  `security`, checking that the value never shows up there.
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
