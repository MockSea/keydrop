"""key-16-repro.py <keydrop> <sandbox-dir>: KEY-15's reproduction steps for the findings KEY-16
fixes, run against the given keydrop script in a fresh isolated sandbox: a fake
`security` (tests/fakes.py) with its own JSON keychain, a stub tailscale, and an empty
HOME, TMPDIR, config and state dir. Every value is a DUMMY-KD16-* string.
Prints each command with its stdout, stderr (or terminal) and exit code."""
import json, os, pty, re, select, shutil, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

KD = os.path.abspath(sys.argv[1])
SB = os.path.abspath(sys.argv[2])
TREE = os.path.dirname(KD)   # the checkout the keydrop came from, for its tests/fakes.py
HERE = os.path.dirname(os.path.abspath(__file__))
HOST = "kd16.example.ts.net"

shutil.rmtree(SB, ignore_errors=True)
for d in ("home", "tmp", "state"):
    os.makedirs(os.path.join(SB, d))
sys.path.insert(0, os.path.join(TREE, "tests"))
import fakes  # noqa: E402
fakes.fake_security(SB)
stub = re.search(r"STUB_SRC = r'''(.*?)'''", open(os.path.join(TREE, "tests", "keydrop-test")).read(), re.S).group(1)
with open(os.path.join(SB, "tailscale-stub"), "w") as f:
    f.write(stub % (os.path.join(SB, "stub-serve.json"), HOST))
os.chmod(os.path.join(SB, "tailscale-stub"), 0o700)
json.dump({"types_enabled": ["secret", "credential"]}, open(os.path.join(SB, "state", "policy.json"), "w"))

ENV = dict(os.environ, HOME=f"{SB}/home", TMPDIR=f"{SB}/tmp", PYTHONDONTWRITEBYTECODE="1",
           KEYDROP_CONFIG=f"{SB}/no-config.json", KEYDROP_STATE_DIR=f"{SB}/state",
           KEYDROP_SECURITY=f"{SB}/security", KEYDROP_TAILSCALE=f"{SB}/tailscale-stub",
           KEYDROP_OWNER_LOGIN="owner@example.com", KEYDROP_ACCOUNT="kd16-repro",
           KEYDROP_SERVICE_PREFIX="kd16-repro.", KEYDROP_HOME_PORT="19516")
assert ENV["KEYDROP_SECURITY"].startswith(SB) and os.access(ENV["KEYDROP_SECURITY"], os.X_OK)
DENY = ["/usr/bin/sandbox-exec", "-D", f"REAL_HOME={os.path.expanduser('~')}", "-f", os.path.join(HERE, "key-16-deny.sb")]   # no real security or tailscale


def kd(label, *args, stdin=b"", sandbox=True):
    proc = subprocess.run((DENY if sandbox else []) + [sys.executable, KD, *args], input=stdin,
                          capture_output=True, env=ENV, timeout=60)
    print(f"### {label}: keydrop {' '.join(args)}" + (f"   (stdin: {stdin.decode()!r})" if stdin else ""))
    print("--- stdout:\n" + proc.stdout.decode().rstrip())
    print("--- stderr:\n" + proc.stderr.decode().rstrip())
    print(f"--- exit: {proc.returncode}\n")
    return proc


def tty(label, *args, typed_ahead=b"", at_prompt=b"\x04"):
    sys.stdout.flush()
    pid, fd = pty.fork()
    if pid == 0:
        try:
            os.execve(DENY[0], DENY + [sys.executable, KD, *args], ENV)
        finally:
            os._exit(127)
    if typed_ahead:
        os.write(fd, typed_ahead)
    shown, sent, end = b"", False, time.monotonic() + 60
    while time.monotonic() < end:
        if select.select([fd], [], [], 0.2)[0]:
            try:
                chunk = os.read(fd, 4096)
            except OSError:
                break
            if not chunk:
                break
            shown += chunk
        if not sent and shown.endswith(b": "):
            time.sleep(0.3)
            os.write(fd, at_prompt)
            sent = True
    _, status = os.waitpid(pid, 0)
    os.close(fd)
    print(f"### {label}: keydrop {' '.join(args)} on a terminal   typed before prompt: {typed_ahead!r}, "
          f"at prompt: {at_prompt!r}")
    print("--- terminal:\n" + shown.decode("utf-8", "replace").replace("\r", "").rstrip())
    print(f"--- exit: {os.waitstatus_to_exitcode(status)}\n")


