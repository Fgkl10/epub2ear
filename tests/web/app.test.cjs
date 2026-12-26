// What desktop/web/app.js does (UI-43 to UI-50 in desktop/docs/test-cases.md). tests/test_web_behavior.py runs this
// file; on its own: node --test tests/web/app.test.cjs
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { openPage, refuse } = require('./page.cjs');

const NONE = { convert: false, cancel: false, review: false, listen: false, discard: false };
const job = (over = {}) => ({ id: 'j1', file: 'Mill.epub', status: 'running', done: 0, total: 500, message: 'Reading',
  error: null, visible: true, ...over, actions: { cancel: false, ...over.actions } });
const draft = (over = {}) => ({ id: 'd1', file: 'Mill.epub', status: 'review', stage: 'ready', chapters: 5, checks: 0,
  converted: [], default_chapters: [1, 2, 3, 4, 5], book_id: 'mill-1', voice: null, message: 'Cleaned', error: null,
  done: 0, total: 0, ...over, actions: { ...NONE, ...over.actions } });
const book = { id: 'mill-1', title: 'The Mill', author: 'Ada', cover: null, duration_ms: 60000, chapters: 1,
  chapters_total: 5, converted: null };
const server = (over = {}) => ({ jobs: [], drafts: [], books: [book], routes: {}, ...over });
const labels = (buttons) => buttons.map(b => b.textContent);

test('UI-43: sentence progress does not load the library, a status or a chapter count does', async () => {
  const s = server({ jobs: [job({ status: 'queued' })], drafts: [draft()] });
  const page = await openPage(s);
  const loads = async (change) => {
    Object.assign(s, change);
    const before = page.count('GET', '/books');
    await page.tick();
    return page.count('GET', '/books') - before;
  };
  assert.equal(page.count('GET', '/books'), 1);
  assert.equal(await loads({}), 0);
  assert.equal(await loads({ jobs: [job()] }), 1, 'a new status');
  for (const done of [5, 10, 250]) {
    assert.equal(await loads({ jobs: [job({ done })] }), 0, `${done} sentences`);
    assert.match(page.$('#jobs').innerHTML, new RegExp(`\\b${done}\\b`), 'the progress is drawn');
  }
  assert.equal(await loads({ drafts: [draft({ converted: [1] })] }), 1, 'a chapter');
  assert.equal(await loads({ jobs: [job({ done: 300 })] }), 0);
  assert.equal(await loads({ jobs: [job({ done: 500, status: 'done' })] }), 1, 'the end');
  assert.equal(await loads({}), 0);
});

test('UI-43: librarySig depends only on ids, statuses and chapter counts', async () => {
  const page = await openPage(server());
  const sig = (jobs, drafts) => page.call('librarySig', jobs, drafts);
  const base = sig([job()], [draft()]);
  assert.equal(sig([job({ done: 9, message: 'x' })], [draft({ message: 'y', status: 'converting' })]), base);
  const others = [sig([], []), sig([job({ id: 'j2' })], [draft()]), sig([job({ status: 'done' })], [draft()]),
    sig([job()], [draft({ id: 'd2' })]), sig([job()], [draft({ converted: [3] })])];
  assert.equal(new Set([base, ...others]).size, others.length + 1);
});

test('UI-44: the library loads without jobs, and only once', async () => {
  const page = await openPage(server());
  assert.deepEqual(page.books(), ['mill-1']);
  await page.tick();
  await page.tick();
  assert.equal(page.count('GET', '/books'), 1);
});

for (const [name, failure] of [['an error from the server', () => refuse(500, 'down')],
  ['no connection', () => new TypeError('Failed to fetch')]]) {
  test(`UI-44: a failed load is tried again: ${name}`, async () => {
    const s = server({ routes: { 'GET /books': failure } });
    const page = await openPage(s);
    await page.tick();
    assert.equal(page.count('GET', '/books'), 2);
    assert.equal(page.$('#books').innerHTML, '', 'a failure is not an empty library');
    s.routes = {};
    await page.tick();
    assert.deepEqual(page.books(), ['mill-1']);

    s.jobs = [job()];  // a later load fails: the books stay, and it is tried again
    s.routes = { 'GET /books': failure };
    await page.tick();
    await page.tick();
    assert.equal(page.count('GET', '/books'), 5);
    assert.deepEqual(page.books(), ['mill-1']);
    s.routes = {};
    s.books = [book, { ...book, id: 'tower-2' }];
    await page.tick();
    await page.tick();
    assert.equal(page.count('GET', '/books'), 6);
    assert.deepEqual(page.books(), ['mill-1', 'tower-2']);
  });
}

