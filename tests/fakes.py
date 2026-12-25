"""Stand-ins for the two system tools keydrop drives, so the suites never
touch a real keychain or a real tailnet.

fake_security(base) writes a `security` that keeps generic-password items in a
JSON file under base and speaks just enough of the real CLI for keydrop:

    security -i                       commands on stdin, one per line
    add-generic-password [-U] -a A -s S [-l L] (-w V | -X HEX) [keychain]
    find-generic-password -a A -s S [-g] [keychain...]
    delete-generic-password -a A -s S [keychain...]
    dump-keychain [keychain...]       attributes only, the way the real one prints them
    login-keychain, default-keychain  print the path, indented and quoted, as the real one does

There can be several keychains, as on a real Mac (set_keychains). With no
keychain named, add writes to the default keychain, and find, delete and dump
search every keychain on the search list, first match wins, as the real tool
does. By default there is one, the login keychain, which is also the default.

Exit codes follow the real tool where keydrop reads them: a missing item is
44 (errSecItemNotFound, -25300), a duplicate without -U is 45 (-25299). Under
-i the status is the low 8 bits of the last failing command's OSStatus, as
with the real one, and a line longer than 4096 characters is split into two
commands, as the real one does (measured on macOS 26).

The label is printed by attribute number (0x00000007), the way the real
dump-keychain prints it, and `-U` rewrites the label it's given.
"""
import json, os, sys

FAKE_SECURITY_SRC = r'''#!/usr/bin/env python3
import fcntl, json, os, shlex, sys, time
DB = %r
LOGIN = os.path.join(os.path.dirname(DB), "login.keychain-db")
LINE_MAX = 4096
NOT_FOUND = "security: SecKeychainSearchCopyNext: The specified item could not be found in the keychain."


def locked(fn):
    fd = os.open(DB + ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            with open(DB) as f:
                items = json.load(f)
        except (OSError, ValueError):
            items = []
        out = fn(items)
        tmp = DB + ".tmp"
        with open(tmp, "w") as f:
            json.dump(items, f)
        os.replace(tmp, DB)
        return out
    finally:
        os.close(fd)


def keychains():
    """{"login", "default", "search"}: set_keychains writes them beside DB."""
    try:
        with open(DB + ".keychains") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"login": LOGIN, "default": LOGIN, "search": [LOGIN]}


def opts(args):
    """Options, then any keychain paths after them (the real tool's trailing operands)."""
    o, i = {"keychains": []}, 0
    while i < len(args):
        a = args[i]
        if o["keychains"] and a.startswith("-"):
            raise SystemExit(f"security: option {a!r} after a keychain")
        if a in ("-U", "-g"):
            o[a] = True
            i += 1
        elif a in ("-a", "-s", "-l", "-w", "-X"):
            if i + 1 >= len(args):
                raise SystemExit(f"security: option {a} requires an argument")
            o[a] = args[i + 1]
            i += 2
        elif not a.startswith("-"):
            o["keychains"].append(a)
            i += 1
        else:
            raise SystemExit(f"security: unexpected argument {a!r}")
    return o


def kc(it):
    return it.get("kc", LOGIN)


def searched(o):
    return o["keychains"] or keychains()["search"]


def find(items, o, where=None):
    for k in where or searched(o):
        it = next((it for it in items if kc(it) == k and it["acct"] == o.get("-a") and it["svce"] == o.get("-s")), None)
        if it:
            return it
    return None


def stamp():
    return time.strftime("%%Y%%m%%d%%H%%M%%S", time.gmtime())


def add(args):
    o = opts(args)
    if "-X" in o:
        data = o["-X"].lower()
        bytes.fromhex(data)
    elif "-w" in o:
        data = o["-w"].encode("utf-8").hex()
    else:
        data = ""

    if len(o["keychains"]) > 1:
        raise SystemExit("security: add-generic-password takes one keychain")
    target = o["keychains"][0] if o["keychains"] else keychains()["default"]

    def go(items):
        it = find(items, o, [target])
        if it and not o.get("-U"):
            print("security: SecKeychainItemCreateFromContent (<default>): "
                  "The specified item already exists in the keychain.", file=sys.stderr)
            return 45
        if it:
            # -U rewrites the attributes it was given as well as the data.
            it.update(data=data, mdat=stamp(), **({"labl": o["-l"]} if "-l" in o else {}))
            return 0
        now = stamp()
        items.append({"acct": o.get("-a", ""), "svce": o.get("-s", ""), "labl": o.get("-l", o.get("-s", "")),
                      "data": data, "cdat": now, "mdat": now, "kc": target})
        return 0
    return locked(go)


def printable(raw):
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        return None
    return text if all(32 <= ord(c) < 127 for c in text) else None


def find_cmd(args):
    o = opts(args)
    it = locked(lambda items: find(items, o))
    if it is None:
        print(NOT_FOUND, file=sys.stderr)
        return 44
    print(f'keychain: "{kc(it)}"')
    print('class: "genp"')
    print("attributes:")
    print(f'    "acct"<blob>="{it["acct"]}"')
    print(f'    "svce"<blob>="{it["svce"]}"')
    if o.get("-g"):
        raw = bytes.fromhex(it["data"])
        text = printable(raw)
        if text is not None:
            print(f'password: "{text}"', file=sys.stderr)
        else:
            print(f'password: 0x{it["data"].upper()}  "{raw.decode("utf-8", "replace")}"', file=sys.stderr)
    return 0


def delete(args):
    o = opts(args)

    def go(items):
        it = find(items, o)
        if it is None:
            print(NOT_FOUND, file=sys.stderr)
            return 44
        items.remove(it)
        return 0
    return locked(go)


def hexstamp(s):
    return "0x" + (s + "Z").encode().hex().upper() + "00"


def dump(args):
    if any(a.startswith("-") for a in args):
        raise SystemExit("fake security: dump-keychain takes no options here")
    where = args or keychains()["search"]
    for it in locked(lambda items: [it for it in items if kc(it) in where]):
        print(f'keychain: "{kc(it)}"')
        print("version: 512")
        print('class: "genp"')
        print("attributes:")
        print(f'    0x00000007 <blob>="{it["labl"]}"')
        print(f'    "acct"<blob>="{it["acct"]}"')
        print(f'    "cdat"<timedate>={hexstamp(it["cdat"])}  "{it["cdat"]}Z\\000"')
        print(f'    "mdat"<timedate>={hexstamp(it["mdat"])}  "{it["mdat"]}Z\\000"')
        print(f'    "svce"<blob>="{it["svce"]}"')
    return 0


def which(key):
    def cmd(args):
        if args:
            raise SystemExit(f"fake security: {key}-keychain takes no arguments here")
        print(f'    "{keychains()[key]}"')
        return 0
    return cmd


COMMANDS = {"add-generic-password": add, "find-generic-password": find_cmd,
            "delete-generic-password": delete, "dump-keychain": dump,
            "login-keychain": which("login"), "default-keychain": which("default")}


def run(argv):
    if not argv or argv[0] not in COMMANDS:
        print(f"fake security: unsupported {argv[:1]}", file=sys.stderr)
        return 1
    return COMMANDS[argv[0]](argv[1:])


def interactive():
    """Like the real one, reads at most LINE_MAX characters per line and runs
    whatever is left over as the next command."""
    rc = 0
    for line in sys.stdin:
        line = line.rstrip("\n")
        for start in range(0, max(len(line), 1), LINE_MAX):
            try:
                words = shlex.split(line[start:start + LINE_MAX])
            except ValueError:
                words = ["unparseable"]
            if not words:
                continue
            code = run(words)
            if code:
                rc = code & 0xFF
    return rc


if __name__ == "__main__":
    args = sys.argv[1:]
    code = interactive() if args == ["-i"] else run(args)
    if os.path.exists(DB + ".undecodable"):
        with open(DB + ".undecodable") as f:
            if args[0] + (" -g" if "-g" in args else "") in json.load(f):
                sys.stdout.flush()
                sys.stdout.buffer.write(b"\xff\n")
    sys.exit(code)
'''