class Page:
    """The owner on a keydrop page over loopback, as the tailscale proxy would send it."""

    def __init__(self, link):
        m = re.fullmatch(rf"https?://{re.escape(HOST)}:(\d+)/(\S+)", link)
        self.url = f"http://127.0.0.1:{m.group(1)}/{m.group(2)}"

    def http(self, data=None):
        req = urllib.request.Request(self.url, data=data, method="POST" if data else "GET",
                                     headers={"Tailscale-User-Login": "owner@example.com"})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    def post(self, label, **fields):
        _, page = self.http()
        fields.setdefault("csrf", re.search(r'name="csrf" value="([^"]+)"', page).group(1))
        code, body = self.http(urllib.parse.urlencode(fields).encode())
        shown = {k: (v if k not in ("csrf", "offer") else "<from the page>") for k, v in fields.items()}
        print(f"### {label}: POST {shown} -> HTTP {code}")
        err = re.search(r'class="(?:err|flash)"[^>]*>(.*?)<', body)
        print(f"  message: {err.group(1) if err else '(none)'}")
        print(f"  dummy value in body: {'YES' if 'DUMMY-KD16' in body else 'no'}\n")
        return code, body


print(f"keydrop under test: {KD}\nsandbox: {SB}\n")
print("## F9: list on an empty vault")
kd("list-empty", "list")
kd("list-long-empty", "list", "--long")

print("## F10: the vault page with one item")
kd("put-solo", "put", "solo", "--stdin", stdin=b"DUMMY-KD16-solo\n")
v = kd("vault-one", "vault", "--ttl", "5m", sandbox=False)
page = Page(v.stdout.decode().split()[0])
_, body = page.http()
m = re.search(r'<div class="metrics">(.*?)</div>', body)
print("### F10 metrics:", re.sub(r"<[^>]+>", " ", m.group(1)).split() if m else "(none)", "\n")
page.post("done", action="done")

print("## F1: put --replace")
kd("put-new", "put", "demo", "--stdin", stdin=b"DUMMY-KD16-one\n")
kd("put-replace", "put", "demo", "--stdin", "--replace", stdin=b"DUMMY-KD16-two\n")
kd("put-replace-as-credential", "put", "demo", "--stdin", "--replace", "--username", "user@example.com",
   stdin=b"DUMMY-KD16-three\n")
kd("list-long", "list", "--long")

print("## F2: replace a credential without --url")
kd("put-cred", "put", "cred", "--stdin", "--username", "user@example.com", "--url", "https://login.example.com",
   stdin=b"DUMMY-KD16-cred1\n")
kd("put-cred-replace", "put", "cred", "--stdin", "--replace", "--username", "user@example.com",
   stdin=b"DUMMY-KD16-cred2\n")
kd("get-url-after", "get", "cred", "--field", "url")

print("## F7 (wording): get with a bad name")
kd("get-bad-name", "get", "Bad/Name")

print("## F4: no CLI delete")
for cmd in ("delete", "rm", "remove", "frobnicate"):
    kd(f"{cmd}-cli", cmd, "demo")

print("## F1 prompt, F5 typed ahead, F8 Ctrl-C (pseudo-terminal)")
tty("replace-prompt-ctrl-d", "put", "demo", "--stdin", "--replace")
tty("typed-before-prompt", "put", "early", "--stdin", typed_ahead=b"DUMMY-KD16-early")
kd("early-stored?", "get", "early")
tty("ctrl-c-at-prompt", "put", "demo", "--stdin", "--replace", at_prompt=b"\x03")

print("## F3: request on an existing name (page runs in the background; cancelled after)")
p = kd("request-existing", "request", "demo", "--ttl", "5m", sandbox=False)
kd("cancel", "cancel", "demo", sandbox=False)
kd("request-new", "request", "brand-new", "--ttl", "5m", sandbox=False)
kd("cancel", "cancel", "brand-new", sandbox=False)

print("## F6: delete confirm on the vault page")
v = kd("vault", "vault", "--ttl", "5m", sandbox=False)
page = Page(v.stdout.decode().split()[0])
page.post("delete-confirm-without-screen", action="delete-confirm", name="solo")
code, screen = page.post("delete-screen-for-cred", action="delete", name="cred")
offer = re.search(r'name="offer" value="([^"]+)"', screen)
print("### confirm screen carries a one-use token:", "yes" if offer else "no", "\n")
if offer:
    page.post("cred-screen-used-for-solo", action="delete-confirm", name="solo", offer=offer.group(1))
    _, screen = page.post("delete-screen-for-solo", action="delete", name="solo")
    offer = re.search(r'name="offer" value="([^"]+)"', screen).group(1)
    time.sleep(1.1)   # updated is stamped to the second
    page.post("solo-replaced-after-screen", action="replace", name="solo", value="DUMMY-KD16-four", note="")
    page.post("stale-screen-confirm", action="delete-confirm", name="solo", offer=offer)
    _, screen = page.post("delete-screen-again", action="delete", name="solo")
    offer = re.search(r'name="offer" value="([^"]+)"', screen).group(1)
    page.post("confirm-from-the-screen", action="delete-confirm", name="solo", offer=offer)
    page.post("same-screen-replayed (solo is gone, so 404 comes first)", action="delete-confirm", name="solo", offer=offer)
kd("list-after-vault", "list", sandbox=False)
page.post("done", action="done")
kd("status-at-end", "status", sandbox=False)
