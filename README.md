# keydrop

keydrop gets a secret, such as an API key, from you into the macOS login
keychain without anyone pasting it into a chat, a terminal history or a
config file. A local tool or an agent asks for a key by name. keydrop
prints a one-shot link on your tailnet, and the page behind it is a single
password field (or, for a typed item such as a credential, the fields that
type needs). You open the link on a device signed in to your tailnet,
paste the value, or pick a text file such as a `.pem` or `.p8` key, and
submit, and the page shuts itself down. The tool then
reads the value back with `keydrop get <name>`.

It is one Python file with no dependencies beyond the standard library, the
`security` CLI that ships with macOS, and `tailscale`.

This repo holds two things. `SPEC.md` describes what any keydrop must do:
the flow, the item types, the page and its wording, the invariants, the
vault and transport adapter interfaces, and the conformance checks. It is
written so that keydrop can be rebuilt on Linux or Windows, with 1Password,
Bitwarden, pass, KeePassXC or another store, and with or without Tailscale.
The `keydrop` script is the reference implementation of that spec, for macOS,
the login keychain and `tailscale serve`. Section 12 of the spec lists where
it doesn't match the spec yet.

## Requirements

- macOS. The vault is the login keychain, driven through `/usr/bin/security`.
- Tailscale, with `tailscale serve` available to your user and HTTPS
  certificates enabled for the tailnet (admin console, DNS, HTTPS
  Certificates). Without certificates, every page refuses to start unless
  you pass `--http`, and the home page doesn't run at all.
- python3 (3.9 or later).

## Install

Clone the repo somewhere (these examples use `~/src/keydrop`). Installing
and upgrading are the same three steps: fetch, read what changed, then
install exactly the commit you read.

    mkdir -p ~/.local/bin
    git -C ~/src/keydrop fetch -q origin
    sha=$(git -C ~/src/keydrop rev-parse origin/main) && echo "$sha"
    git -C ~/src/keydrop log -p HEAD.."$sha" -- keydrop
    t=$(mktemp) && git -C ~/src/keydrop show "$sha":keydrop > "$t" && install -m 0755 "$t" ~/.local/bin/keydrop && rm -f "$t"

The `log -p` line is the review: every change to `keydrop` between your
checkout and `$sha`. On a first install that range is empty, so read the
file itself instead (`git -C ~/src/keydrop show "$sha":keydrop`). The last
line installs `$sha`, the commit you read, not whatever `origin/main` points
at by then, and never the working tree, so a branch, an uncommitted edit or a
push that lands while you're reading can't end up installed. Afterwards move
the checkout to `$sha` (`git -C ~/src/keydrop merge --ff-only "$sha"`) so the
next review starts from what's installed. `~/.local/bin` needs to be on your
PATH.

If you use `contrib/fill-login.mjs`, it runs from this checkout, not from an
installed copy, so the checkout itself has to be the commit you read. In the
same pass, before the `merge --ff-only`, also read:

    git -C ~/src/keydrop log -p HEAD.."$sha" -- contrib package.json

That covers the filler and the files Node reads when the filler loads
Playwright: a `node_modules` directory or a `package.json` under `contrib/`
or at the top of the checkout would be loaded into the process that holds
the credential. On a first install, read `contrib/` at `$sha` instead. After
the merge, check that the checkout is exactly `$sha` with no local changes
there; both lines must succeed and the second must print nothing:

    test "$(git -C ~/src/keydrop rev-parse HEAD)" = "$sha"
    git -C ~/src/keydrop status --porcelain -- contrib package.json

A checkout that already had commits beyond `$sha` fails the first line (and
its `HEAD.."$sha"` review showed nothing), and a local edit fails the
second. Fix either before using the filler. The filler also refuses to start
if the checkout tracks any `node_modules` entry or a `package.json` above
it.

## Configure

keydrop reads `~/.config/keydrop/config.json`, or the file named by
`KEYDROP_CONFIG`. Environment variables override the file.

    {
      "owner_login": "you@example.com"
    }

The other keys (`account`, `service_prefix`, `state_dir`, `launchd_label`,
`home_port`, `tailscale`, `tailscale_socket`) have working defaults and are
listed in `config.example.json`. Each one also has an environment variable,
such as `KEYDROP_OWNER_LOGIN`; the docstring at the top of `keydrop` lists
them.