test("UI-45: a draft's buttons follow the server's actions, not its status", async () => {
  const each = { cancel: 'Cancel', review: 'Review', listen: 'Listen', discard: 'Discard' };
  const s = server({ drafts: [draft({ stage: 'converting', status: 'converting' })] });
  const page = await openPage(s);
  assert.deepEqual(labels(page.buttons('#approved')), []);
  const shown = [];
  for (const action of Object.keys(each)) {
    s.drafts = [draft({ stage: 'converting', status: 'converting', actions: { [action]: true } })];
    await page.tick();
    const [button, ...more] = page.buttons('#approved');
    assert.deepEqual(more, []);
    const data = { cancel: 'cancel', review: 'review', listen: 'open', discard: 'discard' }[action];
    assert.deepEqual({ ...button.dataset }, { [data]: action === 'listen' ? 'mill-1' : 'd1' });
    shown.push(button.textContent);
  }
  assert.equal(new Set(shown).size, 4, 'four different buttons');

  for (const convert of [true, false]) {
    s.drafts = [draft({ actions: { convert } })];
    await page.tick();
    const [button] = page.buttons('#ready');
    assert.equal(button.dataset.convert, 'd1');
    assert.equal(button.disabled, !convert);
  }

  for (const cancel of [true, false]) {
    s.jobs = [job({ actions: { cancel } })];
    await page.tick();
    assert.deepEqual(page.buttons('#jobs').map(b => b.dataset.canceljob), cancel ? ['j1'] : []);
  }
});

test("UI-46: a draft is in its stage's list, whatever its status", async () => {
  const stages = { '#drafts': 'cleaning', '#ready': 'ready', '#approved': 'converting' };
  const s = server({ drafts: Object.values(stages).map(stage => draft({ id: stage, file: `${stage}.epub`, stage,
    status: 'error' })) });
  const page = await openPage(s);
  const files = (list) => Object.values(stages).filter(x => page.$(list).innerHTML.includes(`${x}.epub`));
  for (const [list, stage] of Object.entries(stages)) assert.deepEqual(files(list), [stage]);
  assert.equal(String(page.$('#readycount').textContent), '1');
  assert.equal(page.$('#readycount').hidden, false);
  s.drafts = [];
  await page.tick();
  for (const list of Object.keys(stages)) assert.deepEqual(files(list), []);
  assert.equal(page.$('#readycount').hidden, true);
});

/** A page with one draft ready to convert, and a voice and speed picked. */
async function readyPage(over, routes) {
  const page = await openPage(server({ drafts: [draft({ actions: { convert: true }, ...over })], routes }));
  page.$('#stdvoice').value = 'af_heart';
  page.$('#stdspeed').value = '1.2';
  const [button] = page.buttons('#ready');
  return { page, button, approved: () => page.requests.filter(r => r.path === '/drafts/d1/approve') };
}

test('UI-47: Convert sends the picked voice and speed, and the default chapters', async () => {
  const { page, button, approved } = await readyPage({ default_chapters: [2, 4] },
    { 'POST /drafts/d1/approve': { job_id: 'j1' } });
  const before = page.count('GET', '/drafts');
  button.onclick();
  assert.equal(button.disabled, true, 'at once, so that a second click does nothing');
  await page.settle();
  assert.equal(approved().length, 1);
  assert.equal(approved()[0].method, 'POST');
  assert.deepEqual(JSON.parse(approved()[0].body), { voice: 'af_heart', speed: 1.2, chapters: [2, 4] });
  assert.equal(page.count('GET', '/drafts'), before + 1, 'the lists are refreshed');
  assert.deepEqual([page.dialogs.alerts, page.dialogs.confirms], [[], []]);
});

test('UI-47: a refused Convert shows why, and its button works again', async () => {
  const { page, button, approved } = await readyPage({},
    { 'POST /drafts/d1/approve': () => refuse(409, 'Already converting') });
  button.onclick();
  await page.settle();
  assert.equal(button.disabled, false);
  assert.deepEqual(page.dialogs.alerts, ['Already converting']);
  assert.equal(approved().length, 1);
  button.onclick();
  await page.settle();
  assert.equal(approved().length, 2);
});

