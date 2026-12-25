# Card, address and login pages: what became of the KEY-37 findings

Of the 13 findings in the [KEY-37 review](key-37-autofill-request-ux.md), 12 are fixed and finding 5 is open: it needs a check on a real iPhone, and there is no result yet.

| Finding | Outcome | Test, in `tests/keydrop-autofill-test` |
|---|---|---|
| 1 to 3 | Fixed by KEY-33. | the suite's `Forms`, `EasyForms` and `FormScript` tests |
| 4. Nobody is told before saving that 1Password isn't used | Fixed. `request` says so on stderr and the form says it above the fields. If the token is there but 1Password refuses it, `request` fails and no page opens. | `test_4_*` |
| 5. The phone may offer to save what was typed | Open. The page says nothing about it. The setup skill no longer claims that these three pages ask browsers not to save. | none |
| 6. The login page doesn't say which login | Fixed. `request` suggests a `--note` when a login has none, and the rotate form has the hint. | `test_6_*` |
| 7. An outage reads as `op item list exited 1` | Fixed. Pages say it in words. The command line adds the `op` command and its exit status, and how to replace the token. | `test_7_*` |
| 8. `is too long` counts bytes | Fixed for typed fields. A file, a plain secret and the whole item are still limited in bytes. | `test_8_*` |
| 9. Postal code is required everywhere | Fixed. Only a US address needs one. Addresses saved before are still addresses. | `test_9_*` |
| 10. The keychain notice comes last and says `this Mac` | Fixed for all types. | `test_10_*` |
| 11. `get` without a field lists no fields | Fixed. It gives the type and the fields. `list --long` still says `credential`, because that column is the label stored with the item, which readers may depend on. | `test_11_*` |
| 12. `its records weren't` is hard to read and names no card | Fixed on the request page. The vault page and `put` keep their wording: they name the item and say what to do. | `test_12_*` |
| 13. README and SPEC differ from the pages | Fixed: M1 to M5 and M7. M6 is the skill's sentence in finding 5. | none |

## A second tap on Store

The plain secret and credential pages have no script to turn the button off. After the submit that used its link up, a request page now takes requests for 2 more seconds, and never past the link's end. The same submission again gets the same reply. Anything else gets `This link has already been used.` or the usual refusal, and nothing is saved. SPEC I1, I8 and 7.2 say so. The `SecondTap` tests run the real serving loop over an in-memory listener, and `test_local_flow` in `tests/keydrop-test` does it over a real port.

A second tap that arrives later than that, or after the link's end, still gets a connection error.
