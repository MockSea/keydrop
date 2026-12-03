# keydrop

keydrop gets a secret, such as an API key, from you into the macOS login
keychain without anyone pasting it into a chat, a terminal history or a
config file. A local tool or an agent asks for a key by name. keydrop
prints a one-shot link on your tailnet, and the page behind it is a single
password field (or, for a typed item such as a credential, the fields that
type needs). You open the link on a device signed in to your tailnet as
the owner (`owner_login` in the config; any other login gets a blank page),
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
and upgrading are the same steps: fetch, read what changed, then install
exactly the commit you read.

    mkdir -p ~/.local/bin ~/.local/share/keydrop
    sha= && git -C ~/src/keydrop fetch -q origin && sha=$(git -C ~/src/keydrop rev-parse --verify -q 'origin/main^{commit}') && echo "$sha"
    old=$(cat ~/.local/share/keydrop/installed-sha 2>/dev/null) || old=
    blob=; test -z "$old" || blob=$(git -C ~/src/keydrop rev-parse --verify "${old}^{commit}:keydrop" 2>/dev/null) || blob=
    if [ -z "$old" ] || [ -z "$blob" ] || [ "$blob" != "$(git -C ~/src/keydrop hash-object --no-filters ~/.local/bin/keydrop 2>/dev/null)" ]; then old=4b825dc642cb6eb9a060e54bf8d69288fbee4904; fi
    d=; test -n "$sha" && d=$(mktemp "${TMPDIR:-/tmp}/keydrop.XXXXXXXX") && git -C ~/src/keydrop diff --no-color --text --no-textconv --no-ext-diff --no-renames "$old" "$sha" > "$d" && LC_ALL=C cat -vt "$d" | fold -w "$(tput cols || echo 80)" | less -+S || sha=; test -z "$d" || rm -f "$d"
    t=; test -n "$sha" && { test ! -d ~/.local/bin/keydrop || { echo '~/.local/bin/keydrop is a directory; not installing' >&2; false; }; } && printf 'install %s? [y/N] ' "$sha" && IFS= read -r a && test "$a" = y && t=$(mktemp "${TMPDIR:-/tmp}/keydrop.XXXXXXXX") && git -C ~/src/keydrop show "$sha":keydrop > "$t" && install -m 0755 "$t" ~/.local/bin/keydrop && cmp -s "$t" ~/.local/bin/keydrop && printf '%s\n' "$sha" > ~/.local/share/keydrop/installed-sha || sha=; test -z "$t" || rm -f "$t"

The line beginning `sha=` leaves `$sha` empty unless the fetch and the
lookup both succeed. The `diff` line empties it again if `mktemp`, git or
the pager fails. By default it doesn't check `cat` or `fold`, since the
pipeline's status is the pager's (with `pipefail` set, theirs counts too).
The last line installs nothing when `$sha` is empty. When `$sha` is set,
it checks before asking: if `~/.local/bin/keydrop` is a directory or a link
to one, it says so and installs nothing, since `install` would put the file inside it and
succeed. Otherwise it asks `install <sha>? [y/N]` and installs only if the
answer `read` returns is `y`, so quitting the pager on a diff you don't like
and answering anything else installs nothing. After installing it compares
`~/.local/bin/keydrop` with the commit's `keydrop` (`cmp`). If that
comparison or writing the install record fails, it empties `$sha` so the merge is skipped,
and it undoes nothing: whatever `install` wrote stays where it is. For
example, if you answered `y` after the path became a directory while the
prompt was open, `install` copied a file into that directory and the copy
stays there. Whenever it doesn't install, it empties `$sha`, so the `merge`
below does nothing. Afterwards it tries to remove its temporary
file, and that attempt never changes `$sha`, whether or not it works. It
starts by emptying `$t`, so it only targets the path this run's `mktemp`
returned, never one left in `$t` by an earlier run. The
`diff` line compares the recorded install with the fetched commit across the entire
tree, including the CLI, the launchd template, the filler and files read by
npm and Node. It uses the record only when that commit's CLI blob matches
the installed file. On a first install or when the record is missing or
doesn't match, it uses Git's empty tree and shows the full tree as additions.
It writes the diff to a temporary file first, so if git fails you get its error and no pager, rather than an
empty pager that looks like "nothing changed". The flags print every file
as text, so a `.gitattributes` in the commit can't reduce a file to "Binary
files differ", and print a renamed file as a deletion and an addition, so
its content shows. `cat -vt` prints control and non-ASCII bytes, tabs
included, as visible `^[`, `^I` and `M-` sequences, so an escape code in a
file can't hide a line from you in the terminal. `fold` breaks every line
at your terminal's width (`tput cols`, or 80 if that fails), and `less -+S`
turns off a `-S` in your `LESS` setting, so a line padded out past the edge
of the screen wraps instead of hiding its end. The two cover different
cases: `fold` still holds if you type `-S` while reading, and `-+S` holds
when line numbers (`-N`) take some of the width. Typing `-S` with line
numbers on, or narrowing the window while reading, can still hide the last
columns of a line. The diff shows each file as
git stores it, which is not always the bytes a checkout writes: a
`.gitattributes` rule (such as `working-tree-encoding`, `eol`, `ident` or an
lfs filter) changes them on checkout. keydrop tracks no `.gitattributes`, so
if the diff adds one, don't install that commit (the filler refuses a
checkout that tracks one anywhere). The diff compares two
commits, so it shows only what changed between them: it says nothing about
local edits. The last line installs `$sha`, the commit you read, not whatever
`origin/main` points at by then, and never the working tree, so a branch, an
uncommitted edit or a push that lands while you're reading can't end up
installed. `~/.local/bin` needs to be on your PATH.

