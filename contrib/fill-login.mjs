#!/usr/bin/env node
// fill-login.mjs: fill a site's login form in a browser profile with a
// credential read from stdin, for `keydrop run`. An example consumer of SPEC 6.2, not part of
// keydrop itself.
//
//   keydrop run example-site --field username --field password --field url -- \
//     node ~/src/keydrop/contrib/fill-login.mjs --profile ~/.local/state/browser-profiles/example-site \
//       --url https://example.com/login
//
// stdin is one JSON object with `password` and/or `username`, and `url`, the
// credential's stored website. Without `url` it refuses: --url has to be on
// the same origin (scheme, host and port) as the stored website, and the page
// has to stay on it before each field is filled. A sign-in form on another
// origin needs that origin stored as the credential's website.
//
// The credential arrives only on stdin, never in argv or the environment,
// and this script never prints it or its length. stdout gets status lines,
// or the usage for --help; stderr gets usage and setup failures. The page it
// fills receives the values, as any login form does, and the profile keeps
// whatever the site stores, such as session cookies.
//
// Start it by its absolute path in a checkout you reviewed and left at the
// reviewed commit (README, "Install"), never by a relative path: keydrop run
// starts the command in the caller's current directory.
//
// It runs headed by default (--headless turns that off), because the person
// usually has a second factor to enter. After submitting it waits SETTLE_MS,
// then up to --timeout seconds for the page to look done with the login: its
// URL differs from the one it had once --url loaded, and neither the first
// password input nor the first one-time-code input on it is visible. That is
// a heuristic, reported as "signed in" with exit 0; it doesn't prove the site
// accepted the login. An error that ends the run after "filled" is reported
// as "browser closed", and one before it as "couldn't fill the form".
//
// Playwright isn't bundled. Where it is looked for, and why NODE_PATH should
// be unset or absolute, is in the README's "Playwright" paragraph and at
// loadPlaywright(). The current directory is searched only when it is one of
// the directories Node walks or a relative NODE_PATH entry names it. Before
// reading stdin, checkoutProblem() refuses this file if it holds a byte other
// than printable ASCII or newline, or isn't inside a git checkout. In the
// nearest checkout above it, this file's bytes must equal its index blob, and
// it refuses non-ASCII paths, a tracked .gitattributes, tracked node_modules
// entries and npm files (details at the function). None of this compares the
// checkout with the commit that was reviewed.

