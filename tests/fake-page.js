// A stand-in for an autofill form, for tests/keydrop-autofill-test. Reads
// {script, controls, steps, now} as JSON on stdin, runs the page's script against
// controls built from the real page, plays the steps, and prints what each
// "see" step saw. The script gets `document` and `window` with only what is
// below, so anything else it reached for would throw.
//
// Steps: type (a key at a time), paste, fill (autofill: the whole value at
// once, without focus), choose (a picker), caret, key (Backspace or Delete),
// click, submit (which a browser stops if a control has a problem), back (the
// page shown again from the browser's cache), clock (move the time to this one
// and run the page's timers), see. now is the time to start at, in
// milliseconds; without it the clock is the real one.
'use strict';
const vm = require('node:vm');
const { script, controls, steps, now } = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));

let clock = now;
const timers = [];
class FakeDate extends Date {
  constructor(...a) { super(...(a.length || clock === undefined ? a : [clock])); }
}

const listeners = {};
const on = (who) => (type, fn) => { (listeners[who + type] ??= []).push(fn); };
const send = (who, type, e) => (listeners[who + type] || []).forEach((fn) => fn(Object.assign(e, { type })));
const form = { addEventListener: on('form') };
const doc = { activeElement: null };

class Control {
  constructor(id, a) {
    this.id = id;
    this.attrs = { ...a };
    this.type = a.type;
    this.hidden = 'hidden' in a;
    this.tabIndex = 0;
    this.form = form;
    this.htmlFor = a.for;
    this.dateTime = a.datetime;
    this.problem = '';
    this.textContent = a.text || '';
    this.disabled = false;
    this.required = 'required' in a;
    this.options = a.options;
    this.addEventListener = on(id);
    this.held = a.options ? (a.options.find((o) => o.selected) || a.options[0]).value : '';
    this.selectionStart = this.selectionEnd = 0;
  }
  get value() { return this.held; }
  set value(v) {
    // As in a browser: a picker holds only what it lists, and a text
    // control's cursor goes to the end when its value changes.
    if (this.options) this.held = this.options.some((o) => o.value === v) ? v : '';
    else if (v !== this.held) { this.held = v; this.selectionStart = this.selectionEnd = v.length; }
  }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  removeAttribute(k) { delete this.attrs[k]; }
  setSelectionRange(a, b) { this.selectionStart = a; this.selectionEnd = b; }
  setCustomValidity(text) { this.problem = text; }
  focus() { doc.activeElement = this; }
  // What a keystroke does: replace [from, to) with text, then say so.
  splice(from, to, text, inputType) {
    this.held = this.held.slice(0, from) + text + this.held.slice(to);
    this.selectionStart = this.selectionEnd = from + text.length;
    send('form', 'input', { target: this, inputType });
  }
}

const page = Object.fromEntries(Object.entries(controls).map(([id, a]) => [id, new Control(id, a)]));
doc.getElementById = (id) => page[id] || null;
vm.runInNewContext(script, {
  document: doc, Date: FakeDate,
  window: { addEventListener: on('window'), setInterval: (fn) => { timers.push(fn); } },
});
send('window', 'pageshow', {});   // a browser sends this after the first run too

const seen = [];
const play = {
  type(el, text) {
    el.focus();
    for (const c of text) el.splice(el.selectionStart, el.selectionEnd, c, 'insertText');
  },
  paste(el, text) { el.focus(); el.splice(el.selectionStart, el.selectionEnd, text, 'insertFromPaste'); },
  fill(el, value) {
    doc.activeElement = null;
    el.value = value;
    for (const type of ['input', 'change']) send('form', type, { target: el });
  },
  choose(el, value) { el.focus(); el.value = value; for (const type of ['input', 'change']) send('form', type, { target: el }); },
  caret(el, at) { el.focus(); el.setSelectionRange(at, at); },
  key(el, key) {
    const at = el.selectionStart;
    if (key === 'Backspace' && at > 0) el.splice(at - 1, at, '', 'deleteContentBackward');
    if (key === 'Delete' && at < el.value.length) el.splice(at, at + 1, '', 'deleteContentForward');
  },
  click(el) { send(el.id, 'click', { target: el }); },
  submit() {
    if (!Object.values(page).some((el) => el.problem)) send('form', 'submit', { target: form });
  },
  clock(_, to) { clock = to; timers.forEach((fn) => fn()); },
  back() { send('window', 'pageshow', {}); },
  see(el) {
    seen.push({ id: el.id, value: el.value, caret: el.selectionStart, hidden: el.hidden, type: el.type,
                tabindex: el.tabIndex, inputmode: el.attrs.inputmode, problem: el.problem, text: el.textContent,
                disabled: el.disabled, required: el.required,
                label: el.id === 'f_state' || el.id === 'pick_state' ? page.label_state.htmlFor : undefined });
  },
};
for (const [step, id, arg] of steps) play[step](page[id], arg);
process.stdout.write(JSON.stringify(seen));