Then move the checkout to `$sha` and check it before using the filler:

    test -n "$sha" && git -C ~/src/keydrop merge --ff-only "$sha"
    test "$(git -C ~/src/keydrop rev-parse HEAD)" = "$sha" && s=$(git -C ~/src/keydrop status --porcelain --untracked-files=all) && test -z "$s"

The `merge` is a one-time step. It runs only when `$sha` is set, which
after the install line means the installed bytes matched and the SHA was recorded. It moves the checkout forward to `$sha`,
fails if the checkout has diverged from `$sha`, and does nothing if the
checkout already contains `$sha`. The `test` line is the check to repeat:
it fails unless `$sha` is set and HEAD is exactly `$sha`, `git status` succeeds, and it prints
nothing: no staged change, no tracked file that git sees as edited, and no
untracked file outside git's excludes (`.gitignore`, `.git/info/exclude` and
your global excludes file). `--untracked-files=all` overrides a
`status.showUntrackedFiles=no` setting. git compares a file after its own
checkout conversions, so it can call a file clean whose bytes on disk differ from the index; the filler
checks its own bytes without conversions. Ignored files (`node_modules/`,
`package.json`, `package-lock.json`, `__pycache__/`) don't show there,
whoever wrote them, and the filler allows them too; a fetch or merge doesn't
create them, so delete any you didn't make before installing Playwright. If you
declined the install, `$sha` is empty, the `merge` does nothing and the
`test` line fails: the checkout and the installed `keydrop` are as they
were. If either line fails after an install, the installed `keydrop` is the
one the `install` line wrote; move the checkout to `$sha` and clear the
local changes before using the filler from it.

That matters for `contrib/fill-login.mjs`, which runs from this checkout,
not from an installed copy: use it only while the `test` line passes, and don't
edit or switch branches in the checkout afterwards. The filler doesn't run
these checks itself, since it can't know which commit you reviewed. Before
it reads the credential, it refuses to start if its own file holds a byte
other than printable ASCII and newline, if it isn't inside a git checkout,
if its file on disk differs byte for byte from its blob in git's index, or if
the checkout tracks any path with a non-ASCII character, a `.gitattributes`
anywhere, a `node_modules` entry anywhere, or a `package.json`,
`package-lock.json`, `npm-shrinkwrap.json` or `.npmrc` in `contrib/` or at
the top, in any letter case. The review diff shows a change committed
between the two commits it compares; the byte check catches a difference
between the filler on disk and the index, if the filler reaches the check,
which a changed filler with new code above the check doesn't. The content
check has the same limit: both run in `main()`, after any top-level code in
the file has already run. The non-ASCII rule
is there because macOS's case-insensitive filesystem also folds some
non-ASCII letters: it serves `package.jſon` (a long s) to a lookup for
`package.json`. The path checks inspect tracked paths.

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