def set_keychains(base, login=None, default=None, search=None):
    """Point the fake's login and default keychains and its search list
    somewhere else, as a Mac whose default keychain isn't login would be."""
    import json
    login = login or os.path.join(base, "login.keychain-db")
    with open(os.path.join(base, "fake-keychain.json.keychains"), "w") as f:
        json.dump({"login": login, "default": default or login, "search": search or [login]}, f)


def set_undecodable(base, *commands):
    """From now on these commands work, then also print a byte that isn't
    UTF-8. "-i" is the write, and "find-generic-password -g" the call that
    reads a value. With none, all is well again."""
    with open(os.path.join(base, "fake-keychain.json.undecodable"), "w") as f:
        json.dump(commands, f)


def fake_security(base):
    """Writes the fake under base and returns its path. Point keydrop at it
    with KEYDROP_SECURITY before the module loads."""
    path = os.path.join(base, "security")
    with open(path, "w") as f:
        f.write(FAKE_SECURITY_SRC % os.path.join(base, "fake-keychain.json"))
    os.chmod(path, 0o700)
    return path


FAKE_OP_SRC = r'''#!%s
"""op item list|create|get|delete for one vault, with the flags keydrop sends.
The shapes follow `op item <command> --help` for op 2.42 and 1Password's JSON
template docs. They have not been compared with a real account's output."""
import json, os, signal, sys, time
DB = %r
TOKEN = "ops_fake-token"


def load(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def fail(message):
    # The real one may quote its input, so this one does too.
    print("[ERROR] " + message + " " + piped, file=sys.stderr)
    sys.exit(1)


args = sys.argv[1:]
flags = dict(a[2:].partition("=")[::2] for a in args if a.startswith("--"))
words = [a for a in args if not a.startswith("--")]
piped = sys.stdin.read() if words[2:] == ["-"] else ""
with open(DB + ".calls", "a") as f:
    f.write(json.dumps({"argv": args, "env": sorted(os.environ)}) + "\n")
mode = load(DB + ".mode", {})
if os.environ.get("OP_SERVICE_ACCOUNT_TOKEN") != TOKEN:
    fail("authorization failed")
if flags.get("vault") != "fixture-vault" or flags.get("format") != "json" or flags.get("cache") != "false":
    fail("unexpected flags")
if words[0] != "item" or words[1] in mode.get("fail", []):
    fail("failed")
items = load(DB, [])
cmd, rest = words[1], words[2:]


def save():
    with open(DB, "w") as f:
        json.dump(items, f)


def summary(it):
    return {k: v for k, v in it.items() if k != "fields"}


def spoil():
    """Answer, at exit 0, with something other than the JSON asked for."""
    if cmd in mode.get("undecodable", []):
        sys.stdout.buffer.write(b"\xff\n")
    elif cmd in mode.get("nested", []):
        print("[" * 100000 + "]" * 100000)
    else:
        return
    sys.stdout.flush()
    sys.exit(0)


def cancel():
    hit = cmd in ([mode["cancel"]] if isinstance(mode.get("cancel"), str) else mode.get("cancel", []))
    if hit:
        os.kill(os.getppid(), getattr(signal, mode.get("signal", "SIGTERM")))
    return hit


if cmd == "list":
    tag = flags["tags"]
    out = [summary(i) for i in items if any(t == tag or t.startswith(tag + "/") for t in i.get("tags", []))]
elif cmd == "create":
    it = json.loads(piped)
    now = time.strftime("%%Y-%%m-%%dT%%H:%%M:%%SZ", time.gmtime())
    it.update(id="fakeid%%020d" %% (len(items) + int(time.time() * 1000)), version=1, created_at=now, updated_at=now)
    it["fields"].append({"id": "notesPlain", "type": "STRING", "purpose": "NOTES", "label": "notesPlain"})
    if mode.get("lie"):
        it["fields"][0]["value"] = "something else"
    items.append(it)
    save()
    with open(DB + ".made", "a") as f:
        f.write(it["id"] + "\n")
    if cancel():
        time.sleep(20)
    if mode.get("hang"):
        time.sleep(90)
    if mode.get("lost"):
        fail("created, but the answer was lost")
    out = it
else:
    found = [i for i in items if i["id"] == rest[0]]
    if not found:
        fail("not an item")
    if cmd == "get":
        out = found[0]
    elif cmd == "delete":
        if mode.get("queue"):
            with open(DB + ".queue", "a") as f:
                f.write(rest[0] + "\n")
            cancel()
            fail("timed out")
        if len(items) <= mode.get("keep", 0):
            fail("failed")
        if mode.get("claim"):
            sys.exit(0)
        items.remove(found[0])
        save()
        cancel()
        if mode.get("late"):
            fail("deleted, but the answer was lost")
        spoil()
        sys.exit(0)
    else:
        fail("unsupported")
spoil()
print(json.dumps(out))
'''


