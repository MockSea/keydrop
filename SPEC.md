# keydrop specification

Status: draft, version 0.1.

This document describes what any keydrop must do, whatever language it is
written in and whatever machine it runs on. The Python file `keydrop` in this
repo is the reference implementation. It runs on macOS with the login
keychain as its vault and `tailscale serve` as its transport. Other
implementations can use a different vault and a different transport, as long
as they keep the flow, the page, the wording and the invariants below.

The words MUST, MUST NOT, SHOULD and MAY are used as in RFC 2119.

## Contents

1. [What keydrop is for](#1-what-keydrop-is-for)
2. [Terms](#2-terms)
3. [The flow](#3-the-flow)
4. [Invariants](#4-invariants)
5. [Item types](#5-item-types)
6. [Command interface](#6-command-interface)
7. [UX contract](#7-ux-contract)
8. [Vault adapters](#8-vault-adapters)
9. [Transport adapters](#9-transport-adapters)
10. [Conformance](#10-conformance)
11. [Extending keydrop](#11-extending-keydrop)
12. [The reference implementation against this spec](#12-the-reference-implementation-against-this-spec)
13. [Open questions](#13-open-questions)
14. [Contributing](#14-contributing)

## 1. What keydrop is for

A local tool or an agent needs a secret it doesn't have. Asking the person to
paste it into a chat, a terminal or a config file leaves a copy wherever that
text is kept. keydrop replaces the paste with a link. The requester asks for an
item by name. keydrop prints a one-shot link. The owner opens it on a device
they trust, types or pastes the value into a page, and submits. The value goes
straight into a vault on the machine, the page shuts down, and the requester
reads the value back by name.

keydrop protects the path into the vault. It does not protect the vault from
software already running as the owner on that machine.

## 2. Terms

- **Owner.** The one person allowed to submit values. Identified by a login
  the transport can prove (for example a tailnet login). Being at the
  machine is not an identity (9.4).
- **Requester.** The tool or agent that asks for an item and later reads it.
  It runs on the same machine as the vault.
- **Item.** What gets stored under one name. It has a type (section 5) and one
  or more fields.
- **Page.** The web page the owner submits through. One request serves one
  page.
- **Link.** The URL of a page. It carries the page token.
- **Page token.** 256 bits of randomness in the link path. Holding it is
  necessary to reach the page. It is never sufficient on its own.
- **Vault adapter.** The part of an implementation that stores, reads, lists
  and deletes items in a particular secret store (section 8).
- **Transport adapter.** The part that makes the page reachable by the owner,
  proves who is connecting, and tears the route down again (section 9).
- **Policy.** The per-machine settings that decide which item types and
  transports are allowed at all.

## 3. The flow

```mermaid
sequenceDiagram
    participant R as Requester
    participant K as keydrop
    participant T as Transport
    participant O as Owner's browser
    participant V as Vault
    R->>K: request <name> --type <type> --note "what it's for"
    K->>K: check policy, name, type
    K->>T: open route to a local listener
    K-->>R: link (printed once)
    R-->>O: link, sent over any channel
    O->>T: GET link
    T->>K: request + proven identity
    K->>K: route still ours, Host, identity, token
    K-->>O: form for <type>
    O->>T: POST fields
    T->>K: request + proven identity
    K->>V: store(name, item) without argv
    K->>V: get(name), compare digests
    K-->>O: "Stored. You can close this."
    K->>T: close route, confirm it is gone
    R->>K: get <name> [--field f]
    K->>V: get(name)
    K-->>R: value on stdout
```

In words:

1. **Request.** The requester runs `keydrop request <name>` with a type and a
   note. keydrop checks the name, checks that policy allows the type, and
   refuses before opening anything if either fails.
2. **Open.** keydrop binds a local listener, asks the transport adapter for a
   route to it, confirms the route exists, and only then starts accepting
   connections. It prints the link and detaches.
3. **Deliver the link.** The requester passes the link to the owner over
   whatever channel it already has. Clients reaching the page through the
   transport still need the owner's verified identity.
4. **Submit.** Every request to the page is checked in this order: the route is
   still the one keydrop opened, the Host is on the allowlist, the transport's
   identity is the owner, the token matches. Only then is the form shown or a
   submission read.
5. **Store and verify.** keydrop hands the item to the vault adapter, reads it
   back, and compares. Only a match counts as stored.
6. **Close.** keydrop answers the owner with the result and stops the
   listener. It attempts to remove the route and checks the result
   separately (I7).
7. **Read back.** The requester captures the value from `keydrop get <name>`
   on stdout, or has `keydrop run <name> -- <cmd>` write it to a command's
   stdin, and doesn't print it anywhere else.

A request also ends on TTL, on too many bad requests, on cancel, and on any
signal or crash. Every one of those paths tries to close the route and keeps
its record for a retry until the transport confirms the route is gone, except
a kill the process can't catch (SIGKILL): that route is left for the next
sweep (I7).

### Optional surfaces

Two longer-lived surfaces build on the same page and the same checks. Both are
OPTIONAL. An implementation that offers them MUST meet every invariant for
them too.

- **Vault session.** A page held open for one TTL that lists names and lets
  the owner add, replace and delete items. It never shows a stored value.
- **Home page.** A vault session without a TTL, run by a service manager. It
  replaces the TTL with a persistent lockout, a write rate limit, an audit log
  and a stop switch.

## 4. Invariants

These hold in every implementation, for every item type, vault and transport.
None of them is configurable. An implementation that cannot meet one on a given
machine MUST refuse to run there and say which one.

**I1. One-shot link.** A request link accepts exactly one successful
submission. After it, the listener shuts down and teardown attempts route
removal under I7. A replayed link gets no form. The listener MAY first stay up
for a second tap on `Store` (7.2). It takes no new request after 2 seconds or
past the TTL; one it is already answering may finish later. It stores nothing in
that time.

**I2. Bounded lifetime.** Every request link has a TTL. The default is 15
minutes and the maximum is 1 hour. At expiry the listener shuts down
and teardown attempts route removal under I7. A request still arriving
or waiting for the store lock stores nothing.
A write that already holds the store lock when the TTL passes may still
complete. Reading every request also has its own deadline, however slowly
its bytes arrive, so one client can't hold a page past its TTL. The home page is
the one exception and replaces the TTL with I10's lockout and rate limit.

**I3. Only the owner can submit.** Every request, of every method, to every
path, is refused unless the transport has proven that the connecting identity
is the configured owner. If no owner is configured, nothing starts. There is
no fallback to "anyone who has the link".

**I4. The token is necessary.** The link carries at least 256 bits from a
cryptographically secure generator. Comparison is constant-time. A small fixed
number of bad requests (the reference uses 5) ends a one-shot page early.

**I5. The value never leaves the path browser → page → vault.** No field
marked secret (section 5) ever appears in:

- the argv of any process, including the vault's own CLI;
- an environment variable of a child process (the one exception is the vault's
  own access token, 8.2);
- any log, audit file or state file keydrop writes;
- an HTTP response body, header or redirect (the one exception is a card's
  network and last four digits, I8);
- shell history, a chat transcript, or any output keydrop itself produces
  for the requester, except when the requester explicitly runs `get` and
  consumes stdout itself;
- an error message, including errors from a failed or mismatched store.

The page token is held to the same rule outside the link itself. Where a
token must persist, keydrop stores its SHA-256.

`run` (6.2) writes the value to a child's stdin, which is none of the places
above. What the child then does with it, including printing it into output
the requester captures, is covered by I14, not I5.

**I6. Verified store.** A store counts only once the vault returns exactly
the submitted item. The page says "Stored" only after that comparison
succeeds. A vault CLI's exit status is not evidence on its own.

**I7. The page shuts down.** The listener exits at TTL, lockout, cancel,
signal or crash, and teardown attempts to close the route. A successful
store also ends a one-shot request. Vault and home stay open after a
successful store. Teardown counts only once the transport confirms the
route is gone.
Until then the record stays and a later sweep retries. Routes left by a
killed process are candidates for that sweep, and only routes keydrop itself created
are ever removed: every teardown, not just the orphan sweep, first checks the
route still points where keydrop pointed it, and leaves it alone if not. A
teardown that can't read the transport's state keeps its record and retries.

**I8. Read-back by name only.** The requester reads items through `get <name>`,
or passes them on through `run <name>`, on the same machine. No page, response or log ever renders a stored value.
The vault and home pages are write-only.

There is one exception. When a `card` request (5.7) is stored, the reply to
that submit names the card's network and shows the last four digits of its
number, so the owner can see which card went in. A second tap on `Store` gets
that reply again (7.2). Nothing else of the card is
shown, and those two appear nowhere else: not in a header, URL, page title,
log, state file, `list`, a later page, or the vault and home pages.

**I9. The route is checked on every request.** Before anything else, each
request confirms the route still points at this listener and is not exposed
more widely than it was opened (for Tailscale, Funnel off). If it cannot
confirm that, it answers a bare 404 and the page exits.

**I10. Strikes only from the owner.** On any surface that persists a lockout,
a bad request only counts as a strike when it carries the owner's proven
identity and exactly one `Sec-Fetch-Site` header whose value is `same-origin`
or `none`. A request with that header absent, empty or repeated never
counts as a strike, so a non-browser client, or a page that sends no Fetch
Metadata, cannot spend the owner's strikes. A stranger or a cross-site page cannot
lock the owner out.

**I11. No public, unauthenticated exposure.** The page is never reachable
from the public internet without the transport authenticating the owner.
Section 9 lists what this rules out.

**I12. Policy is enforced before a link exists.** The command line refuses
a request for an item type or field disabled by policy. An implementation with configurable
transport policy also refuses a request for a disabled transport. No link
is printed and no route is opened.

**I13. A file is a value, nothing more.** A field takes a file when it is
marked `"input": "file"` (5.1), and then a file is the only way to fill it.
The one value of a plain `secret` request takes a typed value or a file. An
upload is held to every rule a typed value is: I5 and I8 cover its
contents, the field's `max` and the vault's `max_bytes` (8.1) apply to it,
and the whole-item limit is checked after every file on the form has been
read. In addition:

- the request body's size is checked against a fixed cap before any of it is
  read, and a larger body is refused unread;
- the file's name and the part's own content type are never used, logged,
  stored or rendered;
- a file part with no bytes means no file was chosen (browsers, iOS Safari
  included, send one for an empty file input);
- where a value takes either (a plain `secret`), it gets a typed value or a
  file, never both: both is refused, and neither counts as blank;
- a file is stored exactly as sent, trailing newline included. It MUST be
  UTF-8 text with no NUL bytes and not only whitespace, or it is refused.

**I14. `run` hands the value to one child's stdin and nowhere else.** When
`run` is implemented (6.2), the value goes vault → keydrop → the stdin of the
command it starts, and that is its only path out of keydrop:

- it is never in the child's argv or environment, nor in the argv or
  environment of anything else keydrop starts;
- keydrop's own stdout and stderr never carry it, on success or on any
  failure;
- an item, field or command that can't be resolved fails before the child
  starts, so a half-built value is never sent.

What the child does with the value is outside this guarantee. A child that
prints its stdin, logs it, passes it on argv or sends it over the network
has the value, and so does whoever reads that. I14 covers keydrop's side of
the pipe: what reaches the requester through keydrop itself, and what other
processes on the machine can see in argv and the environment. Choosing a
child that keeps the value to itself is the requester's job.

## 5. Item types

The requester declares the type when it asks. The page renders the fields for
that type. The vault stores the whole item under one name.

### 5.1 Field model

Every field has:

| Property | Meaning |
|---|---|
| `id` | lowercase identifier, used in the form and in `get --field` |
| `label` | exact text shown above the input |
| `kind` | `secret`, `text`, `url` or `select` (one of a fixed `options` list) |
| `required` | whether the submit is refused without it |
| `max` | maximum length: in characters for a typed value, in bytes for a file. The vault's `max_bytes` (8.1) limits the whole item |
| `check` | optional validation, applied server-side |
| `input` | optional, `text` (the default) or `file`; see below |

Fields of kind `secret` are covered by I5 and I8. They use a password input
with the no-save attributes in 7.3, except in the autofill types (5.7). Fields of kind `text` and `url` are also
never logged, and never rendered back, but they use visible inputs so the
owner can check what they typed.

`input` says what the field's one input is. `text`, the default, is a typed
input and takes no file. `file` is a file picker and takes nothing typed: a
multi-line value such as a private key in a `.p8` or `.pem` file, pasted into
a one-line input, loses its line breaks in the browser, before the page can
notice, and would be stored damaged. `file` is allowed only on `secret` and
`text` fields; `url` and `select` fields take no file. A plain `secret`
request (5.2) has no fields to mark, so its one input takes a typed value or
a file.

The reference implementation's schema JSON takes `id` or `name` (not both)
and stores it as `name`, and accepts one `check`, `"totp"`, on a `secret`
field, and `input` as above. Any other key in a field is refused.

### 5.2 `secret`

One value, such as an API key or a token. This is the default type when the
requester names none.

| id | label | kind | required | max |
|---|---|---|---|---|
| `value` | (no label; the item name is the heading) | secret | yes | 8192 |

`get <name>` prints the value, and `run <name>` sends it as raw bytes with
no newline added (6.2).

### 5.3 `credential`

A login for a site or service.

| id | label | kind | required | max | check |
|---|---|---|---|---|---|
| `username` | Username | text | yes | 512 | |
| `password` | Password | secret | yes | 8192 | |
| `totp` | One-time code secret | secret | no | 1024 | base32, or an `otpauth://` URI |
| `url` | Website | url | no | 2048 | `https://` or `http://` scheme |
| `notes` | Notes | secret | no | 2000 | |

The requester chooses which optional fields the page shows with
`--fields totp,url,notes`. Fields it doesn't ask for are not rendered.
`notes` here are part of the item and are secret. They are separate from the
requester's `--note`, which is shown on the page and is not secret: an
implementation MAY store it in plain text, and tells users not to put
secrets in it.

`get <name>` on a credential MUST require `--field <id>` and prints that one
field. It never prints all fields at once, so a careless `get` cannot dump a
password next to a username into a log. `run` sends a credential, like every
typed item, as a JSON object of the fields named with `--field` (6.2).

### 5.4 Storage format

A vault adapter that has native login items (1Password, Bitwarden, KeePassXC)
SHOULD map credential fields onto them. Every other adapter stores one value
per item:

- a `secret` is stored as the raw value, so a plain item stored by another
  tool or by hand reads back as a secret;
- every other type is stored as a JSON envelope:
  `{"keydrop":1,"type":"credential","fields":{"username":"…","password":"…"}}`,
  with absent optional fields omitted.

An adapter without native types MUST be able to tell a typed item from a raw
secret without any keydrop-side file, so the type survives losing keydrop's
state. The keychain adapter appends `.credential-v1` to the item's label and
reads it back after every store.

An adapter whose write channel has a size limit reports it as `max_bytes`
(8.1) and refuses a larger item before calling the store, leaving any
existing item untouched. The keychain adapter's limit is about 1.9 KB per
item, encoded: `security -i` reads each command with `fgets` into a
4096-byte buffer, so a line holds at most 4095 characters and the rest would
run as a second command. The value goes on the line as hex, and the
reference refuses any command line of 4096 characters or more before calling
`security`. Its `max_bytes` is the largest encoded item whose command line
stays under 4096 characters for the longest allowed name with the typed
label. The store checks the actual command line, so a shorter name or a
plain secret can hold slightly more.

### 5.5 Policy

Each implementation reads a policy with at least:

- `types_enabled`: the item types this machine accepts. The reference default
  is `["secret"]`. See open question Q2.
- `credential_fields_enabled`: the optional credential fields allowed. A
  machine can allow credentials but forbid TOTP seeds, for example.

A request for a disabled type or field is refused with
`keydrop: <type> requests are turned off on this machine` and exit status 2.
The reference names the field when a field is the reason
(`credential requests with a totp field are turned off on this machine`).
When `credential_fields_enabled` is absent, every optional field is allowed.
The vault and home pages offer only enabled types.

The autofill types (5.7) are each enabled by their own name.

### 5.6 Names

Names match `^[a-z0-9._-]{1,64}$`. Every adapter MUST accept exactly this set,
and MUST validate a name before it reaches any vault command, query or path.
An adapter whose store cannot represent this set refuses to start.

### 5.7 Autofill types: `card`, `address`, `login`

These exist so the owner's phone or password manager can fill the form. Their
inputs carry the `autocomplete` token below instead of the no-save attributes
(7.3). Every field is kind `secret` except `login`'s `username`, which is
`text`. Fields appear in this order and there are no others.

| Type | id | label | required | autocomplete | type, inputmode |
|---|---|---|---|---|---|
| `card` | `name` | Name on card | yes | `cc-name` | text |
| | `number` | Card number | yes | `cc-number` | text, numeric |
| | `exp` | Expiry | yes | `cc-exp-month` and `cc-exp-year` | two pickers |
| | `csc` | Security code | yes | `cc-csc` | text, numeric |
| `address` | `name` | Full name | yes | `name` | text |
| | `line1` | Address line 1 | yes | `address-line1` | text |
| | `line2` | Address line 2 | no | `address-line2` | text |
| | `city` | City | yes | `address-level2` | text |
| | `state` | State or region | no | `address-level1` | text |
| | `postal_code` | Postal code | only in the US | `postal-code` | text |
| | `country` | Country | yes | `country` | picker |
| | `tel` | Phone | no | `tel` | tel, tel |
| | `email` | Email | no | `email` | email, email |
| `login` | `username` | Username or email | yes | `username` | text |
| | `password` | Password | yes | `current-password` | password |

- The owner never has to know a format. The server takes any reasonable
  spelling, with or without spaces, dashes, dots and brackets, and stores one.
  It is the only judge; the page's script (7.1) is a convenience.
  - `number` is stored as digits only, 12 to 19 of them, and must pass the Luhn
    check. Its input has no `maxlength`, which would cut a spaced number short.
  - `exp` is stored as `MM/YYYY`; a month in the past, or a year more than 30
    ahead, is refused. The page has a
    month picker (`01 - January`) and a year picker that starts at this year,
    sent as `exp_month` and `exp_year`. One `exp` (`1/29`, `01/2029`) is
    accepted in their place, never beside them.
  - `csc` is 4 digits for American Express, 3 for the other networks below, and
    3 or 4 when the network is `Other`.
  - `country` is stored as its two-letter ISO 3166-1 code (and `XK`). The picker
    lists the United States first and starts on it. A code, the listed name or a
    common other name is accepted; anything else is refused.
  - When `country` is `US`, `state` is stored as its two-letter code and takes a
    code or a full name, `postal_code` as `12345` or `12345-6789`, and `tel` as
    `(555) 555-5555`, with ` x12` for an extension; an area code that starts with
    0 or 1 is refused. A `tel` that starts with `+` is stored as typed.
  - For any other country, `state`, `postal_code` and `tel` are stored as typed.
    A `tel` needs at least 5 digits.
  - `postal_code` can't be blank when `country` is `US`. Some countries have none,
    so elsewhere it can. Its label ends `(optional outside the US)`, and only the
    script marks the input `required`, while the country is the United States. An
    item saved under a definition that always required it is still an `address`.
  - `email` needs an `@` with text on both sides and no spaces.
  - Other values are trimmed, except `password`, which is stored exactly.
- A stored `card` has one more field, `network`. The server works it out from the
  first digits of `number` when the card is saved, and `get --field network`
  reads it like the rest. It isn't in the type's definition and no page asks for
  it: a form that sends one is refused (S-BAD-FORM). A number no row matches is
  `Other`, and never a reason to refuse a card. Someone with the vault could type
  any `network` there, so a read refuses one that isn't a name in this table, and
  the error doesn't quote it. The same check covers an item whose type isn't
  recorded, as that item may be a card. The error then says how to record the
  type, for a card and for an item with a `network` field of its own.

  | `network` | First digits |
  |---|---|
  | `Visa` | 4 |
  | `Mastercard` | 51 to 55, 2221 to 2720 |
  | `American Express` | 34, 37 |
  | `Discover` | 6011, 644 to 649, 65 |
  | `Diners` | 300 to 305, 3095, 36, 38, 39 |
  | `JCB` | 3528 to 3589 |
  | `UnionPay` | 62 |
  | `Other` | anything else |

- A card stored without a `network` isn't changed: asking for that field fails
  like any absent field. Saving the card again adds it.
- The `card` page says `Once it's stored, this page shows only the card network
  and the last four digits.` in place of the line saying stored values never
  appear.
- Only a request for the type gets this markup. A custom schema can't ask for
  an `autocomplete` token.
- `get` and `run` need `--field`, as for a credential.
- The transport must be HTTPS. Browsers don't offer cards on a plain page. A
  vault page served over plain HTTP neither shows nor stores these types.
- The `login` page, and the vault's form to rotate one, say `Your phone can't tell
  which site this is for. Open your phone's passwords list and search for the
  login.` Password managers match logins to the page's own website. `request`
  suggests a `--note` on stderr when a `login` has none.

## 6. Command interface

Every implementation provides these commands with these meanings. Flag names
are part of the contract so that one skill can drive any implementation.

| Command | Does |
|---|---|
| `request <name> [--type T] [--fields a,b] [--note TEXT] [--ttl D]` | opens a page and prints the link on stdout, then detaches |
| `get <name> [--field F]` | prints one value on stdout, adding a newline only when stdout is a terminal; a value's own trailing newlines are kept |
| `list` | prints names, types and times; never values |
| `status` | prints pending requests and sessions |
| `cancel <name>` | ends a pending request (`cancel vault` ends all pending vault sessions in the configured state directory); says so on stderr if the page is still finishing a change and its route is still up |
| `config` | prints settings in effect, including policy and chosen adapters |
| `vault [--ttl D]` | OPTIONAL. opens a vault session |
| `home [--new-link \| --stop \| --unlock]` | OPTIONAL. the always-on page |
| `put <name> (--generate \| --stdin) [--username U [--url SITE]] [--replace]` | OPTIONAL. the local write path (6.1) |
| `run <name> [--field F]... -- <cmd> [args...]` | OPTIONAL. starts `<cmd>` with the value on its stdin (6.2) |

Exit status: 0 on success, 1 when the item doesn't exist, 2 for a refused
request (bad name, disabled type, invalid TTL, policy), 3 for a vault or
transport failure. `run` has its own table (6.2). `--ttl` accepts `<n>s`,
`<n>m` or `<n>h`.

The reference implementation differs from this table on `list`, `config`,
`--ttl` and exit status; section 12 lists each difference.

No command takes a value as an argument or from an environment variable.

The reference adds, beyond this contract:

- `request <name> --type <template>` or `--template <service>` proposes a
  built-in field set (`api-key`, `username-password`, `aws` and others);
  `--fields '<JSON list>'` or `--schema <file>` proposes custom fields. The
  request page shows exactly those fields: the owner can't add, remove or
  change one there, and a submit that carries a schema of its own is refused
  as S-BAD-FORM. Editing fields is part of the add and rotate forms on the
  vault and home pages only. A bare name that
  matches a multi-field template proposes it only when credentials are
  enabled.
- `list` prints names only, one per line, for scripts; `list --long` adds
  type, created and updated (ISO 8601, UTC), tab-separated. An empty vault
  prints nothing on stdout and `keydrop: nothing stored` on stderr.
- `request` under a name that already exists warns on stderr that a value
  stored through the link replaces it, and still prints the link. A request
  captures the target's write revision or its absence. Submission checks
  that precondition under the same lock as storage. A changed target returns
  409 and needs a new link. If the vault cannot be read, or an existing item
  has no revision yet, the request is refused before it opens a link.
- An unknown command prints one line naming it, exit 2; for `delete`, `rm`,
  `remove` and the like, the line says deletes are on the vault page.
- `get <name> --field F` is required for every non-secret item, not just
  credentials.

### 6.1 `put`, the local write path

`request`, `vault` and `home` bring a value in from a person through a page.
`put` is for a value that starts on the machine: a password the agent
generates for an account it owns, or a token another local tool prints. It
opens no page and no route, so I1 to I4 and I9 to I11 have nothing to apply
to; like `get`, it trusts whoever can already run commands as the owner on
this machine (section 1).

- The value never touches argv or stdout. `--generate` makes it inside
  keydrop from a CSPRNG; `--stdin` reads it from stdin (a no-echo prompt at a
  terminal). The reference drops one trailing line ending (`\n` or `\r\n`)
  from piped input, then applies form validation. A plain secret loses
  leading and trailing whitespace. A credential password keeps its
  remaining whitespace. Any other argument is refused without being echoed. On success
  `put` prints `stored <name>`, or `replaced <name>` when it overwrote an
  item, plus in brackets the username when one was given, `website kept`,
  and the type change when a replace turned a secret into a credential or
  back; nothing else. I5 holds as for a form submit.
- At a terminal the prompt is `value: `, or `new value for <name> (replaces
  the current one): ` for a replace of an existing item. Keys typed before
  the prompt are read off and thrown away with a warning on stderr, since
  the terminal echoed them. Ctrl-D at the prompt is an empty value (exit 1);
  Ctrl-C prints `Cancelled.` and exits 130.
- It is the form's write, not a second one: the same name check (5.6), the
  same policy check (5.5, I12), the same item encoding (with `--username`, a
  `credential` envelope per 5.4 and the same field definitions), the same
  size limit and the same verified store (I6). `--url SITE`, only with
  `--username`, adds the credential's optional `url` field, checked as the
  form checks it. A website isn't a secret, so it may be an argument.
- It refuses a name with a pending request. It replaces an existing value
  only with `--replace` and proof that `put` stored the current revision.
  A page write invalidates that permission before attempting to change the
  vault. A replace keeps the item's rotate-by date, its note unless `--note`
  is given, and a credential's website unless `--url` is given.
- Serialize the replacement checks, vault write and provenance update with
  page writes to the same vault namespace, including writers with different
  state directories. See §12 for how the reference stores provenance.
  This protection assumes the agent cannot modify keydrop's state or write
  directly to the vault, including through a command it can launch or
  control through arguments or configuration. A harness that relies on
  this protection MUST enforce those restrictions. An unrestricted `run`
  grant (6.2) can start a command that bypasses them.
- `put` writes a line to `home-audit.log` as well as the request log, in
  the same time/name/event shape and never with a value, when it stores,
  replaces or fails to store, when it can't check the vault for the name,
  and when it refuses for origin. Its refusals before that point (arguments,
  name, policy, field values, size) and its refusals for a pending request
  or for an existing name that `put` made, given without `--replace`, write
  no log line. The origin check runs before the `--replace` check.
- Exit status as above: 2 for a refusal, including an existing name. The
  reference's exceptions are in section 12.

### 6.2 `run`, a value to a command without printing it

`run` reads an item and starts a command with the value on the command's
stdin, so a requester can pass a value on without it appearing in its own
output. Like `get` and `put` it opens no page and trusts whoever can already
run commands as the owner on this machine (section 1). It launches any
command it is given, so granting it unrestricted is granting a shell, which
breaks the condition 6.1's `--replace` guarantee depends on. I14 is its
invariant.

- **Arguments.** The first `--` ends keydrop's arguments; everything after
  it is the command and its arguments, passed as an argv list with no shell.
  Before it come the name and zero or more `--field <id>` flags. A missing
  `--`, an empty command, a missing name or any other argument is refused,
  and a refused argument is never echoed.
- **What the child reads.** For a `secret`, the value's bytes exactly, with
  no trailing newline added. The only field flag a `secret` accepts is
  `--field value`, which means the same; any other is refused as an unknown
  field (exit 1). For every typed item (any type but `secret`, including
  templates and custom fields), at least one `--field` is required and the
  child reads one JSON object (UTF-8, no trailing newline) holding exactly
  the fields asked for, each as a string, keyed by field id. A field asked
  for twice appears once. Without `--field` the request is refused (exit 2).
  A field the item doesn't hold fails like `get --field` does (exit 1), and
  the error names the fields the item does hold; an optional field left
  blank when the item was stored is not held. keydrop closes the child's
  stdin after the value, so the child sees end of file.
- **Order.** The name, the item and every field are resolved before the
  command is started. A failure at any of those steps starts nothing.
- **The child's output.** The child inherits keydrop's stdout and stderr and
  its environment, unchanged. keydrop itself prints nothing on success.
- **A child that doesn't read.** keydrop MUST NOT hang or fail because the
  child exits or closes stdin without reading it. The child's exit status is
  still what `run` returns.
- **Signals.** Termination and hangup signals sent to keydrop while the
  child runs are passed on to the child. An interrupt from a terminal
  already reaches the child through its process group, so keydrop doesn't
  pass that one on again.
- **Exit status.** This list is the whole of `run`'s status rules; the
  general summary in section 6 doesn't apply to it.

  | When | Status |
  |---|---|
  | the child started and exited | the child's own status |
  | the child was ended by signal N | 128 + N |
  | the item doesn't exist, or a field isn't held or is unknown | 1 |
  | a refused request: bad or missing arguments, no `--field` on a typed item | 2 |
  | the vault couldn't be read | 3 |
  | the command wasn't found | 127 |
  | the command was found but couldn't be started | 126 |

  `-h` or `--help` as an argument of its own before the `--` prints the
  usage and exits 0; as the value of a `--field` it is a field id. A
  refused argument gets one error line, not the usage. Because the child's
  codes overlap keydrop's, a caller that needs to tell them apart reads
  stderr: keydrop's own failures are one line starting `keydrop: `. That is
  a convention, not proof, since the child can print the same prefix.

## 7. UX contract

The owner should not be able to tell which implementation, vault or
transport is behind a link. Every implementation renders the same page
structure, the same copy and the same states. `reference/page.html` shows
each screen except S-TOO-LONG and S-TOO-BIG.

### 7.1 Page shell

Every screen uses this document, with `{body}` replaced:

```html
<!doctype html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<link rel="icon" href="data:,">
<title>keydrop</title>
<style>
body{font:17px -apple-system,system-ui,sans-serif;margin:0;padding:24px;max-width:480px}
h1{font-size:20px;margin:0 0 4px} h2{font-size:17px;margin:28px 0 8px} p{color:#555;margin:0 0 20px}
label{display:block;font-size:14px;color:#555;margin:0 0 4px}
input,button{font:inherit;width:100%;box-sizing:border-box;padding:14px;border-radius:10px}
input{border:1px solid #bbb;margin-bottom:12px} button{border:0;background:#111;color:#fff}
.err{color:#b00} .ok{color:#070} .meta{color:#777;font-size:14px;margin:2px 0 0}
.item{border-top:1px solid #ddd;padding:12px 0} .item b{word-break:break-all}
summary{color:#06c;margin-top:6px} details form{margin-top:10px}
button.del{background:#b00} button.quiet{background:#eee;color:#111;margin-top:28px}
.meta+form{margin-top:16px} .meta+.err{margin-top:12px}
</style></head><body>{body}</body></html>
```

Only the autofill types' forms (5.7) have a script; no other page does. It adds
the spaces, dashes and brackets as the owner types, shows the US state picker,
shows or hides a login's password, stops a submit the server would refuse,
turns `Store` off once it's tapped, and puts the link's end time in the phone's
own time. A refused form comes back empty, so a mistake
caught on the page saves the owner entering everything again. It is one static
inline script:

- Its bytes are the same for every request. Nothing from a request (name, note,
  label, error) is placed in it.
- It reads and changes only the form's own controls and the end time, stores
  nothing, logs nothing and makes no requests.
- The page's policy allows it by its SHA-256 hash alone: no `'unsafe-inline'` for
  scripts, no nonce, no outside file and no `connect-src`.
- Every form submits, and is checked in full, without it. A control that needs
  the script is `hidden` and has no name until the script shows it.

Every response carries these headers. On a page with that script the policy
also ends with `; script-src 'sha256-{hash of the script}'`.

```
Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'
Cache-Control: no-store
Referrer-Policy: no-referrer
X-Frame-Options: DENY
X-Content-Type-Options: nosniff
Content-Type: text/html; charset=utf-8
```

All dynamic text (item name, note, error) is HTML-escaped.

### 7.2 States

For the home messages below and in §7.4, the implementation supplies
`{unlock}` and `{restart}` instructions for the host and service manager.
The macOS reference uses “run keydrop home --unlock on the Mac” and
“run the launchctl kickstart line it prints”.

| ID | When | HTTP | Body |
|---|---|---|---|
| S-FORM | owner, valid token, page open | 200 | the form for the type (7.3) |
| S-STORED | submit stored and verified | 200 | `<h1>Stored. You can close this.</h1>`; for a `card`, `<h1>Stored. {Network} ending in {last four digits}.</h1>` and `<p>You can close this.</p>`, with `Card` in place of the network when it is `Other` (I8). If the item went to another vault than the one set up, `<h1>Stored.</h1>` (or the card's heading), then where it went, then `You can close this.` |
| S-EMPTY | a required field was blank: no typed value and no file | 400 | the form again, with `<p class="err">Nothing was entered.</p>` (for a typed item, `Nothing was entered for {Label}.`), the field's input marked `aria-invalid` and pointing at the error; the link is not used up. An autofill type's form shows its errors as in 7.3, and for a blank picker says `Choose the expiry month.`, `year` or `month and year` |
| S-INVALID | a field failed its check, got both a typed value and a file, or got a file that isn't text (I13) | 400 | the form again, with `<p class="err">{Label} doesn't look right.</p>`, or for an upload `Paste a value or choose a file, not both.` or the file's own reason; the link is not used up. An autofill type's form shows its errors as in 7.3 |
| S-TOO-LONG | a field or the encoded item is over its limit, after every file is read | 400 | the form again, with `<p class="err">That's too long to store in this vault.</p>`; the link is not used up |
| S-BAD-FORM | body malformed or wrong fields: a percent-escape that isn't one or doesn't decode to UTF-8, a body shorter than its `Content-Length`, more than one `Content-Length` or any `Transfer-Encoding`, a field the form doesn't have, or a schema on a request page | 400 | `<h1>That didn't look like the form.</h1>`; counts as a bad request |
| S-TOO-BIG | body over the fixed cap (I13), refused before it is read | 413 | `<h1>That's too long to store in this vault.</h1>`; counts as a bad request |
| S-STORE-FAILED | vault write failed or didn't verify | 500 | `<h1>Couldn't store it. Tell whoever sent you the link.</h1>`, then a `<p>` if there is something to know, such as that a copy may be left in the vault. It names no command and no exit status |
| S-STALE | form token missing, wrong or aged out, or another site's Origin or Fetch Metadata (7.3) | 403 | `<h1>That form is stale. Reload the page.</h1>`; counts as a bad request unless it is a real token that aged out |
| S-EXPIRED | TTL passed, listener still up (a request in flight when it passed) | 410 | `<h1>This link has expired. Ask for a new one.</h1>`; nothing is stored |
| S-CANCELLED | cancelled, listener still up | 410 | `<h1>This link was cancelled. Nothing was stored.</h1>` |
| S-USED | a submit has used the link up, listener still up | 410 | `<h1>This link has already been used.</h1>` |
| S-GONE | listener is down | none | connection refused, or the transport's own error |
| S-REFUSED | wrong identity, wrong token, wrong Host, route not ours; any method but GET and POST, after the same checks | 404 | empty body |
| S-BAD-LINK | home only: a wrong token, or any method but GET and POST, on a request that carries the owner's identity and is a strike under I10 | 404 | `<h1>This link isn't valid.</h1>` and `<p>It may be an old bookmark that keydrop home --new-link replaced, or mistyped. That was bad request {n} of {max} in 24 hours; at {max} this page locks until you {unlock}.</p>`; on the strike that locks it, `<p>That was bad request {max} of {max} in 24 hours, so this page is now locked. To bring it back, {unlock}, then {restart}.</p>`; counts as a bad request |

How the states fit together:

- **Wrong user is S-REFUSED.** Someone the transport authenticates as anyone
  other than the owner gets a bare 404, the same as a wrong token or a wrong
  Host. Telling them "this link is for someone else" would confirm that the
  link is live, so no implementation shows a distinct wrong-user screen.
- **The owner's own bad link is S-BAD-LINK.** On home, a request that has
  already passed the identity check and is a strike under I10 is the owner's
  own browser on a replaced or mistyped bookmark. It gets S-BAD-LINK instead
  of S-REFUSED, so the owner learns the link is wrong and how close the
  lockout is. Anyone else still gets S-REFUSED first, so it confirms nothing
  to them. Every strike is logged with its count.
- **Expired, cancelled and used need a live listener.** When the listener
  stops under I7, the owner sees S-GONE.
  S-EXPIRED, S-CANCELLED and S-USED are shown only when a request arrives
  between the event and the teardown, or on a surface that stays up (vault,
  home), and only to the owner holding the right token. An implementation
  MUST NOT keep a listener up longer just to show them, except for a second tap.
- **A second tap on `Store` gets the first one's reply.** A browser drops the
  first submit when a second one starts, and shows only the second's reply. With
  no listener, that is a connection error after the value was saved. So a request
  page that has answered the submit that used the link up MAY listen for up to 2
  seconds more, never past the TTL. Every check in this section still applies. A
  submit with the form token and exactly the same values gets the same status and
  body, whether the save worked or not. Any other submit, or a GET, gets S-USED.
  After one submit with other values, no submit gets the reply, so the page never
  confirms a guess at the value.
  Nothing is stored and no form is shown. To compare, the page keeps a keyed
  digest of the submission, in memory, not the values.
- **The form tells the owner the deadline.** On a surface with a deadline,
  S-FORM states when the link ends, in the host's local time with its
  zone (`Link ends at 10:41 PM PST.`), and with the date when that isn't today
  (`Link ends Dec 13 at 12:05 AM PST.`). The time is in a
  `<time id="ends" datetime="{UTC, ISO 8601}">`. On a page with the script (7.1),
  the script replaces it with the phone's own zone and time style, and says
  `tomorrow` or the date when that isn't today on the phone
  (`Link ends tomorrow at 12:05 AM.`), and names the zone when the phone's
  clocks change between now and the end. A page without the script keeps the
  host's time. The host's zone is the one it is set to; a requester's `TZ` MUST
  NOT change it.
- **Bad requests.** S-REFUSED (except a wrong Host, and a route that is no
  longer ours, which ends the page instead), S-BAD-LINK, S-BAD-FORM, S-TOO-BIG and a
  refused form token count toward I4's limit, under I10's rules on a
  surface that persists a lockout. Browser auto-fetches get S-REFUSED and do not count as strikes.
  The reference matches any path starting with `/favicon`,
  `/apple-touch-icon` or `/robots.txt`.

### 7.3 Forms

Every form carries a form token, a hidden `csrf` field separate from the
link's token: whoever has the link can build a form that posts to it from
any site, and the owner's browser would carry the owner's identity with it.
A POST is refused (S-STALE) without the right form token, when
`Sec-Fetch-Site` is present and not `same-origin` or `none`, or when `Origin`
is present, not `null`, and isn't exactly one of the page's own origins:
scheme, host and port.

Every typed input for a `secret` field (not a file input) outside the autofill
types (5.7) carries these attributes, which ask browsers and
password managers not to offer to save the value:

```
type="password" autocomplete="new-password" autocapitalize="off" autocorrect="off"
spellcheck="false" data-1p-ignore data-lpignore="true" data-bwignore data-form-type="other"
```

An autofill type's inputs carry the `autocomplete` token, `type` and `inputmode`
in 5.7, with `autocorrect="off" spellcheck="false"`, and none of the
`data-*` attributes above, which turn password managers away. Its form has
`autocomplete="on"`. After a refused submit the form comes back empty like
any other, and reports everything wrong at once. Above the form it says
`Nothing was saved. Enter every field again, and check: {Label}, {Label}.` Each
error is between its field's label and control and says what to fix. It never
quotes a value or names the card's network: the advice on `csc` is the same for
every card. The first wrong control has `autofocus`.

A second tap on `Store` saves nothing (7.2). Below the button a request page for
these types says `Saving can take a few seconds. Tap Store once.` The script
turns the button off on submit, and on again if the browser shows the page from
its cache.

An `address` page's `state` is a text input, so it takes any country's region
from a person or from autofill, with or without the script. The script lays a
picker of US states over it while the country is the United States and the text
is blank or a US state, and copies the choice into it. `postal_code` gets
`inputmode="numeric"` from the script, only for the United States. Choosing
another country puts a filled `tel` or `postal_code` back as it was given. A
`login` page's `password` starts hidden, and has a `Show` button that the script
makes work; submitting hides it again.

Inputs for other types' `text` and `url` fields carry `autocomplete="off" autocapitalize="off"
autocorrect="off" spellcheck="false"`. Every form that carries a value is
`<form method="post" action="{link path}" enctype="multipart/form-data" autocomplete="off">`.

A plain `secret`'s input is followed by a file input for the same value
(I13), `<input type="file" name="value.file" aria-label="Value as a file">`,
with a short line giving the limit in bytes. That input and its file
alternative MUST NOT carry `required`, because the browser would refuse a
form whose value came as a file; the server answers S-EMPTY instead. Every
field of a typed item has exactly one input (5.1): a typed input, or for a
field marked `"input": "file"` a file input
`<input type="file" id="{id}.file" name="{id}.file">` with the limit line,
labelled by the field's `<label>`. That one input carries `required` when the
field is required. The file input carries no `accept` attribute: text files
have no reliable type, and the server checks the bytes.

**`secret`:**

```html
<h1>{name}</h1>
<p>{note}</p>                                  <!-- only if a note was given -->
<p class="meta">Link ends <time id="ends" datetime="{UTC}">{end time}</time>.</p>
<p class="err">{error}</p>                     <!-- only on S-EMPTY / S-INVALID -->
<form method="post" action="{path}" enctype="multipart/form-data" autocomplete="off">
<input type="hidden" name="csrf" value="{form token}">
<input name="value" {secret attributes} autofocus>
<p class="meta">or a text file, up to {limit} bytes</p>
<input type="file" name="value.file" aria-label="Value as a file">
<button type="submit">Store</button></form>
```

**`credential`** (fields in this order; optional fields only when requested):

```html
<h1>{name}</h1>
<p>{note}</p>
<p class="meta">Link ends <time id="ends" datetime="{UTC}">{end time}</time>.</p>
<form method="post" action="{path}" enctype="multipart/form-data" autocomplete="off">
<input type="hidden" name="csrf" value="{form token}">
<label for="username">Username</label>
<input id="username" name="username" type="text" {text attributes} autofocus required>
<label for="password">Password</label>
<input id="password" name="password" {secret attributes} required>
<label for="totp">One-time code secret (optional)</label>
<input id="totp" name="totp" {secret attributes}>
<label for="url">Website (optional)</label>
<input id="url" name="url" type="url" {text attributes}>
<label for="notes">Notes (optional)</label>
<input id="notes" name="notes" {secret attributes}>
<button type="submit">Store</button></form>
```

A new type renders the same way: heading, note, deadline, one labelled input
per field in declared order (a file input for a field marked
`"input": "file"`), one `Store` button.

### 7.4 Vault and home pages

These are OPTIONAL. When present, they use this copy.

| Element | Text |
|---|---|
| title (vault) | `keydrop vault` |
| title (home) | `keydrop` |
| lifetime (vault) | `Link ends {end time}. Values are write-only here.`, with the end time as in 7.2 |
| lifetime (home) | `This page stays up until you stop it. Values are write-only here.` |
| empty list | `Nothing stored yet.` |
| item meta | `added {Mon D HH:MM} · updated {Mon D HH:MM}`, plus the type when it isn't `secret` |
| item actions | `Replace or delete` (a disclosure), `Replace`, `Delete…` |
| add heading | `Add` |
| add button | `Store` |
| flash after store | `Stored {name}.` |
| flash after delete | `Deleted {name}.` |
| confirm delete | `Delete {name}?` / `It goes from the vault for good.` / buttons `Delete {name}` and `Keep it` |
| end button (vault) | `Done, close this link` |
| end button (home) | `Stop this page` |
| after end (vault) | `Closed. The link is dead now.` |
| after stop (home) | `Stopped. To bring it back, {unlock}, then {restart}.` |
| after stop, flag not saved (home) | `Stopped, but the stop couldn't be saved, so the page may start again by itself. Free up disk space on the Mac, then run {stop} there.` |
| exists | `{name} already exists. Use Replace on it instead.` (the reference says `Rotate`) |
| missing | `There's no {name}.` |
| rate limited | `Too many changes in the last hour. Try again later.` |
| vault unreadable | `Couldn't read the vault.` |
| delete failed | `Couldn't delete {name}.` |
| store failed | `Couldn't store {name}.` |

Every POST on these pages carries a form token and is checked as in 7.3. A
successful write answers with a 303 to the page. An add or replace refused
for a field value comes back to the same form, with the error naming the
field and no value filled in; a refusal about the item itself (it exists,
it's missing, the rate limit, a failed store) comes back to the list with
the error. The existence check, the write and the metadata update for one
write, delete included, happen under one lock, so two writers can't both
find a name free. The page offers delete only through the confirm screen,
and a delete confirm carries a one-use token from that screen, bound to the
name and to the item's vault and write revision when it was shown: a
confirm without one, with one for another name, used twice, or for an item
written since or now read from another vault is refused with 409 and deletes
nothing. The page says that nothing was deleted and what to do next. The
delete itself goes to that vault, and takes that revision or nothing. A
rotate writes to the vault the item was found in, and replaces nothing if
that vault's next list leaves the item out. An item without a
revision must be rotated before it can be deleted.

## 8. Vault adapters

### 8.1 Interface

```
capabilities() -> {native_types: [type], write_channel: "stdin" | "file-descriptor" | "api",
                   lists_without_unlock: bool, max_bytes: int}
store(name, item)  -> ok | error(reason)       # upsert
get(name)          -> item | not_found | error(reason)
list()             -> [{name, type, created?, updated?, revision?}] | error(reason)
delete(name)       -> ok | not_found | error(reason)
```

- `max_bytes` is the largest encoded item `store` accepts, exactly, not an
  estimate. The page shows the smaller of it and the field's own `max` as
  the limit next to each file input. That limit is for the file alone: the
  whole encoded item (the file, the other fields and the 5.4 envelope) must
  also fit, and that is checked after the upload, so a file under the shown
  limit can still be refused for size.
- `item` is `{type, fields}`. For adapters without native types it is
  encoded per 5.4 before it reaches the store.
- `store` is followed by `get` and a digest comparison (I6). The adapter
  doesn't decide whether a store worked; keydrop does.
- `reason` strings MUST NOT contain any field value. Build them from fixed
  text and the name.
- Every adapter works inside one namespace (a service prefix, a folder, a
  vault, a collection, an attribute) and never reads, lists or deletes
  anything outside it. `delete` validates the name and the namespace before
  calling anything.
- `list` returns names and metadata without reading values where the store
  allows it.

### 8.2 How values reach the store

This is where most adapters go wrong, so it is spelled out. A value MUST reach
the store by one of:

1. the CLI's stdin, with the value encoded so the CLI's parser can't
   misread it (the reference sends hex through `security -i`);
2. an inherited file descriptor or a pipe the CLI reads as a file;
3. a library or OS API called in-process (for example `CredWriteW` on
   Windows, the Secret Service D-Bus API on Linux).

A temporary file is not a route, even a `0600` one: it outlives a crash or a
SIGKILL, which no `finally` covers (Q10). A CLI that only accepts the value as
an argument (or as part of a JSON or base64 blob in an argument), or only as
a file path, cannot be used that way. Wrap its API, pipe its
template through stdin if it supports that, or choose a different store.

A vault's access token is held to the same rule as a value, with one
exception. A CLI that takes it only from the environment may be given it
there, in that one process's environment and nowhere else. The token MUST NOT
be in argv, a log, or the environment of keydrop or any other child. If
keydrop stores the token as an item, `get` and `run` refuse that item, with or
without `--field`. They compare the store's own key for the item, not the name
typed, with every key the token may be under: the one in effect, the one in the
config file and the default. A setting given for one command then can't
disguise a token whose key is the default or comes from the config file. A key
set only in the environment is known only while it is set there.

That refusal prevents accidents. It isn't a boundary: anything running as the
user can still reach the token by naming another program as the CLI (in the
reference, `KEYDROP_OP` or an `op` earlier on `PATH`), by changing the config or
which file is read (`KEYDROP_CONFIG`), or by asking the store directly
(`security`).

The CLI's own side effects count too: if it keeps a history, writes an
undo log, or syncs a plaintext cache, the adapter's documentation says so,
and the skill tells the owner.

### 8.3 Notes on common stores

These are the things an adapter author has to check for each store. They are
starting points. Confirm each against the installed version before relying on
it, and record what was confirmed in the adapter.

| Store | Typical tool | What to check |
|---|---|---|
| macOS login keychain | `/usr/bin/security` | Reference. Write through `security -i` on stdin with `-X <hex>`. Name the login keychain (`security login-keychain`) on every call: without one, `add-generic-password` writes to the default keychain, which need not be login, and find, delete and dump search every keychain on the search list. Items created by another binary prompt on every read. Exit status is the low 8 bits of an OSStatus. |
| GNOME Keyring, KWallet (Secret Service) | `secret-tool` or D-Bus | Whether `secret-tool store` reads the secret from stdin. Use an attribute such as `keydrop-name` as the namespace. Locked collections prompt on the desktop. |
| pass | `pass insert -m` | Reads from stdin. Each item becomes a GPG file and, if the store is a git repo, a commit: the value is encrypted, but names and times land in git history. |
| KeePassXC | `keepassxc-cli` | How the database password is supplied without argv. Whether `add`/`edit` read the entry password from stdin. Native fields for credentials. |
| 1Password | `op` | The reference's second adapter. `op item create -` reads a JSON template on stdin; field assignments on argv are not acceptable. A service account's token reaches `op` only as `OP_SERVICE_ACCOUNT_TOKEN` (8.2), and `OP_CONNECT_*` would override it. Pass `--cache=false` so a read-back isn't `op`'s own cache. Titles aren't unique. Native login items. |
| Bitwarden | `bw` | `bw create item` with the encoded item on stdin instead of as an argument. How the session key reaches `bw` (`BW_SESSION` holds the session key and never the value). Native login items. |
| Windows Credential Manager | `CredWriteW` / `CredReadW` | `cmdkey /pass:` puts the value on argv, so use the API. Generic credentials have native username and password fields. |
| HashiCorp Vault, cloud secret managers | API | Request bodies go over TLS to the API, so check the client library doesn't log request bodies at debug level. |
| An env file | plain file | Stores values in plaintext on disk. See Q5 before allowing it. |

## 9. Transport adapters

### 9.1 Interface

```
open(port)              -> url | error(reason)     # route exists before this returns;
                                                   # refuses a port it already routes
identity(request)       -> login | none            # only from what the transport proves
still_ours(port)        -> yes | no | unknown      # unknown counts as no
close(port)             -> confirmed | error(reason)
host_allowlist(port)    -> [host]
ledger                  # routes this implementation created, for sweeping
```

### 9.2 Required properties

A transport adapter MUST:

- **T1.** Make the page reachable only by clients it authenticates.
- **T2.** Provide an identity the client cannot forge. Where identity arrives
  as a header, the transport strips any copy the client sends, and keydrop
  refuses a request carrying more than one, or carrying any other header
  that normalises (lowercase, letters only) to the same name.
- **T3.** Use TLS for any hop that leaves the machine.
- **T4.** Let keydrop confirm on every request that the route is still its
  own and no wider than opened (I9).
- **T5.** Let keydrop confirm that a route is gone after `close`.
- **T6.** Bind the local listener to loopback only, and start accepting
  connections only after the route exists, so there is no window where the
  listener is reachable without the transport's checks in front of it.
  `open` refuses a port the transport already routes, so a new page never
  takes over or shares another route. keydrop picks a different free port
  and tries again, and after a few tries refuses rather than drift onto a
  port that doesn't match.
- **T7.** Not depend on the page token for identity. The token is a second
  factor on top of T1 and T2.

### 9.3 Acceptable transports

- **Tailnet identity header (reference).** `tailscale serve` with HTTPS on a
  port, proxying to `127.0.0.1:<same port>`, identity from
  `Tailscale-User-Login`. Funnel off, checked on every request. Using the same
  port number on both sides matters under userspace networking, where
  tailscaled forwards unclaimed tailnet ports to loopback.
- **Other authenticated reverse proxies.** A proxy that authenticates the
  user and injects a verified identity (for example an identity-aware proxy
  whose signed assertion keydrop verifies itself, or a proxy reachable only
  over a private network that strips and sets the header). keydrop MUST
  verify a signed assertion where one is offered, and treat a bare header
  from a proxy reachable by anyone as unproven.

### 9.4 Not acceptable

- A public URL with no authentication in front of it, including Tailscale
  Funnel, an unauthenticated ngrok or cloudflared quick tunnel, or a port
  opened on a router.
- A listener on `0.0.0.0` or a LAN address, with or without a token.
- A loopback listener with no transport identity in front of it, including
  "localhost only" and an SSH port forward. Local processes can access
  loopback, and under Tailscale userspace networking, unclaimed tailnet
  ports can forward there too. An SSH login proves who opened the tunnel
  and supplies no per-request identity.
- Plain HTTP across any network.
- Any identity the client can set, such as a header passed through by a proxy
  that doesn't strip it, a query parameter or a cookie keydrop issued.
- "The token is the authentication." For clients connecting through the
  transport, the link works only with the owner's verified identity.
- A third-party paste or form service that holds the value, even briefly.

## 10. Conformance

An implementation conforms when it passes every check below on the machine
where it runs, with its chosen vault and transport. The checks are written
black-box, against the command interface (section 6) and HTTP, so they apply
to any language. Most need a fake vault and a stub transport, so that a test
never touches a real store or a real network.

The reference implementation's suites (`tests/keydrop-test`,
`tests/keydrop-home-test`, `tests/keydrop-management-test` and
`tests/keydrop-review-test`) cover most of these checks. They are mixed:
they import `keydrop` and call its functions, and they also run the CLI as a
subprocess and send HTTP requests to pages on loopback. Because of the
imports, another implementation can't run them as they are (Q12). They are
the worked example for each check, listed in the last column.

### 10.1 Test doubles

- **Fake vault.** A store the adapter can be pointed at that records every
  call and its argv, keeps items in a file the test can read, and can be told
  to lie (report success without storing, store a different value).
- **Stub transport.** A stand-in for the transport CLI or API that records
  every call, keeps route state in a file, can be told to stall, fail, drop a
  route, or widen it (Funnel on), and lets the test send requests with the
  identity the real transport would attach.
- **Process watcher.** Something that polls the process table with full
  argv (and environment, where the OS shows it) during a real store.

### 10.2 Checks

| ID | Check | Invariant | Reference test |
|---|---|---|---|
| C-01 | A submitted value never appears in any child's argv (intercept calls) | I5 | `test_store_argv_intercepted` |
| C-02 | A process watcher running during a store (in the reference, through a fake `security`) sees the vault process and never the value | I5 | `test_watch_can_see`, `test_local_flow` |
| C-03 | After a full run, neither value nor token appears in any log, state file or stub log | I5 | `test_local_flow`, `test_nothing_leaked` |
| C-04 | No response body, header or redirect contains a stored value, except a card's network and last four digits in S-STORED (C-39) | I5, I8 | `test_nothing_leaked`, `test_vault_local` |
| C-05 | A vault that reports success but stores nothing, or stores something else, produces S-STORE-FAILED and no "Stored" | I6 | `test_store_verified` |
| C-06 | Missing, wrong, empty, suffixed, doubled and lookalike identity headers all get S-REFUSED and store nothing | I3, T2 | `test_login_units`, `test_pin_on_request`, `test_header_spoofs` |
| C-07 | Nothing starts without a configured owner | I3 | `test_pin_on_request` |
| C-08 | Wrong tokens get S-REFUSED; the limit of bad requests ends the page and closes the route | I4, I7 | `test_units`, `test_lockout` |
| C-09 | A second submit after S-STORED gets no form. The same submission again gets the same reply and is saved once; other values, a GET, a wrong form token or another identity never get that reply; after one submit with other values nothing does; no new request is taken after 2 seconds or past the TTL, and the log keeps the first outcome | I1, I2, 7.2 | `test_local_flow`, `SecondTap` in `keydrop-autofill-test` |
| C-10 | The route is closed and confirmed gone after submit, TTL, lockout, cancel and SIGKILL (by reap) | I2, I7 | `test_local_flow`, `test_expiry`, `test_lockout`, `test_cancel`, `test_sigkill_reaped_local` |
| C-11 | A teardown the transport doesn't confirm is retried and not reported done | I7 | `test_teardown_failure` |
| C-12 | The orphan sweep removes only ledgered routes that still point where keydrop pointed them | I7 | `test_orphan_shape`, `test_orphan_sweep`, `test_sweep_spares_other_state_dirs` |
| C-13 | A route removed, repointed, unreadable or widened mid-session gets S-REFUSED and the page exits | I9 | `test_route_check_pages`, `test_route_check_home`, `test_watchdog` |
| C-14 | Hosts outside the allowlist get S-REFUSED and don't count as strikes | T2, I10 | `test_host_units`, `test_rebinding`, `test_request_host` |
| C-15 | The listener isn't reachable before the route exists, and the local and routed port match where the transport needs it | T6 | `test_same_port`, `test_same_port_units` |
| C-16 | The transport is never asked to expose the page publicly (no Funnel or equivalent in any call) | I11 | `test_nothing_leaked` ("never funnel"), `test_serve_routes` |
| C-17 | There is no mode that skips the transport's identity check | I3, I11 | `test_no_local`, `test_no_http` |
| C-18 | Every response carries the headers in 7.1, and name, note and error are escaped | 7.1 | `test_units`, `test_vault_render_units` |
| C-19 | Every state in 7.2 renders the exact copy and status | 7 | partly, in the suites' body checks |
| C-20 | Names outside `^[a-z0-9._-]{1,64}$` are refused before reaching the vault | 5.6 | `test_units`, `test_vault_render_units` |
| C-21 | TTL parses `s`, `m`, `h`, and refuses zero, over an hour, and junk | I2 | `test_units` |
| C-22 | A disabled type or field is refused at `request` with exit 2 and no route opened | I12 | `test_spec_credential`, `test_field_policy_refuses_with_exit_2_before_transport`, `test_types_disabled_refuses_with_exit_2` |
| C-23 | A credential stores and reads back every requested field, and `get` without `--field` refuses | 5.3 | `test_spec_credential`, `test_typed_local`, `test_cli_schema_and_get` |
| C-24 | Vault page: every POST needs a form token, cross-site Fetch Metadata and foreign Origin are refused, GET changes no item, delete confirms | 7.4 | `test_vault_local`, `test_csrf`, `test_fetch_metadata` |
| C-25 | Vault and home delete reach only the namespace | 8.1 | `test_vault_render_units`, `test_writes` |
| C-26 | Home: a strike needs the owner's identity and exactly one `Sec-Fetch-Site` of `same-origin` or `none`; a failure with it absent, empty or doubled is not a strike; the lockout and the hourly write limit persist across restarts | I10 | `test_strangers_cant_lock`, `test_fetch_metadata`, `test_lockout`, `test_rate_limit`, `test_peer_flood`, `test_flood` |
| C-27 | Home: stop takes the route down and keeps it down until unlock, including mid start-up | I7 | `test_stop`, `test_stop_race`, `test_stop_guards`, `test_stop_flag_ends_loop` |
| C-28 | A port the transport already routes is never reused for a new page: keydrop skips it, and refuses after a bounded number of tries, closing every listener it bound | T6 | `test_same_port_units` |
| C-29 | A plain secret takes a text file in place of a typed value, and an `"input": "file"` field takes only a file: the body cap is checked unread (413), an empty file part is no file, both a value and a file is refused, a file is stored byte for byte and read back exactly, the item limit is checked after the file is read, a field not marked `file` takes no file, and no file name reaches a log, state file or page | I13, 5.1, 7.3 | `test_upload_units`, `test_upload_local`, `test_upload_home`, `keydrop-review-test` |
| C-30 | `run` gives the child exactly the secret's bytes, or a JSON object of exactly the fields asked for; the value is absent from keydrop's stdout and stderr, the child's argv and environment, and every state file | I14, 6.2 | `test_secret_goes_to_stdin_only`, `test_credential_fields_as_one_json_object` |
| C-31 | `run` on a non-secret item without `--field` is refused with exit 2; a missing item, field or command fails with a message and no traceback, and in the first two cases the command never starts | I14, 6.2 | `test_credential_without_field_is_refused`, `test_missing_item_or_field_fails_before_the_child_starts`, `test_command_problems_are_messages_not_tracebacks` |
| C-32 | `run` returns the child's exit status (128 + N for signal N) and passes the child's output through | 6.2 | `test_child_exit_code_and_output_pass_through` |
| C-33 | A child that exits or closes stdin without reading, with a value larger than a pipe buffer, neither hangs `run` nor makes it fail; SIGTERM or SIGHUP sent to keydrop reaches the child | 6.2 | `test_child_that_ignores_stdin`, `test_sigterm_and_sighup_reach_the_child` |
| C-34 | Home: the owner's strike-eligible wrong token or method gets S-BAD-LINK with the strike count, and the locking strike says it locked; strangers, requests without Fetch Metadata and auto-fetch paths still get S-REFUSED | 7.2, I10 | `test_bad_link`, `test_lockout` |
| C-35 | Each autofill type renders exactly its fields with the tokens in 5.7 and no no-save attributes, stores and reads back each field, and is refused until policy names it; other types keep the no-save attributes | 5.7, 7.3 | `keydrop-autofill-test` |
| C-36 | With a second vault set up, a new name goes there, a failed write there reports failure and leaves nothing in the first vault, and the access token is in no argv, log or state file, and `get` and `run` refuse its item, whatever prefix or item name the environment sets | I5, I6, 8.2 | `keydrop-autofill-test` |
| C-37 | With a second vault set up:<br>- A create there that takes effect but times out, fails or is cancelled (a page, or `put` ended by SIGTERM, SIGHUP or SIGINT) leaves no second item, or the error says one may be there. For a cancelled page the log says it, in fixed words.<br>- A page cancelled once the value is saved, even by two different signals, still records the item, its note and that it was stored.<br>- A replace whose old item may be left is reported and logged as stored, not as a failure. Once the old one's delete has been asked for, it never deletes a verified new item, whatever that delete reports, and the item's recorded type is the new one's.<br>- A page cancelled during a delete logs what became of the item.<br>- A delete is checked, whether it failed or reported success. If the item is gone, it is logged as deleted and its records are cleared. If that can't be told, as with an empty or unreadable answer, it is logged as not confirmed.<br>- One list entry that can't be read doesn't stop the delete of another item. The page and log then say that entry is there, and the records are kept.<br>- An entry with a blank title, with neither keydrop's tag nor one nested under it, or with a write tag but not keydrop's counts as one that can't be read.<br>- A delete that was never sent says nothing was deleted.<br>- A confirmed delete takes only the items, and from the vault, that its screen showed. If either changed, it says nothing was deleted.<br>- A replace writes to the vault the item was found in, even if a later lookup doesn't find it there. If that vault's next list leaves the item out, nothing is replaced.<br>- A request or `put` replaces only the revision it checked, in either vault. An old item in the second vault that changes after the new one is made, but before its delete, is kept, and the new one is taken back or the error says a copy may be there. One that can't be checked then isn't deleted.<br>- A failed save deletes only an item that shows that save's own tag, even if `op` gave another item's ID. If no answer shows the tag, the error says a copy may be there, and gives its name.<br>- In a save or a delete, an item counts as gone only if a later list lacks it and a read of its ID fails too, whatever `op` reported. One out-of-date list isn't proof. If no delete was sent, a second list and read have to agree. Otherwise the error says it may still be there.<br>- If an old item changes after its delete was asked for, the error doesn't say it was kept.<br>- An answer that can't be decoded, nests too deeply, or has an ID, tags, label or value of the wrong type is a failure with a page and a log line, and the first vault's items still show. So is an answer from the first vault's tool that can't be decoded, and the vault page still opens.<br>- An add replaces no item in either vault when a lookup fails.<br>- An empty answer before a save leads to no second item with that name and replaces nothing. The first save into an empty vault works whether its list is `[]` or empty.<br>- A save or delete that worked but whose records couldn't be written is reported and logged as that, not as a failure.<br>- Clearing several items with one name never leaves only an older one.<br>- An outage there neither hides nor blocks deleting the first vault's items. | I6, 8.1 | `keydrop-autofill-test` |
| C-38 | With a second vault named but its access token missing, `request` and the form say before anything is saved that it will go to the first vault, a save that goes there says so, and the vault page says the second one's items are missing; a failed read in the first vault never returns the second one's value for that name; an item in the second vault with two filled-in fields of one name is an error, not a guess; no error quotes a field name from there that doesn't match the field id pattern | I6, 8.1 | `keydrop-autofill-test` |
| C-39 | A card's `network` is right at both ends of every range in 5.7, is `Other` outside them without refusing the card, sets the length of `csc`, reads back from every vault, is refused when a form sends it, and a stored one that isn't a name in 5.7 is refused without being quoted, also when the item's type record is missing; the network and last four digits are in the reply to the submit that stored the card and in no header, title, log, state file, `list`, later page or vault page | I5, I8, 5.7 | `keydrop-autofill-test` |
| C-40 | Each autofill form submits and stores without its script; every spelling in 5.7 is stored in its one form and other countries' values as typed; a refused submit has every error beside its field and no typed value. The script stops nothing the server would take. The script's bytes are the same for every request and match the policy's hash, every other page has no script and the plain policy, and typed, pasted, edited and autofilled input all end up formatted with the cursor in place. The script gives the end time in the phone's own zone, also where the UTC date is already the next day; without it, every page gives the time with its zone | 5.7, 7.1, 7.3 | `keydrop-autofill-test` |
| C-41 | In a vault where a write replaces the old value at once (the keychain), a save whose list fails before the write changes nothing and says so. One that fails after the write has started, whether at the write's own answer or in the read-back, says the new value may have been saved and to check the item, unless the old value is read back unchanged | I6, 8.1 | `keydrop-autofill-test` |

### 10.3 Manual round trip

The doubles copy today's output formats of the real tools. After installing
an implementation, and after any upgrade of the OS, the vault tool or the
transport, the owner does one real round trip with a throwaway name: request,
submit a short string with no leading or trailing spaces, confirm `get`
returns it (compared in a script, never printed). Confirm a cleanup method
before submitting. After every attempted submission, check for the fresh
test item and delete it if present, even if submission or verification
failed. Use the implementation's deletion method (a vault page or the
vault's own tool). Verify removal and report any cleanup failure. For a
credential, one round trip per enabled optional field,
reading each field back with `get --field`.

### 10.4 Reporting

A conformance report lists the implementation, its vault and transport
adapters with versions, the OS, every check ID with pass, fail or not
applicable (with the reason), and the date of the last manual round trip.
C-24 applies to the vault page. C-25 applies to any offered delete surface.
C-26, C-27 and C-34 apply to home. C-30 through C-33 apply when `run` is
offered. C-36, C-37 and C-38 apply when there is a second
vault. C-39 applies when the `card` type is offered, and C-40 when any
autofill type is.

## 11. Extending keydrop

Three things can be added: an item type, a vault adapter, a transport
adapter. None of them may change an invariant. If an extension needs an
invariant to bend, it doesn't fit keydrop.

### 11.1 A new item type

A type is a name and an ordered list of fields (5.1).

Requirements:

- At least one field of kind `secret`.
- Every field declares its kind. When in doubt, a field is `secret`.
- Labels are short nouns in sentence case, with `(optional)` appended for
  optional fields. The page layout follows 7.3 without new elements.
- `get` addresses fields with `--field`, and refuses without it when the type
  has more than one field.
- Policy can turn it off, and it is off by default.
- The storage envelope in 5.4 covers it, so no adapter needs changes unless it
  maps the type natively.
- It ships with C-19, C-22 and C-23 equivalents for the new type.

Things to watch:

- Multi-line values (certificates, SSH keys) come in as a file (I13); mark
  the field `"input": "file"`, and the file is its only input. Typing one would need a
  `<textarea>`, which is a new input element, so it needs the same no-save
  attributes and a spec change, in that order.
- File uploads put a multipart parser in front of every value, which is where
  request-handling bugs live. Any change to the parser or the body caps is a
  transport-facing change; get it reviewed as one.
- Every extra field is more for the owner to fill in on a phone. Prefer
  separate items over a type with many optional fields.

### 11.2 A new vault adapter

Requirements:

- Implements 8.1, and gets values to the store by one of the routes in 8.2.
- Accepts exactly the name set in 5.6 and confines itself to one namespace.
- Passes C-01 to C-05, C-20, C-23 and C-25 against a fake of the store, plus a
  manual round trip against the real one.
- Documents every side effect of the store's tool (history, sync, caches,
  git commits) and how the store is unlocked.

Things to watch:

- **Exit codes.** Several CLIs report success on a no-op update. That is why
  I6 reads back.
- **Prompts.** A store that pops an unlock dialog for every read is a store
  the owner will learn to click through. Say so in the adapter's notes.
- **Output formats.** CLIs change their output between versions. Parse
  defensively, fail closed, and pin the format in the fake.
- **Error messages.** Some tools echo their input on failure. Never pass a
  tool's stderr through to the page or a log without checking it can't hold
  a value.
- **Who else can read the item.** An item the vault shares with a team, or
  syncs to a cloud account, goes further than the machine. That may be
  exactly what the owner wants, but the adapter says so.

### 11.3 A new transport adapter

Requirements:

- Implements 9.1 and meets T1 to T7.
- Belongs to a class in 9.3, or makes the case for a new class in its pull
  request. Nothing in 9.4 is accepted.
- Passes C-06 to C-17 and C-28 against a stub of the transport, plus a
  manual round trip.

Things to watch:

- **What the proxy forwards when it isn't looking.** tailscaled under
  userspace networking forwards unclaimed ports to loopback.
  Every transport needs the same question asked: what reaches the listener
  when the route is missing?
- **Header handling.** Find out whether the proxy strips client copies of its
  identity header, and how it treats `_` versus `-` in header names.
- **Teardown.** A route the transport can't confirm gone is still open.
- **Hidden widening.** Anything that can make a private route public (a
  Funnel-style toggle, a share link, a "make public" setting) is checked on
  every request.

## 12. The reference implementation against this spec

The reference differs from the spec in the following ways.

- **Item types.** The reference has typed items. `secret` and `credential`
  follow 5.2 and 5.3, with `request --type`, `--fields` and `--schema`, `get
  --field`, `list --long`, `policy.json` (5.5) and `items.json` (field
  definitions and rotate-by dates, never values), plus the templates and
  custom fields in section 6. Form inputs are named `f_<id>`, not `<id>` as
  in 7.3. The vault's add and rotate forms carry the schema in a hidden
  `schema` field that the server re-validates; the request page carries none
  and refuses one.
- **Autofill types.** They are stored with the envelope type `credential`, and
  `list --long` shows them as `credential`. Their definition in `items.json`
  says which type they are. The vault and home pages don't offer them in the
  add menu, but rotating one shows its autofill form.
- **Two vaults.** The pages and commands reach both vaults through `STORE`.
  With `op_vault` set and its token stored, a new name goes to 1Password;
  otherwise, and for a name already in the keychain, the keychain is used. With
  `op_vault` set and the token missing, the page or `put` that saves a new name
  says it went to the keychain. A
  name in both is read from the keychain, and a failed read there is an error. `KeychainVault` and `OpVault` each
  have the 8.1 methods plus `fits()`, and the rest of this entry describes the
  keychain. `OpVault` verifies its own writes too. It lists only items tagged
  `keydrop`, replaces by creating, verifying and then deleting the old item
  (so `created` starts again), and refuses to read or replace a name that has
  two items; the delete screen clears them all, oldest first by `created_at`,
  and stops at a failure. Two non-empty fields with one label are an error. Each item carries a random
  `keydrop/write-` tag, by which a failed or cut off create is found and taken
  back. Only an item that a list or a get shows with that tag is deleted, never
  one known just by the ID `op` gave, nor the item being replaced. `op`'s exit
  status can't tell a refusal from a lost answer, so unless that item is found
  and deleted the error says `1Password may still have saved an unchecked copy of
  <name>. Look in 1Password for an item named <name> before trying again.` A
  verified new item is never deleted once `op` has been asked to delete the old
  one, so a replace whose delete isn't confirmed can leave both. The request page then says `Stored, but the old
  copy may still be there. Tell whoever sent you the link.`, the vault page and
  `put` say `<name> was stored, but 1Password didn't confirm deleting the old
  one`, and the log says `stored, but the old copy may remain`. The pages answer
  500 and `put` exits 1. SIGTERM, SIGHUP and SIGINT are let
  in only while `op` looks up, creates or reads the item, and otherwise wait
  until the value's records are written, which for a page include its note and
  its `stored` log line. Only the first of them acts. A page's delete holds them
  all the way through, to its log line. A cancelled page that may have left an unchecked copy logs
  `cancelled, a copy may remain`, and the vault and home pages log it under the
  item's name too. One whose save failed some other way logs `cancelled, the
  save failed or couldn't be checked`. SIGKILL can't be held off, so it can
  leave two items under one name, or a saved item with its old records. Its
  `max_bytes` (16 KB) is keydrop's own cap, not a measured 1Password limit. A
  page shows the smaller of the two vaults' limits. Some vault page errors say
  "keychain" when 1Password was the one that failed. It has been tested only
  against the fake in `tests/fakes.py`.
- **Vault adapter.** The keychain is a `KeychainVault` with the 8.1 methods
  plus `fits()`;
  `store` takes and `get` returns the encoded string, not `{type, fields}`,
  and `store` itself reads the item back, compares digests and checks the
  type label, where 8.1 leaves that to keydrop. `list` maps names to
  `{created, updated, type}`. The reference calls Tailscale directly.
- **Page shell and copy.** Every page, the request and message pages
  included, uses the reference's own shell, and bare responses are
  `text/plain`. The request form labels a plain secret `Secret value`, adds
  a `SECRET REQUEST` heading for a plain secret, `CARD REQUEST`, `ADDRESS REQUEST`
  or `LOGIN REQUEST` for an autofill type, or `CREDENTIAL REQUEST` for other
  typed fields, and puts the deadline after the form.
  Per-field size errors read `{Label} is too long.` or `Value is too long.`
  The vault and home pages are a key-management view (search, rotation
  dates, activity), and their copy doesn't match the 7.4 table: the
  empty list reads `No matching keys. Add your first credential below.`, the
  add section is `Add a credential`, and items have `Rotate` and `Delete…`
  actions. The template menu always lists `Single secret`, even when policy
  turns `secret` off; choosing it is refused.
- **Forms.** One-shot forms also accept and ignore the shared `action`,
  `name`, `note` and `rotate_by` fields.
- **Strikes and limits.** On one-shot pages, failures that 7.2 doesn't
  count as strikes still count toward the request cap. Home answers
  cross-site and same-site Fetch Metadata with S-REFUSED before reading the
  form, not S-STALE, and answers a bad form token with S-REFUSED when the
  request isn't strike-eligible under I10. Only home's form tokens age: it
  also treats a well-formed token from before the process started as aged
  out. One-shot and vault pages use one fixed form token per page, so they
  never answer the aged-out case. Home's per-minute request limit is in memory and
  resets on restart.
- **Route start.** It starts listening once `tailscale serve` exits 0,
  without reading the route back first (3, step 2; 9.1 `open`). The route
  is checked on every request. For ephemeral ports, selection skips ports
  in a snapshot of Serve status. Unreadable status is treated as an empty
  set, and startup does not recheck occupancy under the Serve lock before
  opening the route (T6, C-28).
- **Home CLI copy.** The replacement-link warning says each visit to the
  old link counts. Only strike-eligible requests count, subject to the
  auto-fetch exceptions in §7.2.
- **Deadlines and teardown.** The read deadline bounds reading a request; a
  store that holds the lock can finish after the link ends. The one-shot
  page rechecks the TTL after taking the lock, before checking the target's
  revision. Vault add, rotate and delete can reach the mutation after TTL
  once they hold the lock. A teardown that isn't confirmed keeps its record
  and is retried on reap. A page's own teardown matches the route's shape
  and HTTP or HTTPS mode without consulting the ledger.
- **Home stop.** The Stop button writes the stop flag, then answers, before
  teardown. If the flag can't be written, the page answers 500, says so and still
  ends; `home --stop` still ends the process and tries to remove the route, then
  says the stop wasn't saved and exits 1. The flag can't be written without
  the home-state lock (`home.lock`). If the state folder's permissions can't be
  set, `home --stop` still tries to save the flag and remove the route. It and a
  page's own teardown go ahead without the route lock if that can't be taken. The serving
  process checks route removal but exits 0 even when it cannot confirm it.
  `home --stop` also checks the route directly. It removes a route to the
  home backend on the same port in the mode recorded in `home.json`
  (HTTPS by default), even when it has no ledger entry. This can remove
  a route that keydrop did not create, contrary to I7. If any route remains
  on that port or serve status cannot be read, it exits 1.
- **Home Fetch Metadata.** The first header controls the early cross-site
  and same-site refusal, even when another value follows. To count a strike,
  the strike check requires exactly one eligible header (I10).
- **Names.** The parsers for `request` and `put` treat an argument beginning
  with a hyphen as a flag even though 5.6 permits such names.
- **Plain HTTP.** `request --http` and `vault --http` serve over `tailscale
  serve --http` inside the tailnet, which T3 and 9.4 rule out. The
  owner-identity check still applies. Home has no `--http`.
- **States.** It answers S-EXPIRED only to a request in flight when the link
  ends, and S-USED only while it waits for a second tap (7.2). It has no
  S-CANCELLED screen. After that wait a page is S-GONE. Until then `status` lists
  the name, and another `request` or `put` for it is refused as pending. A request whose target revision changed returns 409 with
  `The item changed. Ask for a new link.`, outside the §7.2 state table.
- **Copy.** The vault confirm text says "keychain" (`It goes from the keychain
  for good.`, `Couldn't read the keychain.`). For an item in 1Password it says
  that Recently Deleted keeps it for 30 days. The spec says "vault" so the copy
  is the same everywhere. The home stop message says "on the Mac".
- **Uploads.** File inputs are named `file` on the `secret` request form and
  `file_<id>` for typed fields, not `{id}.file` as in 7.3. A `secret`
  request's typed value is trimmed and a file is not. S-TOO-BIG (413) is a
  message page.
- **Size limit.** The keychain adapter refuses an item whose `security -i`
  line would reach 4096 characters (5.4), before anything is written.
  `max_bytes` is the worst case over names, and the limit a page shows is
  the smaller of the field's maximum and `max_bytes`, before encoding and
  the other fields, so a file at that limit can still be refused.
- **`run`.** It writes no log or audit line for a `run`, as it writes none
  for a `get`. `get` without `--field` on a credential exits 1, where `run`
  without `--field` exits 2 as 6.2 says. A vault it can't read (no login
  keychain found, or `dump-keychain` failing while it looks up the item's
  type) exits 1, not 3, with one `keydrop: ` line
  (`Couldn't find the login keychain.` or `Couldn't read the keychain.`). A
  failed read of the item itself reports `no key named <name>`, or with
  1Password set up `Couldn't read <name> from the keychain.` A `security`
  call that times out after the login keychain is found ends `run` with a
  Python traceback and exit 1. An empty command string (`-- ""`) is not
  refused at parsing; it exits 126.
- **Exit codes.** Refusals for a bad type or fields, a disabled type or
  field, and a bad name on `request` and `put` exit 2, as do `put`'s
  refusals for its flags (including `--url` without `--username`), an
  existing name, a pending request and size. A field value the form would
  reject, such as an invalid `--url` website or an empty username, exits 1.
  Apart from `run`, which follows 6.2 except as noted above, everything else that fails exits 1,
  including these refusals that section 6 puts at 2: an invalid or unparseable `--ttl` on `request` and `vault`, a
  bad name on `get` (the 1Password token's name is refused with 2), a `--note` over 200 characters, a missing name on
  `request`, and an empty `put --stdin`; and vault and transport failures
  that section 6 puts at 3. Ctrl-C at `put --stdin`'s prompt exits 130, and a
  `put` that SIGTERM, SIGHUP or SIGINT stops later exits 128 + N.
  Running with no command prints usage and exits 2 before config validation.
  Usage errors also split: an unknown command prints one line and exits 2,
  bad `get`, `list`, `status`, `cancel` or `config` arguments print the usage and exit
  2, bad `run` arguments print a one-line error and exit 2, and bad
  `request`, `vault` and `home` arguments print a one-line error and exit 1.
- **`put` provenance.** The reference binds replacement permission to the
  current write revision reported by the vault. It records that revision
  with `origin: put` in `items.json`. If the current revision is missing or
  differs from the recorded revision, `put` refuses even with `--replace`.
  Its store lock is shared across state directories for the same vault
  namespace. Provenance is in an unauthenticated 0600 file owned by the
  same user. Non-`put` writes clear it before changing the vault.
- **Deletes that fail.** When a delete fails or times out, the reference asks the
  same vault whether the item is still there: 1Password up to three times over
  three seconds, as a delete can land late, plus however long `op` takes to
  answer. From 1Password, an item or an unreadable
  entry with that name means it's still there. A JSON list with neither means gone
  if every entry can be read and `op` also exits with an error when asked for
  the ID of each item it was told to delete; `[]` is such a list. If `op` still finds
  one of those IDs, the item is still there, and a timeout or an unreadable answer
  leaves it unconfirmed. An entry can't be read if its
  ID, title or tags are missing or of the wrong type, its title is blank, it has
  neither the tag `keydrop` nor one nested under it, or it has a `keydrop/write-` tag without
  `keydrop`. A blank
  answer, or an unreadable entry that wasn't there before the delete, leaves it
  unconfirmed. If the only unreadable entries were there before the delete and
  haven't changed, one may be another item with that name. The page then answers
  500 with `Deleted the <name> keydrop could read.
  1Password also has an entry keydrop can't read, which may be another <name>:
  check there.`, the log says `deleted, but 1Password has an entry keydrop can't
  read`, and the records are kept. A delete
  that reports success is checked the same way. When several copies are being cleared
  and one delete fails before the last has been asked for, no check is made: the page
  says some may be gone and others left, and the log says `delete failed`.
  A delete that stops before
  anything is sent says `nothing was deleted` and logs `delete failed`. That
  includes one whose item changed after the last check: the delete compares the
  vault and revision the screen showed with a list of its own, and answers 409
  with `<name> changed after that delete screen was shown, so nothing was deleted.
  Choose Delete again.`, or says that the keychain has the name too. A change
  made outside keydrop between that list and the delete itself isn't seen. A name in
  both vaults goes from the keychain only; if 1Password then can't say whether it
  has one, the page says it couldn't be checked. After a delete from 1Password the
  page says `Deleted <name> from 1Password.` and what is known, if the keychain
  turns out to have the name or can't be checked.
  Gone counts as deleted, and the item's records are cleared. Still there says `Couldn't delete <name>.` and logs `delete failed`.
  If the vault can't say, the page says `<vault> didn't confirm deleting <name>,
  so it may or may not be there.`, the log says `delete not confirmed`, and the
  records are kept. The page answers 500 to a delete that failed or wasn't
  confirmed.
- **Saves after a blank list.** The reference takes either `[]` or a blank list as
  a vault that may be empty. If the list before a save is blank, it creates the
  item, then lists again, up to three times over three seconds, until the list
  shows it. If another item has that name, or no list shows the new one, the save
  fails. The reference then tries to delete the new item, and the error says
  a copy may be there if it can't confirm that it's gone. An item that
  turns up after the caller found the name free is never replaced, in either
  vault: in the keychain, such a write leaves out `-U`, so `security` refuses it.
- **Replaces.** A save is told which vault the item was found in, and for
  `request` and `put --replace` the revision that was checked. Each vault lists
  its items just before it writes. If that list leaves the item out, or is blank, the
  save stops with `<name> was found in <vault>, but its list doesn't show it now.
  Nothing was replaced. Try again.` If it shows another revision, the save stops with
  `<name> changed while keydrop was saving it. Nothing was replaced.` In
  1Password, each time before the reference asks `op` to delete the old item, it gets
  that item by ID and compares its version with the one listed before the
  create. If it changed before any delete was asked for, the new item is taken back and
  the error is the same, plus the warning about a copy if that can't be
  confirmed. If it changed after a delete was asked for, the new item stays, and the
  error says that delete may still go through and to check whether both are
  there. If the get gives no readable answer, the old item isn't deleted, and
  the save ends as stored with an old copy that may remain. It counts as gone
  without a delete only if `op` exits with an error for its ID and a list lacks it,
  twice, a second apart.
  An item listed with no version isn't replaced. A change made outside keydrop
  between the last check and the delete, or the keychain write, isn't seen. A
  rotate on the vault page hands over no revision, so only a change after the
  save's own first list is noticed, and only in 1Password.
- **Keychain saves.** `security -U` overwrites the old value for good, and the
  read-back needs `dump-keychain`. So the reference lists the keychain first, and if
  that fails it stops with `The keychain couldn't be listed, so nothing was
  changed.` After the write has started, only the refusal of a duplicate means
  that nothing was saved. After any other failure, or an answer that can't be
  decoded, the reference reads the item again. If the list entry is the same as before and the
  value isn't the new one, the error ends with `The old value of <name> is still
  there.` Otherwise it ends with `The new value of <name> may have been saved. Check
  <name> before trying again.` That is also what a failed add says, as it has no
  old value to find. All of these are logged as `failed`.
- **Deletes during a save.** After `op` is asked to delete the old item of a
  replace, or a new item that is being taken back, the item counts as gone only
  once a list that isn't blank lacks its ID and has no entry without a readable ID
  that wasn't there before the save, and `op` then exits with an error when asked for
  that ID; a timeout or an unreadable answer doesn't count. If no list ever showed the
  new item, the delete must also have reported success. If `op` couldn't be run for the
  delete, a second list and get have to agree. Otherwise the error says a copy may be
  there.
- **Getting a deleted item.** Whether a real `op item get` by ID fails for an item in
  Recently Deleted is unchecked. If it doesn't, no 1Password delete is confirmed: the
  page says `Couldn't delete <name>.`, and a replace says both may be there.
- **Letter case of the tag.** The reference compares tags exactly, so an entry
  tagged `Keydrop` but not `keydrop` can't be read under the rule above. Whether
  `op item list --tags` ignores letter case, and so lists such an item, is
  unchecked. If it does, one such item makes every 1Password delete end with
  the message about an entry keydrop can't read, until its tag is changed.
- **Answers that can't be read.** Output from `op` that isn't UTF-8 is a failed
  call, whatever its exit status. So is JSON the reference has to read that has the
  wrong shape or nests more than 50 deep, such as an item whose ID, tags, label or
  value has the wrong type, or whose ID isn't the one asked for. Tags, a label or
  a value may be left out. A blank list is handled as above, and
  what a delete prints isn't used. Output from `security` that isn't UTF-8 is a failed
  call too. If the failed call was the delete itself, the keychain is asked whether the
  item is gone, as above. If it came during a save, see **Keychain saves**. A vault page
  that can't list 1Password shows the keychain's items
  and logs `1Password couldn't be listed`, once until a list works again. One that
  can't list the keychain opens with no items and `Couldn't read the keychain.`, and logs
  `the keychain couldn't be listed` in the same way. An add,
  rotate or delete refused because a vault couldn't be read is logged
  as `<action> failed`.
- **Cancel.** `cancel` waits up to three seconds for the page to close, then says
  on stderr if it is still finishing a change, or if its route isn't confirmed
  gone. It exits 0 either way. A page's process ID counts as live only if its
  command names keydrop, whoever owns it. `cancel` and `home --stop` skip a page they
  can't signal and go on to the next. For a record whose process
  is gone, the reference tries to take down the route, and keeps the record to try
  again if it can't confirm that.
- **Records that can't be written.** If the value is saved and its type, note,
  dates or `stored` log line then can't be written, the request page says
  `Stored. Its note or type may be wrong. Tell whoever sent you the link.`, with the
  card's network and last four digits after `Stored.` for a card, the vault
  page and `put` say `<name> was saved, but its records weren't.` with what to
  do, and the log says `stored, but its records weren't`, with `, and a copy may
  remain` if the old 1Password item may be there too. The pages answer 500 and
  `put` exits 1. A delete says and logs `deleted, but its records weren't` in
  the same way. A full disk can lose the log line as well; a page that can't
  write its last line still tries to remove its route. A page's record in `pending/` is
  replaced whole, so one that can't be rewritten keeps its old contents, and a
  reap goes on to the next page after a write that fails.
- **`put` audit.** If it can't find
  the login keychain, the size check fails first, so `put` reports the item
  as too long for the keychain, exits 2 and writes no audit line. A `put` that a
  signal stops before the value is saved writes `put cancelled`.
- **`list`.** The default is names only, one per line. `list --long` adds
  the type and timestamps.
- **`--ttl`.** The reference also accepts bare seconds, with a range of
  1 through 3,600 seconds.
- **`config`.** It prints the config keys in effect, not the policy or the
  adapters section 6 asks for. `op_vault` shows whether 1Password is named, not
  whether its token is stored; the policy is `policy.json` in the state directory.
- **Tests.** The suites mix imports of reference code, subprocess CLI
  calls and loopback HTTP. The imports tie them to this implementation
  (10, intro).

## 13. Open questions

These are decisions for the project owner. The spec marks where each one
applies.

- **Q2. Are credentials on by default?** The spec makes `secret` the only
  default type. Some harnesses will want credentials on out of the box.
- **Q3. Do TOTP seeds belong in the same item as the password?** Keeping them
  together means one stolen item gives both factors. Splitting them means two
  requests.
- **Q5. Can an env file be a vault?** It keeps values in plaintext on disk.
  The invariants don't currently forbid plaintext at rest, only plaintext in
  argv, logs and responses. Either the spec adds an at-rest invariant, or it
  allows env files with explicit policy and `0600` permissions.
- **Q9. Should a long-lived surface show tombstones?** A home page that is up
  anyway could show S-USED or S-EXPIRED for recent one-shot tokens (stored as
  hashes) to the owner. That would replace most S-GONE cases with a clear
  message, at the cost of more state.
- **Q10. CLIs that only take values on argv or a file path.** If a popular
  vault has no stdin, file-descriptor or API route, the spec rules it out.
  Temporary files are excluded because a value on disk survives a crash or
  SIGKILL. Allowing them would mean a `"tempfile"`
  `write_channel` in 8.1, temp files added to I5's list, and an adapter that
  unlinks in a `finally` and reaps strays on its next start. `/dev/fd/N`
  paths (a pipe passed as a file name) are already route 2 where the CLI
  accepts them.
- **Q11. TTL bounds.** The reference uses 15 minutes by default and an hour
  at most. Slow channels (email) may need longer.
- **Q12. How is conformance proven for other languages?** Either the
  reference suites get a black-box mode (run a command, talk HTTP to a port),
  or each implementation ports the checks and publishes a report per 10.4.

## 14. Contributing

New item types, adapters, use cases and criticism of this spec are all
welcome. `CONTRIBUTING.md` has the steps and says how contributions are
reviewed.
