# KEY-37: user experience of the card, address and login request pages

The three pages save, read back and refuse bad input as documented, and no dummy value leaked. There are 13 new findings: 5 medium, 8 low. The ones most likely to cost a person their work or mislead them are that a second tap on **Store** hides the saved screen, one wrong field empties the whole form, and errors don't say what to fix.

Reviewed commit: `0e200c0ee9cf8f294b19838e9fb72d6f1bd928cb` (the KEY-33 branch head, fetched from `key-33.bundle` as `key-33-review`). Every `keydrop`, `README.md`, `SPEC.md` and `SKILL.md` line number below is at that commit. `SKILL.md` is `skills/keydrop-setup/SKILL.md`.

## Isolation, written before any keydrop command was run

- The reviewed code is a `git archive` of that commit in a scratch directory. The clone's own files aren't run.
- `HOME`, `TMPDIR`, `KEYDROP_STATE_DIR` and `KEYDROP_CONFIG` all point into scratch directories. The config file named doesn't exist.
- `KEYDROP_SECURITY` is the fake from the branch's `tests/fakes.py`, which keeps its items in a JSON file. The real login keychain isn't read or written.
- `KEYDROP_OP` is the fake `op` from the same file, set by full path, because a real `op` is installed on this Mac. `OP_*` variables are removed. The only token is the fixture `ops_fake-token`.
- `KEYDROP_TAILSCALE` names a file that doesn't exist, and the route check is given a made-up route.
- Values are dummies, and card numbers are ones the networks and payment processors publish for testing.

One correction: the fake `op` was set by replacing keydrop's lookup of the program (`find_op`), as the branch's own tests do, not through `KEYDROP_OP`. The real `op` was never called.

## How it was run

`key-37-repro.py`, which isn't in this repository, printed every result quoted here. It sends real HTTP requests to the real page handlers over a socket pair, because this sandbox refuses to open a port. CLI results come from calling keydrop's `main()` in the same process, so "exit" means the code `main()` returned. For the `request` in finding 4, the tailnet lookup and the page launch were stubbed, so it shows only what the command prints.

## Request kinds and fields

README:381-383 and the table at SPEC 5.7 (SPEC:403-418) agree with each other and with the pages.

| Kind | Required | Optional | Added by keydrop |
|---|---|---|---|
| `card` | `name`, `number`, `exp`, `csc` | none | `network` |
| `address` | `name`, `line1`, `city`, `postal_code`, `country` | `line2`, `state`, `tel`, `email` | none |
| `login` | `username`, `password` | none | none |

Each kind is off until `policy.json` names it, and each needs HTTPS.

## Results

### Pages

| Case | card | address | login |
|---|---|---|---|
| Success | 200 `Stored. Visa ending in 4242.` / `You can close this.` | 200 `Stored. You can close this.` | the same as address |
| Required field blank or spaces | 400 `Nothing was entered for Card number.` | 400 `Nothing was entered for Postal code.` | 400 `Nothing was entered for Password.` |
| Malformed | 400 `Card number doesn't look right.` (also Expiry, Security code) | 400 `Phone doesn't look right.` (also Email, Address line 1) | no format checks |
| Field over its limit | not tried | 400 `Country is too long.` | not tried |
| Submit again, page still up | 409 `The item changed. Ask for a new link.` | the same | the same |
| Second tap, real serving loop | closed with no answer (finding 1) | the same | the same |
| Reload after the page ended | nothing is listening | the same | the same |
| Link expires while a submit waits | 410 `This link has expired. Ask for a new one.`, nothing saved | the same | the same |

- After a 400 the link still works. A corrected address saved from the same page.
- `378282246310005` with a 4-digit code saved as `American Express ending in 0005`. `6304000000000000` saved as `Card ending in 0000`.
- A card form that also sends `network` gets 400 `That didn't look like the form.`
- The real loop stops after the first saved submit, so a person shouldn't meet the 409. The test kept the handler up to see it.

### Commands