test('UI-47: Convert asks before it mixes voices or speeds', async () => {
  for (const [bookVoice, bookSpeed, asks] of [['bm_george', 1.2, 1], ['af_heart', 1, 1], ['af_heart', 1.2, 0]]) {
    const { page, button, approved } = await readyPage({ converted: [1], default_chapters: [2] }, {
      'GET /drafts/d1': { book_voice: bookVoice, book_speed: bookSpeed },
      'POST /drafts/d1/approve': { job_id: 'j1' },
    });
    page.dialogs.answer = false;
    button.onclick();
    await page.settle();
    assert.equal(page.dialogs.confirms.length, asks);
    assert.equal(approved().length, 1 - asks);
    if (!asks) continue;
    assert.equal(button.disabled, false, 'after "no"');
    page.dialogs.answer = true;
    button.onclick();
    await page.settle();
    assert.equal(approved().length, 1);
  }
});

test('UI-48: names and messages from books are shown as text, not HTML', async () => {
  const bad = '<img src=x onerror="alert(1)"> & more';
  const safe = '&lt;img src=x onerror=&quot;alert(1)&quot;&gt; &amp; more';
  const page = await openPage(server({
    jobs: [job({ file: bad, message: bad })],
    drafts: ['cleaning', 'ready', 'converting'].map(stage => draft({ id: stage, stage, file: bad, error: bad })),
    books: [{ ...book, title: bad, author: bad }],
  }));
  for (const list of ['#jobs', '#drafts', '#ready', '#approved', '#books']) {
    const html = page.$(list).innerHTML;
    assert.equal(html.split(safe).length - 1, 2, `${list}: both texts are escaped`);
    assert.ok(!html.includes('<img src=x'), list);
  }
});

test('UI-49: Download all links to the zip, and says when the book is only partly converted', async () => {
  const chapters = [1, 2].map(number => ({ number, title: `Part ${number}`, audio: `ch00${number}.m4a`, duration_ms: 1000,
    sentences: [] }));
  const s = server();
  const page = await openPage(s);
  const open = async (over) => {
    s.routes['GET /books/mill-1'] = { id: 'mill-1', title: 'The Mill', chapters, chapters_total: 2, ...over };
    await page.$('#books').children[0].onclick();
    return page.$('#rdownloadtext').textContent;
  };
  assert.equal(await open({}), 'Download all');
  assert.equal(page.$('#rdownload').href, '/api/v1/books/mill-1/download');
  assert.equal(page.$('#rdownload').hidden, false);
  assert.equal(await open({ chapters_total: 5 }), 'Download all (2 of 5 chapters)');
  assert.equal(await open({ chapters_total: null }), 'Download all');
  await open({ chapters: [chapters[0]] });
  assert.equal(page.$('#rdownloadtext').textContent, 'Download all (1 of 2 chapters)');
});

/** A page with voices. `voice(lang, prefer)` is what the server answers: a voice, a Response or a promise. */
async function voicePage(voice, over = {}) {
  const asked = [];
  const languages = [{ code: 'en', voices: ['af_heart', 'bm_george'] }, { code: 'zh', voices: ['zf_xiaoxiao', 'zm_yunxi'] }];
  const s = server({ ...over, routes: {
    'GET /info': { version: '1', urls: [], languages },
    'GET /voices/start': async (options, query) => {
      const lang = query.get('lang'), prefer = query.getAll('prefer');
      asked.push([lang, prefer]);
      const v = await voice(lang, prefer);
      return v instanceof Response ? v : { language: lang, voice: v };
    },
    ...over.routes,
  } });
  const page = await openPage(s);
  asked.length = 0;  // what the start asks isn't checked here
  const pickLanguage = (sel, lang) => { page.$(`${sel}lang`).value = lang; page.$(`${sel}lang`).onchange(); };
  return { page, asked, pickLanguage };
}
const DEFAULTS = { en: 'af_heart', zh: 'zf_xiaoxiao' };