`owner_login` is the Tailscale login of the person who is allowed to submit
values, exactly as `tailscale status` or the admin console shows it. It has
no default. Without it, `request`, `vault` and `home` refuse to start; keydrop
never falls back to accepting any login. `keydrop config` prints the settings
in effect.

## Use

    keydrop request <name> [--note "what it's for"] [--ttl 15m] [--http]
                    [--type secret|credential|<template>] [--fields totp,url,notes]
                    [--schema <file>] [--template <service>]
    keydrop vault [--ttl 15m] [--http]
    keydrop get <name> [--field F]
    keydrop run <name> [--field F]... -- <cmd> [args...]
    keydrop put <name> --generate [--length N] [--username U [--url SITE]] [--note "..."] [--replace]
    keydrop put <name> --stdin [--username U [--url SITE]] [--note "..."] [--replace]
    keydrop list [--long]
    keydrop status
    keydrop cancel <name>          (cancel vault ends a vault session)
    keydrop home                   always-on vault page, for launchd
    keydrop home --new-link | --stop | --unlock  [--force]
    keydrop config

Names are lowercase letters, digits, `.`, `_` and `-`, up to 64 characters.
A key named `openai-api-key` is stored as the generic password with service
`keydrop.openai-api-key` and account `keydrop` (with the default prefix and
account).

Asking for a key:

    $ keydrop request openai-api-key --note "for the summariser"
    https://your-mac.your-tailnet.ts.net:61234/3vQx...

`request` prints the link and returns; the page runs in the background. It
stops after one good submit, after the TTL (15 minutes by default, an hour at
most), after five bad requests, or on `keydrop cancel <name>`. `keydrop
status` lists what's still pending. A name gone from `status` means the
request ended, for any of those reasons, not that a value was stored. The
page says "Stored" only after a verified write, so before using a value just
submitted, get the owner to confirm the page said "Stored". `keydrop list`
can't tell you that: an entry stored earlier under the same name still shows
there, and nothing in it says which submission it holds. A request that
ends with no submit leaves an existing value as it was. A submit that fails
partway (the write lands but its read-back, type check or metadata write fails) is not
rolled back, so the old value may already be gone. `keydrop get
openai-api-key` prints the value, with no trailing newline when stdout isn't
a terminal, so `KEY=$(keydrop get openai-api-key)` works.

`keydrop vault` prints a session link to a page that lists names, notes and
times and lets you add, replace and delete entries under the service prefix.
It never shows a stored value.

### Storing a value from this machine

`request` is for a value a person has. When the tool or agent on the Mac makes
the value itself (say, the password for an account it is signing up for),
`put` stores it directly, with no link and no page:

    $ keydrop put example-site --generate --username agent@example.com --url https://example.com
    stored example-site (username agent@example.com)
    $ some-tool --print-token | keydrop put example-token --stdin
    stored example-token

`--generate` makes a 24-character password (`--length` 12 to 128) of letters,
digits and `-_.!@#%+=`, with at least one of each. `--stdin` reads the value
from a pipe, or prompts without echo at a terminal. From a pipe, one trailing
newline is dropped, as `echo` adds one, so a value that must end in a newline
(some PEM files) loses it. Neither ever takes the
value as an argument, and `put` never prints it: read it back with `get`.
`--username` stores a credential exactly as the form would, so policy has to
allow credentials. `--url <site>` (only with `--username`) adds the
credential's website, which `contrib/fill-login.mjs` needs; it isn't a
secret, so it can go on the command line.