| Command | Exit | Output |
|---|---|---|
| `get <name> --field <each field>` | 0 | the value, with `exp` as `04/2027` and the number as digits |
| `get <name>` with no field | 1 | `keydrop: Credentials require get <name> --field <name>.` |
| `get ok-card --field nosuch` | 1 | `keydrop: Field is absent: ok-card has name, number, exp, csc, network.` |
| `get` after an expired link | 1 | `keydrop: no key named late-card` |
| `list --long` | 0 | type `credential` for all three kinds |
| `request x --type card` (also address, login) with the type off | 2 | `keydrop: card requests are turned off on this machine` |
| `request x --type card --http` | 2 | `keydrop: a card request is HTTPS only: phones don't autofill a page served over --http` |
| `request x --type login --fields url` | 2 | `keydrop: --fields a,b goes with --type credential` |
| `request x --type cards` | 2 | `keydrop: unknown type 'cards' (secret, card, address, login, ...)` |

### When the save fails

| What went wrong | Page | CLI afterwards | Would a person know whether it was saved? |
|---|---|---|---|
| Keychain write fails (all kinds) | 500 `Couldn't store it. Tell whoever sent you the link.` | not checked | They'd think not. That is the likely answer, but README:227-229 says a write can land and its check fail. |
| `op` create fails (all kinds) | the same, then `op item create exited 1. 1Password may still have saved an unchecked copy of opf-card: look for it on the vault page before trying again.` | exit 1, `no key named opf-card` | They're told it isn't certain, and where to look. |
| 1Password saves the wrong value or loses the answer, and keydrop takes it back (card) | 500 `Couldn't store it. Tell whoever sent you the link.` | exit 1, `no key named opf-card` | Yes, correctly. |
| 1Password saves the wrong value and won't delete it (card) | the same, plus the `unchecked copy` text | `get` exits 0 and prints the wrong value | They're told to look, but the vault page can't show that the value is wrong. |
| 1Password stops answering, or `op` can't be found, after the page opens (card) | 500 `Couldn't store it. Tell whoever sent you the link.` | exit 1, `op item list exited 1` | Yes. Nothing was sent. |
| Old item can't be deleted after a replace (card) | `Couldn't store it.`, then `1Password saved the new op-card` | not checked | No. The two sentences disagree. See KEY-36 below. |
| Token missing (all kinds) | 200 `Stored...`, and it says the keychain was used instead | `get` works; `list` exits 0 with a warning | Yes, but only after saving (finding 4). |
| Token present but refused by `op` | not reached | `request` exits 1, `op item list exited 1` | No page opens. |
| Value saved, its records not (card) | 500 `Stored, but its records weren't. Tell whoever sent you the link.` plus a sentence | `get` works | Yes, but not which card (finding 12). |

The person asking sees none of this. `request` has already returned, `status` says `no pending requests`, and `keydrop.log` says `stored` or `store-failed`.

### KEY-36 overlap

The "old item can't be deleted" row is KEY-36's subject: the heading says the save failed and the next sentence says it worked. It affects cards too, and the card's network and last four digits aren't shown. It isn't counted as a finding here.

## Wording against README and SPEC

These match: the card, login and saved-screen sentences (SPEC:443, SPEC:451, SPEC:674), the field labels and autocomplete tokens, `Nothing was entered for {Label}.`, `{Label} doesn't look right.`, and the expired-link text. These don't:

| # | Docs | What keydrop does |
|---|---|---|
| M1 | SPEC:1232 says the heading is `CREDENTIAL REQUEST` for typed fields | `CARD REQUEST`, `ADDRESS REQUEST` or `LOGIN REQUEST` (`keydrop`:2405) |
| M2 | README:393 and SPEC:421 give "can't be in the past" as the only date limit on an expiry | one more than 30 years ahead is refused too (`keydrop`:634) |
| M3 | README:393-394 and SPEC 5.7 list no check on `tel` or `email` | a phone needs at least 5 digits (`keydrop`:656), and an email needs an `@` with text on both sides |
| M4 | README:416-417 says a vault page opened with `--http` won't "rotate or add one", which implies an HTTPS vault page can add one | no vault page offers these kinds in its add menu (SPEC:1192 says so) |
| M5 | SPEC:680 gives the failed-save page as one heading | a second paragraph often follows it (`keydrop`:2946-2947) |
| M6 | SKILL.md:245-249 says the page asks browsers not to save what was typed | these three pages don't ask (finding 5) |
| M7 | README:402 says that once a card is saved the page says which one it was | not when its records couldn't be written (finding 12) |

