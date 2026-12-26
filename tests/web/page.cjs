// Runs the real desktop/web/app.js in Node, with a small fake page, fetch and timers (D-073). No npm packages.
// It isn't a browser: there is no layout or CSS, and it doesn't check that the HTML is well formed. It only knows the
// buttons and books in the HTML that the script writes, because those are what it looks up again to set onclick.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const WEB = path.join(__dirname, '..', '..', 'desktop', 'web');
const API = '/api/v1';

const unescape = (s) => s.replace(/&(amp|lt|gt|quot);/g, (m, k) => ({ amp: '&', lt: '<', gt: '>', quot: '"' })[k]);
const camel = (s) => s.replace(/-(\w)/g, (m, c) => c.toUpperCase());

const LANGUAGE_PICKERS = ['#voicelang', '#stdvoicelang', '#rvvoicelang'];  // the .vlang elements of index.html

class Element {
  #html = '';
  children = [];  // the elements that the last innerHTML made
  dataset = {};
  files = [];  // of a file picker
  classes = new Set();
  style = { setProperty() {} };
  hidden = false;
  disabled = false;
  value = '';
  listeners = {};
  textContent = '';
  classList = {
    add: (c) => this.classes.add(c),
    remove: (c) => this.classes.delete(c),
    contains: (c) => this.classes.has(c),
    toggle: (c, on = !this.classes.has(c)) => { if (on) this.classes.add(c); else this.classes.delete(c); },
  };