`tailscale` is the path to the Tailscale CLI. A nonempty value, from the
file or from `KEYDROP_TAILSCALE`, is used as given and not checked: if it is
wrong, keydrop does not search further, and commands that talk to Tailscale
can fail. When keydrop looks up the tailnet host, it reports `tailscale not
reachable`. With a bad path, `home --stop` can instead report that it
couldn't confirm removal of the serve route. When the setting is empty, keydrop uses
`tailscale` on PATH, else the first of `/opt/homebrew/bin/tailscale`,
`/usr/local/bin/tailscale` and the CLI inside the App Store app
(`/Applications/Tailscale.app/Contents/MacOS/Tailscale`) that is an
executable file. If none is, `request`, `vault` and `home` refuse to start
and report the missing binary once configuration validation passes. The supplied LaunchAgent sets no PATH, so the home page
gets launchd's default; if that PATH lacks your Homebrew directory and the
binary is somewhere other than the locations above, set `tailscale` to the
full path.

## Use

    keydrop request <name> [--note "what it's for"] [--ttl 15m] [--http] [<fields>]
        <fields> is at most one of:
          --type secret
          [--type credential] --fields totp,url,notes
          --type credential
          --type <template>    (or --template <template>)
          --fields '<JSON list>'
          --schema <file>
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
Don't name a request `vault`: `keydrop cancel vault` ends a vault session and
can't reach a request with that name. A key named `openai-api-key` is stored as the generic password with service
`keydrop.openai-api-key` and account `keydrop` (with the default prefix and
account).

Asking for a key:

    $ keydrop request openai-api-key --note "for the summariser"
    https://your-mac.your-tailnet.ts.net:61234/3vQx...