import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";
import { existsSync, mkdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const USAGE = `usage: keydrop run <name> --field username --field password --field url -- \\
  node /absolute/path/to/keydrop/contrib/fill-login.mjs --profile <dir> --url <login url>
    [--user-selector <css>] [--pass-selector <css>] [--headless]
    [--timeout <seconds>]      (after submitting, wait this long for the page to leave
                                the login flow; default 300)
    [--allow-http-localhost]   (testing only: also accept http to localhost, 127.0.0.1
                                and [::1])`;

const USER_SELECTORS = [
  'input[autocomplete~="username"]',
  'input[autocomplete~="email"]',
  'input[type="email"]',
  'input[name="username" i]', 'input[name="email" i]', 'input[name="login" i]',
  'input[id="username" i]', 'input[id="email" i]', 'input[id="login" i]',
];
const PASS_SELECTOR = 'input[type="password"]';
const CODE_SELECTOR = 'input[autocomplete="one-time-code"]';
const SUBMIT_IN_FORM = "xpath=ancestor::form[1]//*[self::button[not(@type) or @type='submit']"
  + " or self::input[@type='submit']]";

const FIELD_WAIT_MS = 10_000;     // for a login form to render, or a second step to appear
const SETTLE_MS = 2_000;          // after a submit, before looking at the result
const POLL_MS = 500;
const DEFAULT_TIMEOUT_S = 300;    // long enough for a person to find their phone
const STDIN_MAX = 64 * 1024;
const DEBUG_VARS = ["DEBUG", "DEBUG_FILE", "PWDEBUG", "PWDEBUGIMPL"];

// Exit codes: 0 looked signed in; 1 didn't, or SIGINT, SIGTERM or SIGHUP
// arrived after the browser started (before that, or any other signal that
// kills it, shows as 128 plus its number from keydrop run); 2 usage or input;
// 3 setup: this file can't be read, holds a control or non-ASCII byte or
// isn't in a git checkout, git can't list the checkout's tracked files, this
// file differs from its index blob or isn't tracked, the checkout tracks a non-ASCII path, a .gitattributes, or
// node_modules or npm files, Playwright missing or failing to load, the
// profile directory can't be made, or the browser won't start.
const EXIT = { ok: 0, failed: 1, usage: 2, setup: 3 };

function status(line) {
  process.stdout.write(`${line}\n`);
}

function fail(line, code) {
  process.stderr.write(`fill-login: ${line}\n`);
  process.exit(code);
}

function parseArgs(argv) {
  const opts = { timeout: DEFAULT_TIMEOUT_S, headless: false, httpLocal: false };
  const takes = { "--url": "url", "--profile": "profile", "--user-selector": "userSelector",
                  "--pass-selector": "passSelector", "--timeout": "timeout" };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--headless") opts.headless = true;
    else if (a === "--allow-http-localhost") opts.httpLocal = true;
    else if (a === "-h" || a === "--help") { status(USAGE); process.exit(EXIT.ok); }
    else if (takes[a] && i + 1 < argv.length) opts[takes[a]] = argv[++i];
    // Never echo an argument: a value passed by mistake would end up in a log.
    else fail(`unexpected argument\n${USAGE}`, EXIT.usage);
  }
  if (!opts.url || !opts.profile) fail(`--url and --profile are required\n${USAGE}`, EXIT.usage);
  opts.timeout = Number(opts.timeout);
  if (!Number.isFinite(opts.timeout) || opts.timeout <= 0) fail("--timeout takes seconds", EXIT.usage);
  // Plain selectors only: `>>` chains and `internal:` engines can step into
  // another frame, which may belong to another site.
  for (const sel of [opts.userSelector, opts.passSelector]) {
    if (sel !== undefined && (sel.includes(">>") || sel.includes("internal:"))) {
      fail("selectors can't contain >> or internal:", EXIT.usage);
    }
  }
  opts.origin = loginOrigin(opts.url, "--url", opts.httpLocal);
  return opts;
}

// https only. Plain http to this machine needs --allow-http-localhost, which
// is for testing against a local page.
function loginOrigin(raw, what, httpLocal) {
  let u;
  try { u = new URL(raw); } catch { fail(`${what} is not a URL`, EXIT.usage); }
  if (u.protocol === "https:") return u.origin;
  const local = ["localhost", "127.0.0.1", "[::1]"].includes(u.hostname);
  if (u.protocol === "http:" && local && httpLocal) return u.origin;
  const hint = u.protocol === "http:" && local && !httpLocal
    ? " (or pass --allow-http-localhost for a local test page)" : "";
  fail(`${what} must be https${hint}`, EXIT.usage);
}

// The page is still on the site --url names. Checked after loading and again
// immediately before each field is filled.
function onSite(page, opts) {
  try { return new URL(page.url()).origin === opts.origin; } catch { return false; }
}

// Asked of the element itself, in whatever frame it lives in: it must be in
// the top-level page on the expected origin (not a frame from somewhere
// else), and the password only goes into a password input, never a text or
// search box that could carry it into a URL or history.
async function fieldProblem(el, origin, password) {
  const state = await el.evaluate((e, o) => {
    if (window !== window.top || location.origin !== o) return "frame";
    return e instanceof HTMLInputElement && e.type === "password" ? "password" : "other";
  }, origin).catch(() => "frame");
  if (state === "frame") return FOREIGN_FRAME;
  if (password && state !== "password") return NOT_PASSWORD;
  return null;
}