def fake_op(base):
    """Writes a fake `op` under base and returns its path. Its items are in
    fake-op.json, one line per call (argv and environment names) in
    fake-op.json.calls, the ID of every item it ever created in
    fake-op.json.made, and fake-op.json.mode makes it misbehave:

    {"fail": ["create"]}  the command fails before doing anything
    {"lie": true}         create saves a different value
    {"lost": true}        create saves the item, then fails without its ID
    {"hang": true}        create saves the item, then never answers
    {"cancel": "create"}  create saves the item, signals its caller and never
                          answers; "signal" names the signal (SIGTERM if absent)
    {"cancel": "delete"}  delete works, signals its caller and answers; with
                          "queue" it signals and fails. A list names several
    {"keep": 1}           delete fails once only that many items are left
    {"late": true}        delete works but reports failure
    {"claim": true}       delete reports success but does nothing
    {"undecodable": ["list"]}  the command works, then prints a byte that isn't
                          UTF-8 in place of its answer
    {"nested": ["list"]}  the same, with JSON nested 100,000 deep
    {"queue": true}       delete fails and lists go on showing the item; its ID
                          goes in fake-op.json.queue (fake_op_land applies it)"""
    path = os.path.join(base, "op")
    with open(path, "w") as f:
        # This interpreter, not `env python3`: under the few environment variables
        # keydrop gives op, Apple's python3 launcher can stall for a minute.
        f.write(FAKE_OP_SRC % (sys.executable, os.path.join(base, "fake-op.json")))
    os.chmod(path, 0o700)
    return path


def fake_op_land(base):
    """The deletes held back by {"queue": true} take effect. Returns their IDs."""
    db = os.path.join(base, "fake-op.json")
    with open(db + ".queue") as f:
        ids = f.read().split()
    with open(db) as f:
        items = json.load(f)
    with open(db, "w") as f:
        json.dump([i for i in items if i["id"] not in ids], f)
    os.unlink(db + ".queue")
    return ids