`put` refuses a name with a request pending, and a name that already exists
unless given `--replace`. `--replace` only works on items `put` made:
anything stored or changed through a page stays out of its reach, whatever
the flags. That holds only while the agent has no other way to change
keydrop's state or write to the keychain: not by editing the state folder,
not by running `security`, and not through any command it may start, or
that command's arguments or configuration. An agent allowed to run `keydrop
run` with any command has such a way, since `run` starts whatever it is
given.

`put` writes a line to the request log and to `home-audit.log` when it
stores, replaces or fails to store, when the keychain can't be checked, and
when it refuses because `put` didn't make the item. Its other refusals are
only the error message: bad arguments, policy, size, a pending request and a
name that exists without `--replace` exit 2, and a value the form would
reject (an empty value or username, an invalid `--url` website) exits 1.

### Credentials and other typed items

By default every item is a single secret. To accept logins, turn the type on
in `policy.json` in the state dir:

    {"types_enabled": ["secret", "credential"],
     "credential_fields_enabled": ["url", "notes"]}

`keydrop request staging-admin --type credential --fields url` then shows
username, password and website inputs, and `keydrop get staging-admin --field
password` reads one field back. `get` on a typed item without `--field`
refuses, so a careless `get` can't print a username next to its password.
`credential_fields_enabled` limits which optional fields (`totp`, `url`,
`notes`) a request may ask for; leave it out to allow all three. A refused
request exits 2 and opens nothing.

`--type` (or `--template`) also takes a built-in template (`api-key`,
`username-password`, `aws`, `google-oauth`, `stripe` and others), and `--fields '<JSON list>'` or
`--schema <file>` proposes any fields an agent needs. The request page shows
exactly those fields, and refuses a submit that tries to change them, so the
item stored is the one the agent can read back; editing fields is on the
vault and home pages' add and rotate forms. With credentials on, a request
with no `--type` whose name is a multi-field template (`keydrop request aws`)
proposes that template's fields, and `get` then needs `--field`; a name like
`github`, whose template has one field, stays a plain secret. The type, field names and an
optional rotate-by date are kept in `items.json` in the state dir (mode
0600), never the values. The vault and home pages search items, flag overdue
rotations and show recent activity.

The keychain marks a typed item in its label, so the type survives losing the
state dir. One keychain item holds about 1.9 KB once encoded, because
`security -i` reads at most 4095 characters per command line and the value
goes on it as hex. A bigger item is refused before anything is written, and
an existing value stays as it was.

A plain secret's input, on the request page and on the vault and home pages,
also takes a text file in its place: paste or pick, not both. A field in a
`--fields` or `--schema` list is typed, unless it sets `"input": "file"`:
then it is a file picker and nothing else, because a multi-line key pasted
into a one-line input loses its line breaks in the browser and would be
stored damaged. A file is stored byte for byte, and the page shows the limit
next to the picker:

    keydrop request push-key --fields '[
      {"name": "private_key", "label": "Private key", "kind": "secret",
       "required": true, "input": "file"},
      {"name": "key_id", "label": "Key ID", "kind": "text", "required": true},
      {"name": "team_id", "label": "Team ID", "kind": "text", "required": true}]'

The file's name is never kept, and only UTF-8 text is accepted.

### Handing a value to a command without printing it

`get` prints the value, so whatever called it has the value in its output. An
agent that only needs to pass a value on can use `run` instead:

    keydrop run <name> [--field F]... -- <cmd> [args...]
    keydrop run openai-api-key -- some-command-that-reads-stdin

keydrop starts `<cmd>` without a shell, writes the value to its stdin and
closes it. A plain secret goes as its raw bytes, with no newline added; the
only `--field` it accepts is `value`. A typed item (a credential, a template
or a custom-field item) needs at least one `--field` and goes as one JSON
object holding only those fields, such as `{"username": "...", "password":
"..."}`. The value is never in the command's arguments or environment, and
keydrop never prints it. The command's own stdout and stderr pass through
unchanged, so only run commands you trust with the value, whose output is
safe to show wherever keydrop's output goes. Don't redirect a command's
output to a file to hide the value: that file then holds it.

Everything is resolved before the command starts, and these fail without
starting it:

- a missing item: exit 1;
- a keychain that can't be read (`Couldn't find the login keychain.` and
  similar): exit 1. A `security` call that hangs past its 30-second limit
  ends keydrop with a Python traceback, also exit 1;
- a typed item without `--field`, or bad arguments: exit 2, one `keydrop: `
  line (`keydrop run --help`, or `-h`, as an argument of its own before the
  `--` prints the usage; after `--field` it is a field name);
- a plain secret given a `--field` other than `value`: `Unknown field.`,
  exit 1;
- a field the typed item doesn't have: exit 1, naming the fields it does
  have. An optional field left blank on the page, such as a Website, isn't
  stored, so it is missing here.

A command that can't be found exits 127, and one that can't be started for
another reason exits 126. Once the command starts, `run` exits with its
status, or 128 plus the signal number if a signal ended it. The command's
codes overlap keydrop's. keydrop's own failures are one stderr line starting
`keydrop: `, which is a convention, not proof: the command can print the same
prefix.

`keydrop run` starts whatever command it is given, so an agent allowed to
run it with any command can run anything as you, including `security` or a
script that prints the value. That breaks the condition `put --replace`
relies on (see "Storing a value from this machine").

### Filling a login form with fill-login.mjs