test('UI-50: the pickers show the voice the server says, and the last ones picked are kept here', async () => {
  const { page, asked, pickLanguage } = await voicePage((lang, prefer) => (prefer.includes('zm_yunxi') && lang === 'zh'
    ? 'zm_yunxi' : DEFAULTS[lang]));
  assert.equal(page.$('#stdvoice').value, 'af_heart');
  pickLanguage('#stdvoice', 'zh');
  await page.settle();
  assert.deepEqual(asked, [['zh', []]]);
  assert.equal(page.$('#stdvoice').value, 'zf_xiaoxiao');
  assert.match(page.$('#stdvoice').innerHTML, /zm_yunxi/, 'the list has the language\'s voices');
  assert.equal(page.storage.get('ebookAudioVoiceLang'), 'zh');

  page.$('#stdvoice').value = 'zm_yunxi';  // picked by hand
  page.$('#stdvoice').dispatchEvent(new Event('change'));
  pickLanguage('#stdvoice', 'en');
  await page.settle();
  pickLanguage('#stdvoice', 'zh');
  await page.settle();
  assert.deepEqual(asked.at(-1)[1].sort(), ['af_heart', 'zm_yunxi'], 'the server gets every voice kept here');
  assert.equal(page.$('#stdvoice').value, 'zm_yunxi');
  assert.deepEqual(JSON.parse(page.storage.get('ebookAudioVoices')), { zh: 'zm_yunxi', en: 'af_heart' });
});

test('UI-50: only the newest pick counts, and Convert waits for it', async () => {
  const held = [];
  let hold = false;
  const { page, pickLanguage } = await voicePage((lang) => (hold
    ? new Promise(done => held.push(() => done(DEFAULTS[lang]))) : DEFAULTS[lang]),
    { drafts: [draft({ actions: { convert: true } })], routes: { 'POST /drafts/d1/approve': { job_id: 'j1' } } });
  const approved = () => page.requests.filter(r => r.path === '/drafts/d1/approve').map(r => JSON.parse(r.body).voice);
  hold = true;
  pickLanguage('#stdvoice', 'zh');
  pickLanguage('#stdvoice', 'en');
  await page.settle();
  held[1]();
  await page.settle();
  held[0]();  // the older answer comes last
  await page.settle();
  assert.deepEqual([page.$('#stdvoicelang').value, page.$('#stdvoice').value], ['en', 'af_heart']);

  pickLanguage('#stdvoice', 'zh');
  page.buttons('#ready')[0].onclick();
  await page.settle();
  assert.deepEqual(approved(), []);
  held[2]();
  await page.settle();
  assert.deepEqual(approved(), ['zf_xiaoxiao']);

  pickLanguage('#stdvoice', 'en');
  await page.settle();
  page.$('#stdvoice').value = 'zm_yunxi';  // picked by hand before the answer
  page.$('#stdvoice').dispatchEvent(new Event('change'));
  held[3]();
  await page.settle();
  assert.equal(page.$('#stdvoice').value, 'zm_yunxi');
});

test('UI-50: when the server gives no voice, the picker goes back and says why', async () => {
  let fail = false;
  const { page, pickLanguage } = await voicePage((lang) => (fail ? refuse(503, 'No voice list') : DEFAULTS[lang]));
  fail = true;
  pickLanguage('#stdvoice', 'zh');
  await page.settle();
  assert.deepEqual([page.$('#stdvoicelang').value, page.$('#stdvoice').value], ['en', 'af_heart']);
  assert.deepEqual(page.dialogs.alerts, ['No voice list']);
  assert.equal(page.storage.get('ebookAudioVoiceLang'), undefined, 'nothing is kept');
});

test("UI-50: Review starts on the book's voice, else on the Convert page's", async () => {
  const report = { language: 'zh', method: '', checks: [], chapters: [['One', 10]], removed: [], unconfirmed: [], notes: [] };
  const detail = (start_voice) => ({ ...draft({ actions: { review: true } }), report, start_voice, start_speed: null });
  const routes = {};
  const { page, asked } = await voicePage((lang, prefer) => prefer.find(v => v.startsWith('z')) || DEFAULTS[lang],
    { drafts: [draft({ actions: { review: true } })], routes });
  for (const [book, prefer, shown] of [[null, ['af_heart'], 'zf_xiaoxiao'], ['zm_yunxi', ['zm_yunxi', 'af_heart'], 'zm_yunxi']]) {
    page.server.routes['GET /drafts/d1'] = detail(book);
    page.buttons('#ready').find(b => b.dataset.review).onclick();
    await page.settle();
    assert.deepEqual(asked.at(-1), ['zh', prefer]);
    assert.deepEqual([page.$('#rvvoicelang').value, page.$('#rvvoice').value], ['zh', shown]);
  }
});