## Findings

Medium: a person is likely to lose what they typed, or to believe something untrue. Low: it confuses or slows them. Each "Steps" assumes the kinds are enabled in `policy.json`.

### 1 (medium): a second tap on Store hides the saved screen

The page ends after the first good submit, so a second one gets no answer. The browser would normally show that connection error in place of `Stored.` The value is saved, but the person sees a failure, and README:218-220 tells the requester to rely on them having seen "Stored". A 1Password save runs `op` four times, and the page shows no sign that it is working, so a second tap is likely.

- **Steps:** submit the form twice, 0.05 seconds apart. The first gets `Stored. Visa ending in 4242.`, the second is closed with no answer, and `get` finds the item. This happened for all three kinds. The connection queue was simulated, and a real browser wasn't tried.
- **Change:** say `Saving can take a few seconds. Tap Store once.` beside the button. A small script that disables the button after the first tap would be stronger, but the pages have no scripts today, so that needs its own decision.

### 2 (medium): one wrong field empties the whole form, and the page doesn't say so

After a 400, every field comes back blank. That follows SPEC:739, but the page shows only `Email doesn't look right.` An address has nine fields to enter again. Errors also come one at a time: a card with a bad number, expiry and code reports only the number, so fixing all three takes three more tries.

- **Steps:** submit an address with email `nope`. The reply has no input with a value.
- **Change:** add `Nothing was saved. Enter every field again.` to the error, and list every wrong field at once. Add `pattern` and `title` attributes for the number, expiry, code and phone, so the browser stops most mistakes before anything is sent and the entries stay.

### 3 (medium): errors don't say what to fix

`Security code doesn't look right.` is the answer to a 3-digit code on an American Express card, which needs 4. `Expiry doesn't look right.` covers a card that has expired, a year more than 30 years ahead and a month of 13. `Phone doesn't look right.` covers too few digits. A person holding the card can check it and still not see the problem.

- **Steps:** submit `378282246310005` with code `123`, then `4242 4242 4242 4242` with expiry `04/2020`.
- **Change:** `American Express codes have 4 digits, on the front.` / `That card has expired. Check the year.` / `Enter the expiry as MM/YY, such as 04/30.` / `Phone needs at least 5 digits.`

### 4 (medium): nobody is told before saving that 1Password isn't being used

With `op_vault` set and the token missing, the form still says only `It goes straight into the vault.` The page says it used the keychain after the card is saved, and the name then stays there (README:475-479). `request` prints the link with no warning, and the log says `stored`, so the requester isn't told at all.

- **Steps:** set the vault name, remove the token item, run `request fresh-card --type card` (exit 0, nothing on stderr), then open the form and submit it.
- **Change:** warn on stderr from `request`, and say on the form `1Password isn't available, so this will be saved in the Mac's keychain.`

### 5 (medium): the phone may offer to save the card or password under keydrop's address, and nothing warns about it

These pages leave out the attributes that ask browsers not to save, which autofill needs (SPEC:736-739). A browser may then offer to save the login or card for keydrop's own site. The page and README don't mention it, and SKILL.md:245-249 tells the agent the page asks browsers not to.

- **Steps:** compare the password input on `--type login` (`autocomplete="current-password"`, no `data-*` attributes) with the one on `--type credential`. The prompt itself wasn't seen, because no phone was used.
- **Change:** add `If your phone offers to save this, choose Not Now.` to the three pages, and correct SKILL.md. Check the prompt on a real iPhone first.

### 6 (low): the login page doesn't say which login to look for

It says to `search for the login`, but unless `--note` was given the only clue is the item's name. `--type login` has no website field, and `request` doesn't suggest a note. Rotating a login on the vault page shows the same autofill form without the hint at all.

- **Steps:** run `request x --type login` with no note and open the link. Then open Rotate for a saved login.
- **Change:** have `request` suggest `--note "the site this is for"` when a login has none, and show the hint on the rotate form. Say `Open your phone's passwords list`, since `its` is unclear.

### 7 (low): a 1Password outage reads as `op item list exited 1`

`request`, `get` and `list` all print only `keydrop: op item list exited 1` (exit 1), whether 1Password is down or has refused the token. The request page shows similar text, `op item create exited 1`, to someone on a phone.