`request` prints the link and returns; the page runs in the background. It
stops after one good submit, after a store that fails, after the TTL (15
minutes by default, an hour at most; `--ttl` takes `90s`, `15m`, `1h` or
bare seconds), after five bad requests or 50 requests
(requests for another host name aren't counted), when its serve route
disappears, or on `keydrop cancel <name>`. `keydrop status` lists what's still
pending, plus ended requests whose route teardown failed and is retried on
every reap. A name gone from `status` tells you only that the request ended. The page says "Stored" only
after a verified write, so before using a value just submitted, get the
owner to confirm the page said "Stored". `keydrop list` can't tell you that:
an entry stored earlier under the same name still shows there, and nothing
in it says which submission it holds. A request that ends with no submit
leaves an existing value as it was. `request` warns on stderr when the name
already exists. A request binds to the item's write revision, or to its
absence. If the item changes before submission, the page refuses the write.
Rotate an existing item without a write revision before requesting a
replacement. A submit that fails partway (the write
lands but its read-back, type check or metadata write fails) is not rolled
back, so the old value may already be gone. `keydrop get openai-api-key`
prints the value, adding a newline only when stdout is a terminal, so
`KEY=$(keydrop get openai-api-key) || exit 1` works for a value that doesn't end in a
newline. `$(...)` drops trailing newlines, so read a value that needs them
(some PEM files) another way, such as `run`.

`keydrop vault` prints a session link to a page that lists names, notes and
times and lets you add, replace and delete entries under the service prefix.
It never shows a stored value. A session ends at its TTL, on its Done
button, on `keydrop cancel vault`, after five bad requests or 400 requests
(counted as for `request`), or when its serve route disappears.

### Storing a value from this machine

`request` is for a value a person has. When the tool or agent on the Mac makes
the value itself (say, the password for an account it is signing up for),
`put` stores it directly, with no link and no page:

    $ some-tool --print-token | keydrop put example-token --stdin
    stored example-token
    $ some-tool --print-token | keydrop put example-token --stdin --replace
    replaced example-token
    $ keydrop put example-site --generate --username agent@example.com --url https://example.com
    stored example-site (username agent@example.com)

`--generate` makes a 24-character password (`--length` 12 to 128; 0 means
the default) of letters, digits and `-_.!@#%+=`, with at least one of each.
`--stdin` reads the value from a pipe, or prompts without echo at a
terminal. At a terminal, keys typed before the prompt appears are thrown
away with a warning (they were echoed, so clear them from the screen), and
Ctrl-C cancels: `Cancelled.`, exit 130. From a pipe, one trailing line ending (`\n` or `\r\n`) is dropped, as `echo` adds one;
a plain secret then also loses any leading and trailing whitespace, as the
page's form does. A credential password keeps its remaining whitespace. A value that must end in a newline (some PEM files) loses
it. Neither ever takes the value as an argument, and `put` never prints it
(a credential's username is printed on success):
read it back with `get`. `--username` stores a credential exactly as the
form would, so policy has to allow credentials. `--url <site>` (only with
`--username`) adds the credential's website, which `contrib/fill-login.mjs`
needs; it isn't a secret, so it can go on the command line.

`put` refuses a name with a request pending, and a name that already exists
unless given `--replace`. A replace prints `replaced <name>` and says when
it changes the item's type (a secret replaced with `--username`, or a
credential replaced without it); at a terminal the prompt names the item.
It keeps the rotate-by date, the note unless a nonempty `--note` is given, and a
credential's website unless `--url` is given. `--replace` requires the
current write revision to match the provenance recorded by `put`. A write
through a page invalidates that match, and items without a write revision
have to be managed through a page. That holds only while the agent has no other way to change
keydrop's state or write to the keychain: not by editing the state folder,
not by running `security`, and not through any command it may start, or
that command's arguments or configuration. An agent allowed to run `keydrop
run` with any command has such a way, since `run` starts whatever it is
given.

`put` writes a line to the request log and to `home-audit.log` when it
stores, replaces or fails to store, when checking whether the name exists
errors or times out, and when the name exists but `put` didn't make it
(checked before `--replace`, so this applies with or without it). If it
can't find the login keychain, the size check fails first: it says the item
is too long for the keychain, exits 2 and writes no log line. Its other
refusals are only the error message: bad arguments (except a `--note` over
200 characters, which exits 1), policy, an item too big
for the keychain, piped input over 8192 bytes, a pending request, and a name
`put` made that exists without `--replace` exit 2. A value the form would
reject (an empty value or username, a username or website over its field's
limit, an invalid `--url` website) exits 1. If writing the note fails after
a verified store, `put` exits with a Python traceback and writes no log
line.

### Credentials and other typed items

By default every item is a single secret. To accept logins, turn the type on
in `policy.json` in the state dir:

    {"types_enabled": ["secret", "credential"],
     "credential_fields_enabled": ["url", "notes"]}

`keydrop request staging-admin --type credential --fields url` then shows
username, password and website inputs, and `keydrop get staging-admin
--field password` reads one field back. `get` on a typed item without
`--field` refuses, so a careless `get` can't print a username next to its
password. `credential_fields_enabled` limits which optional fields (`totp`,
`url`, `notes`) a request may ask for; leave it out to allow all three. A
request that policy refuses, or whose type, fields or schema are invalid,
exits 2 and opens nothing; a bad TTL, a name already pending or a missing
owner login in the config exits 1.

`--type` (or `--template`) also takes a built-in template (`api-key`,
`username-password`, `aws`, `google-oauth`, `stripe` and others), and
`--fields '<JSON list>'` or `--schema <file>` proposes any fields an agent
needs. A request takes one of these: `--type` or `--template`, a JSON
`--fields` list, or `--schema`. The comma-separated `--fields totp,url,notes`
is the exception: it goes with `--type credential`, or alone, which means
the same thing. The request page shows
exactly those fields, and refuses a submit that tries to change them, so the
item stored is the one the agent can read back; editing fields is on the
vault and home pages' add and rotate forms. With credentials on, a request
with none of those flags whose name is a multi-field template (`keydrop request aws`)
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
stored damaged. A file is stored byte for byte, and the page shows the
field's limit next to the picker; a file at that limit can still be refused
once the item's encoding and other fields are added:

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
  similar): exit 1. Once the login keychain is found, a `security` call that
  hangs past its 30-second limit ends keydrop with a Python traceback, also
  exit 1;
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
codes overlap keydrop's. keydrop's own failures, apart from that traceback,
are one stderr line starting `keydrop: `. The command can print the same
prefix, so the prefix doesn't prove the line is keydrop's.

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
filler needs `url` and at least one of the other two; `run` stops before
starting it if a `--field` you name isn't stored, so for an item with only
one of them, name only that one and `url`. Given only a username,
it fills the first visible input matching its username selectors and submits. Given only a
password, it fills the first visible password input and submits. Given both
when the page has a password input but no input its username selectors
recognise, it fills the password alone. Field detection is a fixed list of
selectors (autocomplete, type, name and id); pass `--user-selector` or
`--pass-selector` when a form doesn't match it. Storing the credential
needs policy to allow credentials, and the `url` field if
`credential_fields_enabled` is set (see "Credentials and other typed
items"); `run` and the filler read an item already stored whatever the
policy says now. For an existing account, ask the owner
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
profile in `--profile` and looks for the inputs. The password input is the
first visible match for `--pass-selector` (default `input[type="password"]`),
waited for up to ten seconds. The username input is the first visible match
for `--user-selector`, or for the first selector in its fixed list that has
a visible match; it waits up to ten seconds for one only when it found no
password input, and otherwise looks once. When the credential has a
password and the page has a username input but no password input, it fills
the username, submits, and waits up to ten seconds for the password input of
a two-step form. A credential with only a username gets it filled and
submitted once. To submit, it clicks
the first submit button in the field's form if that is visible, and
otherwise presses Enter in the field. The password only goes into an `input
type=password`, whatever `--pass-selector` matches, and both fields have to
be in the site's own page, not a frame inside it; selectors can't contain
`>>` or `internal:`, which is how Playwright reaches into frames. The window
is headed by default so a person can finish a second factor (`--headless`
turns that off). After submitting it waits two seconds, then up to
`--timeout` seconds (300 by default) for the page to look done with the
login (see `signed in` below); finding the form and loading pages take extra
time before that.

The filler reads the credential only from stdin, never from its arguments or
environment, and never prints it or its length. The page it fills receives
the username and password, as any login form does, and the profile directory
keeps whatever the site stores there, such as session cookies. Before it
loads Playwright it removes `DEBUG`, `DEBUG_FILE`, `PWDEBUG` and
`PWDEBUGIMPL` from its environment, which the browser inherits, because
Playwright's `DEBUG=pw:api` log prints each value it types.

**What it reports.** Operational outcomes are status lines on stdout. The
filler writes nothing to stderr for them, but Node and Playwright share its
output streams and can write warnings there:

- exit 0: `filled`, then `signed in`. This means two checks passed: the
  page's URL differs from the URL it had once `--url` finished loading
  (before any step of a two-step form), and neither the first
  `input[type="password"]` nor the first `autocomplete=one-time-code` input
  on the page is visible. It is a heuristic, and it doesn't check the
  origin. A redirect to an error page, on any site, passes it when that page
  shows no password or code input, and a site that signs you in without
  changing the URL times out instead. Check the session in the profile before relying on it,
  and expect it to carry over only if the site keeps it in the profile.
- exit 1: `filled` then `timed out waiting for the sign-in to finish` or
  `browser closed`, or a single line when it didn't finish filling: `no
  login form found`, `no password field found`, `page moved to another
  site; not filling` and similar. Once the browser is up, SIGINT, SIGTERM
  or SIGHUP prints `stopped` and exits 1, so `stopped` can be the only line,
  or follow any of the others; before that, or for another signal that
  kills the filler, `run` reports exit 128 plus the signal's number. A
  single line doesn't mean nothing was typed: on a two-step form
  the username may already be filled and submitted when `no password field
  found` is printed. `browser closed` is also what it prints for any other
  error after `filled`, such as the page going away during the two-second
  wait; it doesn't check that the window closed. An error before `filled`
  prints `couldn't fill the form`, whatever was typed by then.

Usage and setup failures go to stderr as a line starting `fill-login: `,
with nothing on stdout. An unexpected or missing argument adds the usage, a
missing Playwright points to the "Playwright" paragraph below, and a browser
that won't start adds the first line of Playwright's error; each of the
others is one fixed line.
Exit 2 is bad arguments or input: an unexpected or missing argument, a
`--timeout` that isn't a positive number, a selector with `>>` or
`internal:`, a `--url` that isn't https (or local http with
`--allow-http-localhost`), stdin that can't be read or isn't a JSON
object with the fields above, or a `--url` that isn't the
credential's site. Exit 3 is setup: the filler can't read its own file,
holds a byte other than printable ASCII and newline, or isn't inside a git
checkout, git can't list
the checkout's tracked files, the filler differs from its index blob or isn't in the index, the
checkout tracks a non-ASCII path, a `.gitattributes`, a `node_modules`
entry or npm files (see "Reviewing and starting it"), Playwright is missing or fails to load, the `--profile` directory
can't be created, or the browser won't start. `--help` prints the usage on
stdout and exits 0. `run` passes the filler's status back as its own, so 1
and 2 also overlap keydrop's: read stdout for the filler's status lines, and
stderr for a `keydrop: ` or `fill-login: ` line.