`contrib/fill-login.mjs` is an example command for `run`. It fills a site's
login form in a browser profile and submits it, so a person or a later
check can confirm the profile is signed in:

    keydrop run example-site --field username --field password --field url -- \
      node ~/src/keydrop/contrib/fill-login.mjs --profile ~/.local/state/browser-profiles/example-site \
        --url https://example.com/login

**The credential.** The example passes a username and a password, for a
conventional form with both, plus the website stored in the `url` field,
passed on with `--field url`; without the website the filler refuses. The
filler needs `url` and at least one of the other two. Given only a username,
it fills the first visible input matching its username selectors and submits. Given only a
password, it fills the first visible password input and submits. Given both
when the page has a password input but no input its username selectors
recognise, it fills the password alone. Field detection is a fixed list of
selectors (autocomplete, type, name and id); pass `--user-selector` or
`--pass-selector` when a form doesn't match it. Policy has to allow
credentials, and the `url` field if `credential_fields_enabled` is set (see
"Credentials and other typed items"). For an existing account, ask the owner
for it on a page with `keydrop request example-site --type credential
--fields url`, and tell them to fill in Website, which the page shows as
optional; or have them run `keydrop put example-site --stdin --username
<user> --url https://example.com` in their own terminal, which prompts for the
password without echo. `put --generate` makes a new password that no site
knows yet, so use it for an account you are about to create and set it there
yourself; the `example-site` item from "Storing a value from this machine"
was made that way, with `--url`, so it already has every field the filler
needs. `put` refuses a name that already exists: to give an existing
`put`-made credential a website, store it again with `--replace`, and for
an item a person stored, have them change it on the vault page.

**The site.** An origin is a scheme, host and port. `--url` has to be https
and on the same origin as the credential's stored website, and the page has
to still be on that origin after loading and again right before each field
is filled. If the login form lives on a separate sign-in origin, store that
origin as the credential's website and pass a `--url` on it; changing only
`--url` doesn't work. `--allow-http-localhost` also accepts plain http to
`localhost`, `127.0.0.1` or `[::1]`, for testing against a local page.

**What it does.** It opens `--url` in a Chromium window using the persistent
profile in `--profile`, finds the username and password inputs (or uses
`--user-selector` and `--pass-selector`), fills them, and submits. The
password only goes into an `input type=password`, whatever `--pass-selector`
matches, and both fields have to be in the site's own page, not a frame
inside it; selectors can't contain `>>` or `internal:`, which is how
Playwright reaches into frames. The window is headed by default so a person
can finish a second factor (`--headless` turns that off). After submitting it
waits two seconds, then up to `--timeout` seconds (300 by default) for the
page to look done with the login (see `signed in` below); finding the form
and loading pages take extra time before that.

The filler reads the credential only from stdin, never from its arguments or
environment, and never prints it or its length. The page it fills receives
the username and password, as any login form does, and the profile directory
keeps whatever the site stores there, such as session cookies.

**What it reports.** Operational outcomes are status lines on stdout, with an
empty stderr:

- exit 0: `filled`, then `signed in`. This means two checks passed: the
  page's URL differs from the URL it had once `--url` finished loading
  (before any step of a two-step form), and neither the first
  `input type=password` nor the first `autocomplete=one-time-code` input on
  the page is visible. It is a heuristic. A redirect to an error
  page passes it, and a site that signs you in without changing the URL
  times out instead. Check the session in the profile before relying on it,
  and expect it to carry over only if the site keeps it in the profile.