- **Steps:** make the fake's `list` fail, or store a wrong token, and run `request rev-card --type card`.
- **Change:** `Couldn't reach 1Password, or it refused the token. Nothing was changed. To replace the token: keydrop request op-service-account-token.` Leave the command's name and status out of the page.

### 8 (low): `is too long` counts bytes, not characters

The browser allows 256 characters in Address line 1. The server allows 256 bytes, so 100 Japanese characters are refused with `Address line 1 is too long.`, and so is a 50-character name in a field of 128.

- **Steps:** submit an address whose `line1` is `東` 100 times.
- **Change:** count characters for each field and keep the byte limit for the whole item.

### 9 (low): Postal code is required everywhere

Some places, such as Hong Kong and the United Arab Emirates, don't use postal codes. A person there has to invent one to save the form. SPEC:413 requires it, so this is a design gap, not a bug.

- **Steps:** submit an address with Postal code blank: `Nothing was entered for Postal code.`
- **Change:** make it optional in SPEC 5.7 and the page.

### 10 (low): the keychain notice comes after `You can close this.`, and says `this Mac`

For an address or login the page reads `Stored. You can close this.` as a heading, then the notice below it. A card puts the notice first. `this Mac's keychain` means nothing to someone reading on a phone.

- **Steps:** as finding 4, with an address.
- **Change:** use the card's order for all three, and say `the keychain on the Mac that sent this link`.

### 11 (low): `get` without a field calls a card a credential and lists no fields

`Credentials require get <name> --field <name>.` uses `<name>` for two different things. A wrong field name does list the fields, so the more common mistake gets the less useful answer. `list --long` shows `credential` too, so the CLI never says an item is a card.

- **Steps:** run `get ok-card`.
- **Change:** `ok-card is a card. Add --field with one of: name, number, exp, csc, network.`

### 12 (low): `Stored, but its records weren't.` is hard to read and doesn't name the card

`Records` isn't a word the person has met. The page then says nearly the same thing again, and leaves out the network and last four digits, though the card was saved.

- **Steps:** make `write_item_meta` raise "No space left", then submit a card.
- **Change:** `Saved: Visa ending in 4242. Its note or type may be wrong. Tell whoever sent you the link.`

### 13 (low): README and SPEC differ from the pages in small ways

- **Steps:** see M1 to M5 in the table above. M6 and M7 belong to findings 5 and 12.
- **Change:** correct the docs for each. For M4, say that these kinds start with `request`, and that the vault page only rotates them.

## Dummy values in output, logs and files

None appeared where they shouldn't. Two-letter values (`CA`, `US`) weren't searched for, because they turn up by chance:

- **Pages:** no reply body or header had a dummy value, apart from the network and last four digits on the saved card screen. The title is `keydrop · Key management` on every page.
- **Links:** from the code, the path is only the random token. No link was really opened.
- **CLI:** only `get --field` printed values.
- **Log and state files:** no values, networks, last four digits or link tokens. The log has names and outcomes only.
- **`op` arguments:** no values and no token. In one earlier run the digits `987` (the dummy security code) turned up in the arguments. The same digits were in the fake's list of item IDs, which it makes from the clock, so I take that as chance. The script matches whole numbers, and the final run found none. The token reached `op` only in its environment, as documented.
- **Leftover files:** the fakes' own stores hold the values, because they stand in for the keychain and 1Password. They were deleted with the temporary directory. `HOME` held only Python's bytecode cache.

## Not tried

- **A real phone, browser, autofill or save prompt.** None was available, and headless Chrome aborts in this sandbox. Layout, colours and on-screen keyboards weren't looked at.
- **A real `request` from start to finish, `cancel`, and a link left to run out.** They need a port. By design a finished or expired link gives a connection error (SPEC:685, SPEC:702-706).
- **The real `op`, 1Password, keychain and tailnet,** which this card rules out.
- **Five bad requests and the 50-request limit.** They are shared with the free-text page and aren't specific to these kinds. Two bad requests were sent, and both were counted.
- **The branch's own test suites.** This review ran the pages, not the tests.
- **Rotating by submit on the vault or home page.** Only the vault's rotate forms were opened.

No product code or docs were changed, nothing was pushed and nothing was installed.