**Reviewing and starting it.** The filler is code that receives the
credential, and it runs from the checkout, so review it with `keydrop` and
use it only while the checkout passes the `test` line in Install (at `$sha`,
nothing in `git status`). Don't edit or switch branches in that checkout
afterwards. Before reading stdin, the filler exits 3 if its own file holds a
byte other than printable ASCII and newline, or if no git checkout is above
it (after Node resolves a symlink to it), so a copy or a symlink to one
outside a checkout won't run. In the nearest checkout above it, it exits 3
if git can't list it; if the filler's own file
differs from its blob in the index (`git hash-object --no-filters` against
`git rev-parse :contrib/fill-login.mjs`) or isn't in the index; or if the
checkout tracks any path with a non-ASCII character, a `.gitattributes`
anywhere, a `node_modules` entry anywhere, or a `package.json`,
`package-lock.json`, `npm-shrinkwrap.json` or `.npmrc` in `contrib/` or at
the top, in any letter case. A `.gitattributes` rule or `core.autocrlf` can
make the checked-out filler differ from the blob the review diff showed;
the byte check refuses that for the filler, and the `.gitattributes`
refusal stops a tracked rule from doing it to other files (rules in
`.git/info/attributes` or your git config aren't checked). An unstaged edit
to the filler counts as a difference. Node could load a tracked `node_modules` or `package.json` as
`playwright`, and npm reads the other files when you install it. Files you
made yourself with `npm install` are untracked and allowed. None of these
checks compares the checkout with the commit you reviewed.

Always start it by its absolute path in your keydrop checkout
(`~/src/keydrop/contrib/fill-login.mjs` in these examples). `keydrop run`
starts the command from the current directory, so a relative
`contrib/fill-login.mjs` would run whatever file of that name the directory
you're standing in has, and hand it the credential. If the checkout isn't at
the path you were told, ask the person who cloned it where it is. Never work
it out from the current directory.

**Playwright.** The filler needs Node and Playwright, which isn't bundled.
Install it in the keydrop checkout after the Install checks pass, so any
tracked npm file there, such as `.npmrc`, is in the commit you reviewed: npm
reads it before the filler has run any check of its own. `.gitignore` covers
the `node_modules/`, `package.json` and `package-lock.json` it leaves:

    cd ~/src/keydrop && npm install --prefix . playwright@1.64.1 && ./node_modules/.bin/playwright install chromium

The version is exact so the install can't pick up a newer release than the
one you chose, and `playwright` pins its `playwright-core` the same way;
change it deliberately to upgrade. `--prefix .` keeps npm from installing into a parent directory that already
has a `node_modules` or `package.json`. npm also reads your own `~/.npmrc`.
The checkout is the recommended place because the filler finds Playwright
there without `NODE_PATH`.

The lookup is anchored to the filler's own file and Node's install, not to
the directory you start it from. The filler asks Node to resolve
`playwright`, then `playwright-core`, from three starting points in turn:
its own file, then `<prefix>/lib/node_modules` (where `npm install -g
playwright` puts it), then `node_modules` beside the `node` binary (Windows
global installs). `<prefix>` is the directory holding the running `node`
binary's `bin` directory. Each resolution is Node's own: the nearest
`package.json` above the starting point, if it names itself that package
and has `exports` (package self-reference); then `node_modules` in that
directory and every directory above it (from the filler, that is
`contrib/`, the checkout and its parents, so a directory above the
checkout, such as your home folder, can supply one); then node's global
folders: every entry in `NODE_PATH`, `~/.node_modules`, `~/.node_libraries`
and `<prefix>/lib/node`. The first package found that has `chromium` is
used. One without it is skipped, and one that fails to load stops the
search with exit 3. The current directory is searched only when it is one
of those directories, or through a relative `NODE_PATH` entry (such as
`.`), which resolves against it. Leave
`NODE_PATH` unset, or set it to an absolute directory you trust: the filler
holds the password, and only code you installed for it should run in that
process.

### The home page under launchd

`keydrop home` is the vault page without a TTL, meant to stay up. Set it up
once:

    keydrop home --new-link        # prints the link once; bookmark it
    label=$(keydrop config | sed -n 's/^launchd_label  *//p')
    state=$(keydrop config | sed -n 's/^state_dir  *//p')
    mkdir -p ~/Library/LaunchAgents "$state"
    sha=$(cat ~/.local/share/keydrop/installed-sha) && [ -n "$sha" ] &&
    t=$(mktemp "${TMPDIR:-/tmp}/keydrop.XXXXXXXX") &&
    git -C ~/src/keydrop show "$sha":launchd/keydrop-home.plist.template > "$t" &&
    sed -e "s#__LABEL__#$label#" \
        -e "s#__PYTHON__#$(command -v python3)#" \
        -e "s#__KEYDROP__#$HOME/.local/bin/keydrop#" \
        -e "s#__LOG__#$state/home.launchd.log#" \
        "$t" > ~/Library/LaunchAgents/"$label".plist && rm -f "$t" &&
    launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/"$label".plist

The template comes from the commit recorded in `installed-sha`, the one
whose `launchd` changes the install step showed you. If `installed-sha` is missing or empty, nothing is rendered or loaded.
Run it with no `KEYDROP_*` variables set, so `keydrop config` prints what the
launchd job will read: the label then matches `launchd_label` and the log
goes in the state dir. Use an absolute path for python3, because launchd
doesn't read your shell's PATH.

### Stopping and unlocking

`keydrop home --stop` (or the Stop button on the page) takes the route down
and leaves a flag that keeps the page down. `--stop` only reports success
once `serve status` shows no route at all on the home port. The Stop
button sends its "Stopped" page before teardown starts, and
the `keydrop home` process exits 0 after a Stop even if removing the route
failed. The pending record stays marked `teardown_failed` and a later
reap retries. Run `keydrop home --stop` to confirm.
The flag lives in the state dir, and the launchd job reads only the config
file, so run `--stop`, `--new-link` and `--unlock` without `KEYDROP_*`
variables set: `--new-link` and `--unlock` refuse while any is set (add
`--force` if you mean it), and `--stop` warns. A broken `owner_login` or
`account` setting doesn't block `--stop`; a broken `state_dir` or `home_port`
does, since it would aim the stop at the wrong page. Five bad requests in 24 hours lock
it the same way, and a restart doesn't clear the lock.

When the page is stopped or locked, the `keydrop home` process that launchd
runs exits 0, so launchd leaves the job stopped. `keydrop home --stop` itself
exits 0 once it has confirmed the route is gone, and 1 if it couldn't
confirm that; the flag is set either way, so run it again. To bring the page
back (`--unlock` prints the `kickstart` line with your label; `$label` is
set as in the setup above):

    keydrop home --unlock
    launchctl kickstart gui/$(id -u)/"$label"

To remove it, run `keydrop home --stop` first, then `launchctl bootout
gui/$(id -u)/"$label"`. Don't remove the home port's serve route by
hand while the page is up.

If the link stops loading, `keydrop status` says whether the page is
stopped or locked, and since when. The page also prints that reason to
stderr (`home.launchd.log` under the plist above) before it exits, and
`keydrop.log` in the state dir has a `strike n/5` line for each bad request.

`keydrop home --new-link` replaces the link without a restart. The old one
stops working. A visit to it counts as a strike only under the home page
rules below. For a wrong token that counts, the page says the link is
invalid and shows how many strikes are used.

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
  A bad request is a wrong token, a method other than GET or POST, a
  malformed or oversized form (400, 413) or a bad form token (403). On a
  one-shot request or vault link, 5 bad requests end the link early, and a
  request without the owner's login counts as one. Paths browsers fetch on
  their own (anything starting `/favicon`, `/apple-touch-icon` or
  `/robots.txt`) never count on any page: a wrong token, an unsupported
  method or a missing login there is a bare 404 and nothing more. On the
  home page a bad request counts only when it carries the owner's login and
  exactly one `Sec-Fetch-Site` header of `same-origin` or `none`; 5 of those
  in 24 hours lock it until `keydrop home --unlock`. Without the owner's
  login, or when the first `Sec-Fetch-Site` header is `cross-site` or
  `same-site`, the home page answers a bare 404 before checking the token,
  and counts nothing. A request whose header is absent or empty, or doubled
  with a first value other than those two, never counts either, and with
  the right token gets the page. Every request that gets past those checks
  with the owner's login uses the per-minute request budget; past it the
  home page answers 429. That counter is in memory and starts again on a
  restart, while the hourly write limit and the lockout are kept in
  `home.json`.
- **Browsers on the Mac.** An exact Host allowlist stops DNS rebinding. Form
  tokens, on every page including the one-shot request, and Fetch Metadata
  and exact Origin checks stop cross-site posts, so a site that learns a
  link can't submit its own value through the owner's browser. A cross-site
  request can't run up strikes on the home page.
- **Slow clients.** Reading a request has a deadline: every read on a
  connection must finish within 20 seconds of it opening, or by the link's
  own end if that comes first, so a client trickling bytes can't hold a
  page open. The deadline covers reading the request, not the work done
  after it. Waiting for the store lock gives up at the link's end. The
  one-shot request page also checks the end just before taking the lock
  and again once it holds it, before checking the current revision and
  attempting the store. The vault page
  doesn't check again once it holds the lock: its keychain existence check
  and then the add, rotate or delete go ahead even if the link ends
  meanwhile. Keychain calls have their own timeouts, so any write can
  finish after the link's end.
- **A loopback port left open to the tailnet.** Under userspace networking,
  tailscaled forwards tailnet traffic to `127.0.0.1:<same port>` when serve
  doesn't claim it. keydrop uses the same port on both sides, listens only
  after the route exists, and checks on every request that the route is
  still its own, exiting if not.
- **Leftover routes.** On every exit path the process can catch (a
  finished page, TTL, lockout, cancel, SIGTERM, SIGINT, SIGHUP, an
  exception), keydrop tries to remove its route and counts it removed only
  once `serve status` confirms it. When it can't confirm that, the record
  stays marked `teardown-failed` and a later `request`, `vault`, `status`,
  `home` or `home --stop` retries; a retry can fail the same way, so the
  route can stay up until tailscale answers. A SIGKILL skips teardown, and
  the same commands reap the route later. keydrop keeps a ledger of every
  serve route it creates (`routes.json` in the state dir), and the reap
  only sweeps ledger entries no live record owns, and only while the route
  still points where keydrop pointed it. A page's own teardown checks the
  live route's shape and mode without consulting the ledger.
  `keydrop home --stop` also removes a route whose one handler proxies to the
  home page's local address (`127.0.0.1:<home port>`), whether or not the
  ledger has it, but only in the mode `home.json` records for it (HTTPS
  unless set otherwise). A route on that port pointing anywhere else, or at
  the same address in the other mode, is left alone, and `--stop` then
  exits 1 saying it couldn't confirm the route is gone.
- **Funnel.** If Funnel gets turned on for a page's port, the page treats its
  route as gone: it answers a bare 404 and exits.
- **Reading values through the page.** The vault and home pages are
  write-only.

What it doesn't defend against:

- **Anything running as you on the Mac.** It can run `keydrop get` or
  `security`. keydrop protects the way into the keychain, not the keychain.
- **Local processes connecting to 127.0.0.1**, which can send any header.
  They still need the token.
- **A compromised device signed in as the owner.** With the link it can do
  whatever the owner can on that page. The link alone isn't enough: a request
  also needs the owner's tailnet login, or has to come from a local process
  on the Mac (above). Treat the link like a password. A one-shot or vault
  link ends with its TTL; the home link has none and works until
  `keydrop home --new-link` replaces it.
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
that keeps the serve config in another JSON file. `keydrop-test` and
`keydrop-home-test` run pages on 127.0.0.1 ports, send the headers serve
would set, and spawn background processes. `keydrop-review-test` binds no
port: it sends each request over a socket pair straight into the page's
handler. `keydrop-management-test` uses no sockets. `keydrop-home-test` also
needs `plutil`, `git` and `/usr/sbin/lsof`. Its install case runs the
README's install block with `less` writing into a pipe, so it checks the
diff the block prints and its install prompt, not paging in a terminal.

`tests/fill-login-test` always scans the command examples in `README.md`,
`SPEC.md`, `CONTRIBUTING.md`, the skill and the filler's own header for a
filler path that isn't absolute (a scan of example lines, not a shell
parser). Without Node it skips everything else. With Node it checks the
filler's argument and input refusals; its refusal of its own file when it
holds a control or non-ASCII byte or sits outside a git checkout (a copy, or
a tracked symlink to one); its refusal of checkouts that track non-ASCII
paths, a `.gitattributes`, `node_modules` or npm files (in several letter
cases), or whose `.gitattributes` rules rewrite the filler on disk; and that a
`node_modules/playwright` in the directory it's started from isn't loaded
when that directory isn't on the lookup path. Its browser cases (refusals on
a local page, and a successful fill and submit) run whenever a Playwright
package resolves the way the filler looks it up. That probe only resolves
the package; it doesn't launch a browser, so with Playwright but no
Chromium those cases fail. A run with the browser cases skipped covers a doc
change; a change to the filler's code needs them run.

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