  get innerHTML() { return this.#html; }

  set innerHTML(html) {
    this.#html = String(html);
    this.children = [];
    const options = [...this.#html.matchAll(/<option value="([^"]*)"( selected)?/g)];  // what a <select> then shows
    if (options.length) this.value = unescape((options.find(o => o[2]) || options[0])[1]);
    for (const [, tag, attrs, rest] of this.#html.matchAll(/<(button|div)\b([^>]*)>([^<]*)/g)) {
      const el = new Element();
      for (const [, name, value] of attrs.matchAll(/([\w-]+)="([^"]*)"/g)) {
        if (name.startsWith('data-')) el.dataset[camel(name.slice(5))] = unescape(value);
        if (name === 'class') value.split(/\s+/).forEach(c => el.classes.add(c));
      }
      if (tag !== 'button' && !el.classes.has('book')) continue;
      el.disabled = /\sdisabled(\s|$)/.test(attrs);
      el.textContent = unescape(rest);
      this.children.push(el);
    }
  }

  setAttribute() {}
  addEventListener(type, f) { (this.listeners[type] ||= []).push(f); }
  dispatchEvent(event) { (this.listeners[event.type] || []).forEach(f => f(event)); }
  querySelector() { return new Element(); }
  querySelectorAll() { return []; }
  append(...els) { this.children.push(...els); }
  appendChild(el) { this.children.push(el); return el; }
  replaceChildren(...els) { this.children = els; }
  pause() {}
}

/**
 * Loads the page and waits for its first refresh. `server` has what it answers: jobs, drafts, books, and `routes`, by
 * "METHOD /path" (with or without the query), with a value or a function of the request's options and query. A value or a function's result can be a
 * Response or an Error (no connection). Change `server` between refreshes.
 */
async function openPage(server) {
  const elements = new Map();
  const requests = [];  // {method, path, body}
  const timers = [];  // {f, ms}: they run only when a test calls tick()
  const dialogs = { alerts: [], confirms: [], answer: true };

  const $ = (selector) => {
    if (!elements.has(selector)) elements.set(selector, new Element());
    return elements.get(selector);
  };
  LANGUAGE_PICKERS.forEach(id => { $(id).dataset.for = id.replace(/lang$/, ''); });
  const made = () => [...elements.values()].flatMap(el => el.children);
  const document = {
    documentElement: new Element(),
    title: '',
    querySelector: $,
    querySelectorAll(selector) {
      const data = /^\[data-([\w-]+)\]$/.exec(selector);
      if (data) return made().filter(el => camel(data[1]) in el.dataset);
      if (selector === '.vlang') return LANGUAGE_PICKERS.map($);
      const cls = /^\.([\w-]+)$/.exec(selector);
      return cls ? made().filter(el => el.classes.has(cls[1])) : [];
    },
    createElement: () => new Element(),
    addEventListener() {},
  };

  function answer(method, url, options) {
    if (url.startsWith('/static/')) return new Response(fs.readFileSync(path.join(WEB, url.slice('/static/'.length))));
    const p = url.slice(API.length);
    requests.push({ method, path: p, body: options.body });
    const all = { 'GET /jobs': server.jobs, 'GET /drafts': server.drafts, 'GET /books': server.books,
      // enough for the rest of the page's start, which these tests don't check
      'GET /info': new Response('{}', { status: 401 }), 'GET /voices/samples': { bytes: 0, count: 0 },
      'GET /settings/tts': { backend: 'kokoro', backends: [{ id: 'kokoro', name: 'Kokoro' }], fixed_by: null },
      ...server.routes };
    const a = all[`${method} ${p}`] ?? all[`${method} ${p.split('?')[0]}`];
    return typeof a === 'function' ? a(options, new URLSearchParams(p.split('?')[1])) : a;
  }
  async function fakeFetch(url, options = {}) {
    const a = await answer(options.method || 'GET', String(url), options);
    if (a instanceof Error) throw a;
    if (a === undefined) return refuse(404, 'Not faked');
    return a instanceof Response ? a.clone() : new Response(JSON.stringify(a));
  }

  const storage = new Map();
  const window = {
    document,
    fetch: fakeFetch,
    location: { hash: '', pathname: '/', search: '', href: 'http://localhost:8000/', origin: 'http://localhost:8000' },
    history: { replaceState() {} },
    navigator: { language: 'en', languages: ['en'] },
    localStorage: {
      getItem: (k) => storage.get(k) ?? null,
      setItem: (k, v) => storage.set(k, String(v)),
      removeItem: (k) => storage.delete(k),
    },
    setInterval: (f, ms) => timers.push({ f, ms }),
    setTimeout: () => 0,
    clearInterval() {},
    clearTimeout() {},
    addEventListener() {},
    scrollTo() {},
    requestAnimationFrame() {},
    alert: (text) => { dialogs.alerts.push(text); },
    confirm: (text) => { dialogs.confirms.push(text); return dialogs.answer; },
    Audio: Element,
    FormData,
    Response,
    URL,
    URLSearchParams,
    Event,
    console,
  };
  window.window = window;
  vm.createContext(window);

  const file = path.join(WEB, 'app.js');
  vm.runInContext(fs.readFileSync(file, 'utf8'), window, { filename: file });

  // Until everything that doesn't wait for a test has run
  const settle = async () => { for (let i = 0; i < 50; i++) await new Promise(setImmediate); };
  await settle();
  const refreshers = () => timers.filter(timer => timer.ms === 2000);
  if (refreshers().length !== 1) throw new Error("the page didn't start: it has no 2 s refresh");

  return {
    $, requests, dialogs, settle, storage, server,
    /** What the page does every 2 s. */
    async tick() { refreshers()[0].f(); await settle(); },
    count: (method, p) => requests.filter(r => r.method === method && r.path === p).length,
    /** The buttons in one list, e.g. buttons('#ready'). */
    buttons: (selector) => $(selector).children.filter(el => !el.classes.has('book')),
    books: () => $('#books').children.filter(el => el.classes.has('book')).map(el => el.dataset.id),
    /** Calls a function of app.js. The result is copied, so that deepEqual works on it. */
    call: (name, ...args) => structuredClone(vm.runInContext(name, window)(...args)),
  };
}

const refuse = (status, detail) => new Response(JSON.stringify({ detail, code: 'conflict' }), { status });

module.exports = { openPage, refuse };