async function readCredential() {
  if (process.stdin.isTTY) fail("pipe the credential in, e.g. with keydrop run", EXIT.usage);
  const chunks = [];
  let size = 0;
  try {
    for await (const chunk of process.stdin) {
      size += chunk.length;
      if (size > STDIN_MAX) fail("stdin is too large", EXIT.usage);
      chunks.push(chunk);
    }
  } catch {
    fail("couldn't read stdin", EXIT.usage);
  }
  let data;
  try { data = JSON.parse(Buffer.concat(chunks).toString("utf8")); } catch { data = null; }
  if (!data || typeof data !== "object" || Array.isArray(data)) {
    fail("stdin is not a JSON object (run keydrop with --field username --field password --field url)", EXIT.usage);
  }
  const pick = (k) => (typeof data[k] === "string" && data[k] !== "" ? data[k] : null);
  const cred = { username: pick("username"), password: pick("password"), url: pick("url") };
  if (!cred.username && !cred.password) fail("stdin has no username or password", EXIT.usage);
  if (!cred.url) fail("the credential has no stored website (run keydrop with --field url)", EXIT.usage);
  return cred;
}

// Files npm or Node reads from a directory: a package.json can name itself
// playwright (self-reference), and npm reads the other three when someone
// runs `npm install` there.
const NPM_FILES = ["package.json", "package-lock.json", "npm-shrinkwrap.json", ".npmrc"];