- exit 1: `filled` then `timed out waiting for the sign-in to finish` or
  `browser closed`, or a single line when it didn't fill: `no login form
  found`, `no password field found`, `page moved to another site; not
  filling` and similar, or `stopped` on a signal.

Usage and setup failures go to stderr, starting `fill-login: `, with nothing
on stdout. Most are one line; a bad or missing argument adds the usage, and
a missing Playwright adds install instructions. Exit 2 is bad arguments or
input (including a `--url` that isn't the credential's site). Exit 3 is
setup: a checkout that tracks module files (see "Reviewing and starting
it"), Playwright missing or failing to load, a `--profile` directory that
can't be created, or a browser that won't start. `--help` prints the usage
on stdout and exits 0. `run` passes the filler's status back as its own, so
1 and 2 also overlap keydrop's: read stdout for the filler's status lines,
and stderr for a `keydrop: ` or `fill-login: ` line.

**Reviewing and starting it.** The filler is code that receives the
credential, and it runs from the checkout, so review it with `keydrop` and
keep the checkout at exactly the commit you read: Install has the review
command (`-- contrib package.json`) and the two checks to run after the
merge. Don't edit or switch branches in that checkout afterwards. Before
loading Playwright, the filler refuses with exit 3 if the checkout tracks
any `node_modules` entry, or a `package.json` in `contrib/` or at the top,
since Node could load either as `playwright`. Ones you made yourself with
`npm install` are untracked and allowed.

Always start it by its absolute path in your keydrop checkout
(`~/src/keydrop/contrib/fill-login.mjs` in these examples). `keydrop run`
starts the command from the current directory, so a relative
`contrib/fill-login.mjs` would run whatever file of that name the directory
you're standing in has, and hand it the credential. If the checkout isn't at
the path you were told, ask the person who cloned it where it is. Never work
it out from the current directory.

**Playwright.** The filler needs Node and Playwright, which isn't bundled.
Install it in the keydrop checkout (`.gitignore` covers the `node_modules/`
and `package*.json` it leaves):

    cd ~/src/keydrop && npm install playwright && npx playwright install chromium

The lookup is anchored to the filler's own file and Node's module paths,
not to the directory you start it from. For `playwright`, then
`playwright-core`, it searches `node_modules` directories in `contrib/` and
every directory above it, including the checkout's parents (so a directory
above the checkout, such as your home folder, can supply one), then node's
global folders: every entry in `NODE_PATH`, `~/.node_modules`,
`~/.node_libraries` and `<prefix>/lib/node`, then `<prefix>/lib/node_modules`
(`npm install -g playwright`; on Windows, `node_modules` beside `node.exe`),
where `<prefix>` is the directory holding the running `node` binary's `bin`
directory. The current directory is searched only when it is one of those
directories, or through a relative `NODE_PATH` entry (such as `.`), which
resolves against it. Leave `NODE_PATH` unset, or set it to an absolute
directory you trust: the filler holds the password, and only code you
installed for it should run in that process.

### The home page under launchd

`keydrop home` is the vault page without a TTL, meant to stay up. Set it up
once:

    keydrop home --new-link        # prints the link once; bookmark it
    sed -e "s#__LABEL__#local.keydrop.home#" \
        -e "s#__PYTHON__#$(command -v python3)#" \
        -e "s#__KEYDROP__#$HOME/.local/bin/keydrop#" \
        -e "s#__LOG__#$HOME/.local/state/keydrop/home.launchd.log#" \
        ~/src/keydrop/launchd/keydrop-home.plist.template \
        > ~/Library/LaunchAgents/local.keydrop.home.plist
    launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/local.keydrop.home.plist

The label must match `launchd_label` in the config. Use an absolute path for
python3, because launchd doesn't read your shell's PATH.

### Stopping and unlocking

`keydrop home --stop` (or the Stop button on the page) takes the route down
and leaves a flag that keeps the page down. It only reports success once
`serve status` shows no route on the home port still pointing at the page.
The flag lives in the state dir, and the launchd job reads only the config
file, so run `--stop`, `--new-link` and `--unlock` without `KEYDROP_*`
variables set: `--new-link` and `--unlock` refuse while any is set (add
`--force` if you mean it), and `--stop` warns. A broken `owner_login` or
`account` setting doesn't block `--stop`; a broken `state_dir` or `home_port`
does, since it would aim the stop at the wrong page. Five bad requests in 24 hours lock
it the same way, and a restart doesn't clear the lock. Both exit 0, so launchd
leaves the job stopped. To bring it back:

    keydrop home --unlock
    launchctl kickstart gui/$(id -u)/local.keydrop.home

To remove it, run `keydrop home --stop` first, then `launchctl bootout
gui/$(id -u)/local.keydrop.home`. Don't remove the home port's serve route by
hand while the page is up.

`keydrop home --new-link` replaces the link without a restart. The old one
stops working.

## Threat model

The invariants every implementation keeps are in `SPEC.md` section 4. The
reasoning behind each check in this implementation is in the docstring at the
top of `keydrop`.

What it defends against:

- **The value reaching a chat, a log or argv.** It goes from the browser to
  keydrop, then to `security -i` on stdin as hex. Logs hold only name, time
  and outcome. Every write is read back before the page says "Stored".
- **Other people on the tailnet.** Every request needs the owner's
  `Tailscale-User-Login`, which `tailscale serve` sets and peers can't forge.
  Lookalike spellings of that header are refused.
- **Guessing the link.** The token is 256 bits, compared in constant time.
  On a one-shot request or vault link, 5 bad requests (a wrong token, or no
  owner login) end the link early. On the home page only a wrong token sent
  with the owner's login and same-origin or direct-navigation Fetch Metadata
  counts; 5 of those in 24 hours lock it until `keydrop home --unlock`.
  Anything else gets a bare 404 and isn't counted.
- **Browsers on the Mac.** An exact Host allowlist stops DNS rebinding. Form
  tokens, on every page including the one-shot request, and Fetch Metadata
  and exact Origin checks stop cross-site posts, so a site that learns a link
  can't submit its own value through the owner's browser. A cross-site
  request can't run up strikes on the home page.
- **Slow clients.** Every request has a deadline for its whole duration and
  the link's own end, so a client trickling bytes can't hold a page open or
  land a write after the link expired.
- **A loopback port left open to the tailnet.** Under userspace networking,
  tailscaled forwards tailnet traffic to `127.0.0.1:<same port>` when serve
  doesn't claim it. keydrop uses the same port on both sides, listens only
  after the route exists, and checks on every request that the route is
  still its own, exiting if not.
- **Leftover routes.** Teardown on every exit path and a reap for killed
  processes. keydrop keeps a ledger of every serve route it creates
  (`routes.json` in the state dir) and only ever sweeps ledger entries no
  live record owns, and only while the route still points where keydrop
  pointed it. A route keydrop didn't create is never removed, whatever it
  looks like.
- **Funnel.** If Funnel gets turned on for a page's port, the page treats its
  route as gone: it answers a bare 404 and exits.
- **Reading values through the page.** The vault and home pages are
  write-only.

What it doesn't defend against:

- **Anything running as you on the Mac.** It can run `keydrop get` or
  `security`. keydrop protects the way into the keychain, not the keychain.
- **Local processes connecting to 127.0.0.1**, which can send any header.
  They still need the token.
- **A compromised device signed in as the owner**, or anyone holding the
  link. Treat the link like a short-lived password.
- **A compromised tailscaled or tailnet admin.**
- **Untested setups.** The port analysis was worked out against tailscaled
  with userspace networking. A kernel-TUN tailscaled, such as the macOS app,
  hasn't been analysed.

Notes from the vault page are stored in plain text in the state dir, so
don't put secrets in them.

## Tests

The four core suites, for any change to `keydrop`:

    tests/keydrop-test
    tests/keydrop-home-test
    tests/keydrop-management-test
    tests/keydrop-review-test

and the filler's suite, for any change to `contrib/fill-login.mjs` or to a
doc that shows its command:

    tests/fill-login-test

No suite touches a real keychain or a real tailnet. `security` is a fake
(`tests/fakes.py`) that keeps items in a JSON file, and `tailscale` is a stub
that keeps the serve config in another JSON file. Pages run on 127.0.0.1, and
the suites send the headers serve would set. They do bind loopback ports and
spawn background processes, and they need `plutil` and `git`.

`tests/fill-login-test` always scans the command examples in `README.md`,
`SPEC.md`, `CONTRIBUTING.md`, the skill and the filler's own header for a
filler path that isn't absolute (a scan of example lines, not a shell
parser). Without Node it skips everything else. With Node it checks the
filler's argument and input refusals, its refusal of a checkout that tracks
module files, and that it never loads Playwright from the current
directory. Its browser cases (refusals on a local page, and a successful
fill and submit) run whenever it can resolve a Playwright package the way
the filler does, and are skipped only when it can't. It doesn't check for
Chromium first: with Playwright but no Chromium, those cases fail. A run
with the browser cases skipped covers a doc change; a change to the
filler's code needs them run.

The fakes copy today's output formats, so after a macOS or Tailscale upgrade,
do one request by hand.

## Agent skill

`skills/keydrop-setup/SKILL.md` is written for any coding agent, in any
harness. It walks the agent through taking stock of the machine, choosing a
vault and transport (the reference implementation where it fits, adapters
built to `SPEC.md` where it doesn't), proving conformance, and then asking
for secrets through a link instead of in chat.

## Contributing

We'd love feedback and new use cases, from a vault we haven't covered to a
harness that wants credentials. Open an issue describing what you're trying
to do. `CONTRIBUTING.md` has the steps for contributing an adapter or item
type and says how contributions are reviewed.

## License

MIT. See `LICENSE`.