// A reason to refuse this file or its checkout, or null. It refuses:
// - this file holding any byte other than printable ASCII and newline. A
//   control byte such as ESC can hide a line from a person reading the diff
//   in a terminal (the README's review command pipes through cat -vt for that);
// - this file not being inside a git checkout (no .git above it, after Node
//   resolves symlinks), since none of the checks below could run.
// In the nearest git checkout above this file it refuses:
// - any tracked path with a non-ASCII character, because a case-insensitive
//   filesystem (the macOS default) folds some non-ASCII letters to ASCII
//   ones: it serves a tracked node_module\u017f (long s) as node_modules;
// - this file on disk differing byte for byte from its blob in the index
//   (`git hash-object --no-filters` against `git rev-parse :<path>`), or not
//   being in the index. A checkout filter, such as a working-tree-encoding,
//   eol, ident or lfs attribute, or core.autocrlf, can make the file Node runs
//   differ from the blob a review diff showed;
// - a tracked .gitattributes anywhere: it can do the same to every other
//   checked-out file, and keydrop tracks none;
// - a tracked path with a node_modules component anywhere;
// - a tracked NPM_FILES entry in this file's directory or any directory up
//   to the checkout's top.
// The last three compare ASCII-lowercased, for Node_Modules or Package.json.
// Untracked files are allowed, and when git can't list the index it refuses.
// It doesn't know which commit was reviewed, so a checkout whose index holds
// unreviewed but consistent content passes. It runs inside the file it
// checks, so it can't catch a changed copy whose new code runs before it: the
// review diff is what catches a committed change (README, "Install").
function checkoutProblem() {
  const self = fileURLToPath(import.meta.url);
  let source;
  try { source = readFileSync(self); } catch { return "couldn't read this file"; }
  if (source.some((b) => b !== 0x0a && (b < 0x20 || b > 0x7e))) {
    return "this file holds a byte other than printable ASCII and newline";
  }
  const here = path.dirname(self);
  let top = null;
  for (let d = here; ; d = path.dirname(d)) {
    if (existsSync(path.join(d, ".git"))) { top = d; break; }
    if (path.dirname(d) === d) return "this file isn't inside a git checkout";
  }
  // GIT_DIR and friends would point git at another repository.
  const env = Object.fromEntries(Object.entries(process.env).filter(([k]) => !k.startsWith("GIT_")));
  const git = (...args) => execFileSync("git", ["-C", top, ...args],
    { env, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"], maxBuffer: 256 * 1024 * 1024 });
  let listing;
  try {
    listing = git("ls-files", "-z");
  } catch {
    return "couldn't list the checkout's tracked files with git";
  }
  const tracked = listing.split("\0").filter(Boolean);
  if (tracked.some((f) => /[^\x00-\x7f]/.test(f))) {
    return "the checkout tracks a path with a non-ASCII character";
  }
  const rel = path.relative(top, self).split(path.sep).join("/");
  let onDisk, inIndex;
  try {
    onDisk = git("hash-object", "--no-filters", "--", rel).trim();
    inIndex = git("rev-parse", "--verify", "-q", `:${rel}`).trim();
  } catch {
    return "this file isn't in the checkout's index";
  }
  if (!onDisk || onDisk !== inIndex) {
    return "this file differs from its blob in the checkout's index (a .gitattributes or"
      + " core.autocrlf rule, or an edit)";
  }
  const folded = tracked.map((f) => f.toLowerCase());
  if (folded.some((f) => f.split("/").at(-1) === ".gitattributes")) {
    return "the checkout tracks a .gitattributes";
  }
  if (folded.some((f) => f.split("/").includes("node_modules"))) {
    return "the checkout tracks a node_modules entry";
  }
  const watched = new Set();
  for (let d = here; ; d = path.dirname(d)) {
    for (const name of NPM_FILES) {
      watched.add(path.relative(top, path.join(d, name)).split(path.sep).join("/").toLowerCase());
    }
    if (d === top) break;
  }
  if (folded.some((f) => watched.has(f))) {
    return "the checkout tracks an npm file (package.json, package-lock.json, npm-shrinkwrap.json"
      + " or .npmrc) in contrib/ or above it";
  }
  return null;
}

async function loadPlaywright() {
  const prefix = path.dirname(path.dirname(process.execPath));
  // createRequire(base).resolve checks package self-reference, walks up from
  // base, then node's global folders including NODE_PATH. None of these bases
  // is process.cwd().
  const bases = [
    import.meta.url,
    path.join(prefix, "lib", "node_modules", "noop.js"),        // unix global installs
    path.join(path.dirname(process.execPath), "node_modules", "noop.js"),   // windows
  ];
  for (const name of ["playwright", "playwright-core"]) {
    for (const base of bases) {
      let resolved;
      try { resolved = createRequire(base).resolve(name); } catch { continue; }
      let mod;
      try { mod = await import(pathToFileURL(resolved).href); } catch {
        fail("Playwright was found but failed to load", EXIT.setup);
      }
      const chromium = mod.chromium ?? mod.default?.chromium;
      if (chromium) return chromium;
    }
  }
  return null;
}

async function firstVisible(page, selectors, waitMs) {
  const deadline = Date.now() + waitMs;
  for (;;) {
    for (const sel of selectors) {
      const all = page.locator(sel);
      const n = await all.count().catch(() => 0);
      for (let i = 0; i < n; i++) {
        const el = all.nth(i);
        if (await el.isVisible().catch(() => false)) return el;
      }
    }
    if (Date.now() >= deadline) return null;
    await page.waitForTimeout(POLL_MS);
  }
}

async function submit(field) {
  const button = field.locator(SUBMIT_IN_FORM).first();
  if (await button.isVisible().catch(() => false)) await button.click();
  else await field.press("Enter");
}

// Still in the login flow: a password or one-time-code field is showing, or
// we haven't left the URL the form was on.
async function inLoginFlow(page, formUrl) {
  if (page.isClosed()) return false;
  if (page.url() === formUrl) return true;
  for (const sel of [PASS_SELECTOR, CODE_SELECTOR]) {
    if (await page.locator(sel).first().isVisible().catch(() => false)) return true;
  }
  return false;
}

const OFF_SITE = "page moved to another site; not filling";
const NOT_PASSWORD = "the password selector isn't a password field; not filling";
const FOREIGN_FRAME = "the field isn't in the site's own page; not filling";

// Fills username and password and submits. There is no second-factor step to
// fill: a one-time code is left for the person at the window.
async function fill(page, opts, cred) {
  const userSelectors = opts.userSelector ? [opts.userSelector] : USER_SELECTORS;
  const passSelectors = [opts.passSelector ?? PASS_SELECTOR];
  let pass = cred.password ? await firstVisible(page, passSelectors, FIELD_WAIT_MS) : null;
  const user = cred.username ? await firstVisible(page, userSelectors, pass ? 0 : FIELD_WAIT_MS) : null;
  if (cred.username && !user && !pass) return "no login form found";
  const passProblem = pass ? await fieldProblem(pass, opts.origin, true) : null;
  if (passProblem) return passProblem;
  if (user) {
    if (!onSite(page, opts)) return OFF_SITE;
    const problem = await fieldProblem(user, opts.origin, false);
    if (problem) return problem;
    await user.fill(cred.username);
  }
  if (cred.password && !pass && user) {
    // Two-step sign-in: the username goes first and the password field follows.
    await submit(user);
    pass = await firstVisible(page, passSelectors, FIELD_WAIT_MS);
  }
  if (cred.password && !pass) return "no password field found";
  if (pass) {
    if (!onSite(page, opts)) return OFF_SITE;
    const problem = await fieldProblem(pass, opts.origin, true);
    if (problem) return problem;
    await pass.fill(cred.password);
    await submit(pass);
  } else {
    await submit(user);
  }
  return "filled";
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  // Before the credential is read. These checks can't tell whether the
  // checkout is the commit that was reviewed; README, "Install" covers that.
  const untrusted = checkoutProblem();
  if (untrusted) fail(`${untrusted}; not running from it`, EXIT.setup);
  const cred = await readCredential();
  // The credential knows its site: refuse to type it into a different one.
  const stored = loginOrigin(cred.url, "the credential's url", opts.httpLocal);
  if (stored !== opts.origin) fail("--url is not the credential's site", EXIT.usage);
  // Playwright's debug logging reads these when it loads, and the browser
  // inherits this process's environment. DEBUG=pw:api logs each fill() with
  // its value and DEBUG_FILE writes that log to a file, so an inherited one
  // would record the password; PWDEBUG opens the inspector on every action.
  for (const k of DEBUG_VARS) delete process.env[k];
  const chromium = await loadPlaywright();
  if (!chromium) {
    fail("Playwright isn't installed where this script looks. The README's \"Playwright\""
      + " paragraph gives the install command and the places searched;"
      + " the current directory isn't one of them.", EXIT.setup);
  }
  try {
    mkdirSync(opts.profile, { recursive: true, mode: 0o700 });   // it will hold session cookies
  } catch {
    fail("couldn't create the --profile directory", EXIT.setup);
  }

  let context;
  try {
    context = await chromium.launchPersistentContext(opts.profile, { headless: opts.headless });
  } catch (e) {
    fail(`couldn't start the browser: ${String(e.message).split("\n")[0]}`, EXIT.setup);
  }
  let closing = false;
  const shutdown = async (code) => {
    if (closing) return;
    closing = true;
    await context.close().catch(() => {});
    process.exit(code);
  };
  for (const sig of ["SIGINT", "SIGTERM", "SIGHUP"]) {
    process.on(sig, () => { status("stopped"); shutdown(EXIT.failed); });
  }

  let outcome;
  try {
    const page = context.pages()[0] ?? await context.newPage();
    await page.goto(opts.url, { waitUntil: "domcontentloaded" });
    const formUrl = page.url();
    outcome = onSite(page, opts) ? await fill(page, opts, cred) : OFF_SITE;
    cred.username = cred.password = null;
    status(outcome);
    if (outcome !== "filled") return shutdown(EXIT.failed);

    await page.waitForTimeout(SETTLE_MS);
    const deadline = Date.now() + opts.timeout * 1000;
    while (Date.now() < deadline) {
      if (page.isClosed()) {
        status("browser closed");
        return shutdown(EXIT.failed);
      }
      if (!(await inLoginFlow(page, formUrl))) {
        status("signed in");
        return shutdown(EXIT.ok);
      }
      await page.waitForTimeout(POLL_MS).catch(() => {});
    }
    status("timed out waiting for the sign-in to finish");
    return shutdown(EXIT.failed);
  } catch {
    // Playwright's messages can quote the page and the call; say nothing of either.
    if (!closing) status(outcome === "filled" ? "browser closed" : "couldn't fill the form");
    return shutdown(EXIT.failed);
  }
}

main();
