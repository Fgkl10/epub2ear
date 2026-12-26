// The web page: display only. Every book operation is a call to the JSON API (D-032); nothing here cleans or
// converts. The Android app uses the same API.
const API = '/api/v1';
const $ = (s) => document.querySelector(s);

// Pairing (D-037): a phone opens the QR code's address, …/#token=…. The token is kept in this browser and sent
// as a header with every fetch. What the browser loads itself (audio, images, downloads) can't have a header, so
// openSession() gets a cookie for it; the token is never in a URL (D-067). The PC's own browser needs no token.
let TOKEN = '';
try { TOKEN = localStorage.getItem('ebookAudioToken') || ''; } catch (e) { /* storage blocked: header-less */ }
if (location.hash.startsWith('#token=')) {
  TOKEN = decodeURIComponent(location.hash.slice('#token='.length));
  try { localStorage.setItem('ebookAudioToken', TOKEN); } catch (e) { /* kept for this visit only */ }
  history.replaceState(null, '', location.pathname + location.search);  // the token leaves the address bar
}
const plainFetch = window.fetch.bind(window);
window.fetch = (url, opts = {}) => TOKEN && String(url).startsWith(API)
  ? plainFetch(url, { ...opts, headers: { ...(opts.headers || {}), Authorization: `Bearer ${TOKEN}` } })
  : plainFetch(url, opts);
// On every load, before anything is shown: a browser paired earlier only has the token. If it fails, loadInfo() says
// why (not paired), and only audio, covers and downloads don't load.
async function openSession() {
  if (!TOKEN) return;
  try { await fetch(`${API}/session`, { method: 'POST' }); } catch (e) { /* the PC can't be reached */ }
}
// ---------------- languages (D-040): English, Simplified and Traditional Chinese. The text lives in
// /static/i18n/<lang>.json; t(key, {name: …}) fills {name}. A missing key falls back to English, then to the key.
const LANGS = ['en', 'zh-Hans', 'zh-Hant'];
let LANG = 'en', STRINGS = {}, FALLBACK = {};
function pickLang() {
  try { const saved = localStorage.getItem('ebookAudioLang'); if (LANGS.includes(saved)) return saved; }
  catch (e) { /* storage blocked: follow the browser */ }
  for (const l of navigator.languages || [navigator.language || 'en']) {
    const x = String(l).toLowerCase();
    if (x.startsWith('zh')) return /hant|-tw|-hk|-mo/.test(x) ? 'zh-Hant' : 'zh-Hans';
    if (x.startsWith('en')) return 'en';
  }
  return 'en';
}
const t = (key, vars = {}) => String(STRINGS[key] ?? FALLBACK[key] ?? key)
  .replace(/\{(\w+)\}/g, (m, k) => (k in vars ? vars[k] : m));
async function loadStrings() {
  LANG = pickLang();
  const get = async (l) => { try { return await (await fetch(`/static/i18n/${l}.json`, { cache: 'no-cache' })).json(); } catch (e) { return {}; } };
  FALLBACK = await get('en');
  STRINGS = LANG === 'en' ? FALLBACK : await get(LANG);
  document.documentElement.lang = LANG;
  document.title = t('app.name');
  document.querySelectorAll('[data-i18n]').forEach(el => el.textContent = t(el.dataset.i18n));
  document.querySelectorAll('[data-i18n-html]').forEach(el => el.innerHTML = t(el.dataset.i18nHtml));  // our own files
  document.querySelectorAll('[data-i18n-title]').forEach(el => el.title = t(el.dataset.i18nTitle));
  document.querySelectorAll('[data-i18n-placeholder]').forEach(el => el.placeholder = t(el.dataset.i18nPlaceholder));
  document.querySelectorAll('[data-i18n-aria]').forEach(el => el.setAttribute('aria-label', t(el.dataset.i18nAria)));
  const pick = $('#langs');
  pick.value = LANG;
  // the choice is kept in this browser; a reload redraws every list in the new language
  pick.onchange = () => { try { localStorage.setItem('ebookAudioLang', pick.value); } catch (e) { /* this visit */ } location.reload(); };
}

const fmt = (ms) => {
  const s = Math.round(ms/1000), h = Math.floor(s/3600), m = Math.floor(s%3600/60);
  return h ? t('dur.hm', { h, m }) : t('dur.ms', { m, s: s % 60 });
};
const esc = (s) => s.replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

// The server's values (desktop/server/status.py, D-057); tests/test_rules.py compares them. What a status allows
// comes from the server too: each draft and job says its stage and its actions.
const DRAFT = Object.freeze({ CLEANING: 'cleaning', REVIEW: 'review', QUEUED: 'queued', CONVERTING: 'converting',
  DONE: 'done', ERROR: 'error' });
const STAGE = Object.freeze({ CLEANING: 'cleaning', READY: 'ready', CONVERTING: 'converting' });
const JOB = Object.freeze({ QUEUED: 'queued', RUNNING: 'running', DONE: 'done', ERROR: 'error',
  CANCELLED: 'cancelled' });
const NOT_CLEANED = 'not_cleaned';  // the one error code the page acts on

// Every refusal is JSON {"detail": text to show, "code": what to check}; a 422 (wrong field type) has a list as its
// detail and no code.
async function readError(r) {
  try {
    const { detail, code } = await r.json();
    return { text: Array.isArray(detail) ? detail.map(e => e.msg).join('; ') : detail, code };
  } catch (e) { return { text: `${r.status} ${r.statusText}` }; }
}
const errText = async (r) => (await readError(r)).text;
const getJSON = async (path) => (await fetch(API + path)).json();

async function loadInfo() {
  const r = await fetch(`${API}/info`);
  if (r.status === 401) {  // another device without (or with an old) token
    $('#url').textContent = t('app.not_paired');
    $('#unpaired').hidden = false;
    return;
  }
  const info = await r.json();
  $('#version').textContent = t('app.version', { version: info.version });  // D-063
  $('#version').hidden = false;
  addrs = info.urls;
  setVoiceLanguages(info.languages);
  OCR_ASSETS = info.ocr_assets || {};
  showAssets('#ocrassets', ocrOwners());
  document.querySelector('.addrbox').hidden = !addrs.length;
  if (!addrs.length) {  // --host 127.0.0.1 (D-066)
    $('#url').textContent = t('app.this_pc_only');
    return;
  }
  // The QR code starts on the default (local) address, or on the one picked last time in this browser.
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem('ebookAudioAddress') || '{}'); } catch (e) { /* none */ }
  if (saved.typed && !await addTyped(saved.typed)) saved = {};
  // match the whole URL: a typed address can share its host with a listed one and differ only in the port
  pickAddress(Math.max(0, addrs.findIndex(a => a.url === saved.url)));
}

// ---------------- voices (D-043): every picker is Language ▸ Voice; the Voice list follows the Language.
// The last voice picked for each language is kept in this browser. Which voice to show, the server says (D-078).
let VOICE_LANGS = [];  // [{code, voices, voice_details}]
const PICKERS = ['#voice', '#stdvoice', '#rvvoice'];
function savedVoices() {
  try { return JSON.parse(localStorage.getItem('ebookAudioVoices') || '{}'); } catch (e) { return {}; }
}
const voiceLang = (voice) => VOICE_LANGS.find(l => l.voices.includes(voice))?.code;
// What to call a voice (D-046): "Nicole · American woman, deep, calm (af_nicole)". The words come from the server's
// measured traits; the id stays, so it can be matched with the command line. Literal keys: tests/test_web_i18n.py.
function voiceLabel(d) {
  const who = {
    us_female: t('voice.us_female'), us_male: t('voice.us_male'), gb_female: t('voice.gb_female'),
    gb_male: t('voice.gb_male'), female: t('voice.female'), male: t('voice.male'),
  }[d.accent ? `${d.accent}_${d.gender}` : d.gender];
  const word = { low: t('trait.low'), high: t('trait.high'), slow: t('trait.slow'), fast: t('trait.fast') };
  const name = d.name || (d.gender === 'female'
    ? t('voice.numbered_female', { n: String(d.number).padStart(3, '0') })
    : t('voice.numbered_male', { n: String(d.number).padStart(3, '0') }));
  // a numbered voice's name already says woman/man
  const desc = [d.name ? who : null, ...d.traits.map(x => word[x])].filter(Boolean).join(t('voice.join'));
  return desc ? t('voice.label', { name, desc, id: d.id }) : t('voice.label_plain', { name, id: d.id });
}
const ASKED = {};  // picker -> its latest setVoice(): only that one's answer counts
// Show `lang` in the picker whose Voice list is `sel`, with the voice the server picks: of `prefer`, then of the ones
// kept here. Resolves to '' when it is shown, an error to show, or null when nothing changed, such as when
// something newer was picked meanwhile.
function setVoice(sel, lang, ...prefer) {
  const ask = ASKED[sel] = {};
  return ask.shown = askVoice(sel, lang, prefer, () => ASKED[sel] === ask);
}
async function askVoice(sel, lang, prefer, isLatest) {
  if (!VOICE_LANGS.length) return '';
  const query = new URLSearchParams({ lang });
  [...prefer, ...Object.values(savedVoices())].filter(Boolean).forEach(v => query.append('prefer', v));
  let choice, error = '';
  try {
    const r = await fetch(`${API}/voices/start?${query}`);
    if (r.ok) choice = await r.json(); else error = await errText(r);
  } catch (e) { error = e.message; }
  if (!isLatest()) return null;
  const l = VOICE_LANGS.find(x => x.code === choice?.language);
  if (!l) {  // the list still has the old voices: back to their language
    $(sel + 'lang').value = voiceLang($(sel).value) || '';
    return error || null;
  }
  $(sel + 'lang').value = l.code;
  const details = Object.fromEntries((l.voice_details || []).map(d => [d.id, d]));
  $(sel).innerHTML = l.voices.map(v => `<option value="${esc(v)}"${v === choice.voice ? ' selected' : ''}>${
    esc(details[v] ? voiceLabel(details[v]) : v)}</option>`).join('');
  return '';
}
// The voice in a picker, once the server has said which one it is.
async function pickedVoice(sel) {
  for (let ask; ask !== ASKED[sel];) { ask = ASKED[sel]; await ask?.shown; }
  return $(sel).value;
}
function setVoiceLanguages(langs) {
  const keep = Object.fromEntries(PICKERS.map(s => [s, $(s).value]));  // a refresh after installing keeps choices
  VOICE_LANGS = langs || [];
  let start = 'en';
  try { start = localStorage.getItem('ebookAudioVoiceLang') || (LANG.startsWith('zh') ? 'zh' : 'en'); } catch (e) { /* */ }
  PICKERS.forEach(s => {
    const name = { en: t('voice_lang.en'), zh: t('voice_lang.zh') };
    $(s + 'lang').innerHTML = VOICE_LANGS.map(l => `<option value="${l.code}">${esc(name[l.code] || l.code)}</option>`).join('');
    setVoice(s, voiceLang(keep[s]) || start, keep[s]);
  });
}
document.querySelectorAll('.vlang').forEach(el => el.onchange = async () => {
  const error = await setVoice(el.dataset.for, el.value);
  if (error) alert(error);
  if (error !== '') return;
  try { localStorage.setItem('ebookAudioVoiceLang', el.value); } catch (e) { /* this visit */ }
  $(el.dataset.for).dispatchEvent(new Event('change'));
});
PICKERS.forEach(s => $(s).addEventListener('change', () => {
  delete ASKED[s];  // picked by hand: a late answer doesn't replace it
  try { localStorage.setItem('ebookAudioVoices', JSON.stringify({ ...savedVoices(), [voiceLang($(s).value)]: $(s).value })); }
  catch (e) { /* not remembered */ }
}));

// The TTS backend (D-045): which speech engine converts. Fixed by --tts / EPUB2EAR_TTS, the dropdown is
// disabled and says so. A switch reloads the voice lists and the engine's asset boxes (D-052).
async function ttsBackend(choice) {
  const r = choice
    ? await fetch(`${API}/settings/tts`, { method: 'PUT', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ backend: choice }) })
    : await fetch(`${API}/settings/tts`);
  const ok = r.ok, s = ok ? await r.json() : await (await fetch(`${API}/settings/tts`)).json();
  const pick = $('#ttsbackend');
  // A backend that can't be used now (Azure without its key, D-048) is listed but disabled, with the reason.
  pick.innerHTML = s.backends.map(b => `<option value="${esc(b.id)}"${b.available === false && b.id !== s.backend
    ? ` disabled title="${esc(b.reason || '')}"` : ''}>${esc(b.available === false
    ? t('tts.not_set_up', { name: b.name }) : b.name)}</option>`).join('');
  pick.value = s.backend;
  ttsBackend.current = s.backend;
  pick.disabled = !!s.fixed_by;
  $('#ttsstate').classList.toggle('err', !ok);
  $('#ttsstate').textContent = !ok ? await errText(r) : s.fixed_by ? t('tts.fixed', { by: s.fixed_by }) : '';
  // An engine's note (Azure: privacy, cost, the two variables) shows while it is picked and while it isn't set up.
  const notes = s.backends.filter(b => b.note_key && (b.id === s.backend || b.available === false));
  $('#ttsnote').hidden = !notes.length;
  $('#ttsnote').textContent = notes.map(b => t(b.note_key)).join(' ');
  showAssets('#assets', [s.backend]);
  if (choice && ok) loadInfo();
}
$('#ttsbackend').onchange = () => ttsBackend($('#ttsbackend').value);

// What the OCR engines and the speech engine in use let the user manage (D-052, D-056): one box per asset group from
// /engines/{id}/assets, the same code for every owner. A "download" group has Download / Delete and progress per row;
// a "toggle" group a tick per row, with ▶ to hear the voice first. Texts are i18n keys the owner names. Each owner has
// its own boxes, refresh timer and error, so a slow delete in one never holds up or redraws another.
const OWNERS = {};  // id -> {id, url, box, groups, have, err, errId, asked, timer}
let OCR_ASSETS = {};  // scan language -> the owner of its OCR engine, from /info
const ocrOwners = () => [...new Set(Object.values(OCR_ASSETS))];
// Show exactly these owners in the element `sel`, and refresh them.
function showAssets(sel, ids) {
  const parent = $(sel);
  Object.values(OWNERS).filter(o => o.box.parentElement === parent && !ids.includes(o.id)).forEach(o => {
    clearTimeout(o.timer);
    o.box.remove();
    delete OWNERS[o.id];
  });
  ids.forEach(id => {
    OWNERS[id] ||= { id, url: `${API}/engines/${encodeURIComponent(id)}/assets`, groups: [], err: '', errId: '', asked: 0,
                     box: parent.appendChild(document.createElement('div')) };
    refreshAssets(OWNERS[id]);
  });
}
async function refreshAssets(o) {
  clearTimeout(o.timer);
  const asked = ++o.asked;
  const r = await fetch(o.url);
  if (!r.ok) return;
  const s = await r.json();
  if (asked !== o.asked || OWNERS[o.id] !== o) return;  // asked again since, or another engine was picked
  o.groups = s.groups;
  drawAssets(o);
  if (o.groups.some(g => g.assets.some(a => a.installing || a.removing))) o.timer = setTimeout(() => refreshAssets(o), 1500);
  const have = o.groups.flatMap(g => g.assets.filter(a => a.installed).map(a => a.id)).join(',');
  const changed = o.have !== undefined && o.have !== have;
  o.have = have;
  if (changed && o.id === ttsBackend.current) loadInfo();  // the voice lists follow what is installed or ticked
  ocrHint();
}
async function changeAsset(o, method, id) {
  o.err = '';
  o.asked++;  // an answer from before the click must not redraw the row
  clearTimeout(o.timer);
  o.timer = setTimeout(() => refreshAssets(o), 1500);  // a delete can take minutes: show its state meanwhile
  const r = await fetch(`${o.url}/${encodeURIComponent(id)}`, { method });
  if (!r.ok) { o.err = await errText(r); o.errId = id; }
  if (OWNERS[o.id] === o) refreshAssets(o);
}
function drawAssets(o) {
  const { groups, err, box } = o;
  const busy = groups.some(g => g.assets.some(a => a.installing));
  const mb = (n) => Math.round(n / 1e6);
  const label = (a) => a.voice ? voiceLabel(a.voice) : t(a.label_key, a.label_params);
  const downloadRow = (a) => {
    const facts = a.facts.map(f => esc(f.key ? t(f.key, f.params) : f.text)).filter(Boolean);
    if (a.link) facts.push(`<a href="${esc(a.link)}" target="_blank" rel="noopener">${esc(t(a.link_key))}</a>`);
    // Hugging Face's xet transfer writes the file only at the end, so a count is shown only when there is one.
    const doing = a.status_key ? t(a.status_key, a.status_params) : '';
    const act = a.installing
      ? `<span class="muted">${esc(doing)} ${esc(a.done_bytes ? t('assets.downloading', { done: mb(a.done_bytes), total: mb(a.total_bytes) })
        : t('assets.downloading_start'))}</span>`
      : a.removing ? `<span class="muted">${esc(doing || t('assets.deleting'))}</span>`
      : a.installed ? (a.deletable ? `<button type="button" data-del="${esc(a.id)}"${a.in_use ? ' disabled' : ''}>${
        esc(t('assets.delete'))}</button>` : '')
      : a.installable ? `<button type="button" data-get="${esc(a.id)}"${busy ? ' disabled' : ''}>${
        esc(t('assets.download'))}</button>` : '';
    const sub = facts.length ? `<br><span class="muted">${facts.join(' · ')}</span>` : '';
    const e = a.error ? `<div class="err">${esc(a.error)}</div>` : '';
    return `<div class="row"><span class="pvname">${esc(label(a))}${sub}${e}</span>${act}</div>`;
  };
  const toggleRow = (a) => `<div class="row"><label class="pvname"><input type="checkbox" data-tick="${esc(a.id)}"${
    a.installed ? ' checked' : ''}> ${esc(label(a))}</label>${a.hearable ? `<button type="button" class="hear" data-voice="${
    esc(a.id)}" title="${esc(t('form.hear'))}">▶</button>` : ''}</div>`;
  const langName = { en: t('voice_lang.en'), zh: t('voice_lang.zh') };
  const rows = (g) => [...new Set(g.assets.map(a => a.language))].map(lang => {
    const of = g.assets.filter(a => a.language === lang).map(g.kind === 'toggle' ? toggleRow : downloadRow).join('');
    return (lang ? `<h3>${esc(langName[lang] || lang)}</h3>` : '') + of;
  }).join('');
  // A refusal shows in the box of the row it was about.
  const errIn = err && (groups.find(g => g.assets.some(a => a.id === o.errId)) || groups[0])?.id;
  if (err && !errIn) { o.err = ''; alert(err); }
  box.innerHTML = groups.map(g => `<h2>${esc(t(g.title_key))}</h2><div class="card settings">
    <div class="muted">${esc(t(g.about_key))}</div>
    ${g.id === errIn ? `<div class="err">${esc(err)}</div>`
      : g.status_key ? `<div class="muted">${esc(t(g.status_key, g.status_params))}</div>` : ''}
    <div class="assetrows">${rows(g)}</div></div>`).join('');
  box.querySelectorAll('[data-get]').forEach(b => b.onclick = () => changeAsset(o, 'POST', b.dataset.get));
  box.querySelectorAll('[data-del]').forEach(b => b.onclick = () => {
    const g = groups.find(x => x.assets.some(a => a.id === b.dataset.del));
    if (g.confirm_delete_key && !confirm(t(g.confirm_delete_key, { id: b.dataset.del }))) return;
    b.disabled = true;
    b.textContent = t('assets.deleting');
    changeAsset(o, 'DELETE', b.dataset.del);
  });
  box.querySelectorAll('[data-tick]').forEach(c => c.onchange = () => changeAsset(o, c.checked ? 'POST' : 'DELETE', c.dataset.tick));
  box.querySelectorAll('.hear').forEach(b => b.onclick = () => hear(b));
}

// Under the Clean form: a PDF in a scan language whose OCR engine is missing (or still installing), from the rows
// Settings shows (D-055). A language without an owner in /info (English) has nothing to install there.
function ocrHint() {
  const pdf = /\.pdf$/i.test($('#file').files[0]?.name || ''), lang = $('#ocrlang').value;
  const row = OWNERS[OCR_ASSETS[lang]]?.groups.flatMap(g => g.assets).find(a => a.scan_languages.includes(lang));
  const language = { en: t('voice_lang.en'), zh: t('voice_lang.zh') }[lang] || lang;
  const text = !row || !pdf || $('#ocr').value === 'never' || row.installed ? ''
    : row.installing ? t('ocr.installing', { language }) : t('ocr.missing', { language });
  $('#ocrassethinttext').textContent = text;
  $('#ocrassethint').hidden = !text;
}
$('#ocrassetopen').onclick = () => openSettings();

// ---------------- the phone's address: the QR code can show any of the PC's addresses, or one typed by hand
let addrs = [];  // [{address, adapter, url, pair_url, qr_svg}], the default first
function pickAddress(i) {
  const a = addrs[i];
  $('#url').textContent = a.url;
  $('#qr').innerHTML = a.qr_svg || '';
  $('#addrs').innerHTML = addrs.map((x, k) => `<button type="button" class="addr${k === i ? ' on' : ''}" data-k="${k}"
    aria-pressed="${k === i}">${esc(x.address)} <span class="muted">${k === 0 && x.adapter !== 'typed' ? `${t('addr.default')} · ` : ''}${esc(x.adapter || t('addr.other'))}</span></button>`).join('');
  document.querySelectorAll('#addrs .addr').forEach(b => b.onclick = () => pickAddress(+b.dataset.k));
  try {
    localStorage.setItem('ebookAudioAddress', JSON.stringify(
      { url: a.url, typed: a.adapter === 'typed' ? a.typedAs : undefined }));
  } catch (e) { /* not remembered */ }
}
async function addTyped(text) {
  const r = await fetch(`${API}/qr?address=${encodeURIComponent(text)}`);
  if (!r.ok) { formMsg('#addrmsg', await errText(r), true); return false; }
  addrs = addrs.filter(a => a.adapter !== 'typed');  // one typed address at a time
  addrs.push({ ...(await r.json()), typedAs: text });
  return true;
}
$('#addrform').onsubmit = async (e) => {
  e.preventDefault();
  formMsg('#addrmsg', '');
  if (await addTyped($('#addrin').value)) { pickAddress(addrs.length - 1); $('#addrin').value = ''; }
};
const show = (id) => ['#home', '#review', '#reader'].forEach(s => $(s).style.display = s === id ? 'block' : 'none');

// ---------------- tabs: Clean | Convert | Library (kept in the URL hash, so a reload stays on the tab)
const TABS = ['clean', 'convert', 'library'];
let lastTab = 'clean';  // the tab under the Settings pop-up
function showTab() {
  const h = location.hash.slice(1);
  if (TABS.includes(h)) lastTab = h;
  const tab = TABS.includes(h) ? h : lastTab;
  document.querySelectorAll('.tabs a').forEach(a => a.classList.toggle('on', a.dataset.tab === tab));
  document.querySelectorAll('.tab').forEach(t => t.classList.toggle('on', t.id === `tab-${tab}`));
  syncSettings();
}
addEventListener('hashchange', showTab);
addEventListener('popstate', showTab);

// ---------------- Settings: a pop-up from ⚙ at the top right (D-049). It has its own history entry (#settings), so
// the browser's or the phone's Back closes it like ✕, Esc or a click outside it; a reload keeps it open.
const settingsDlg = $('#settings');
let settingsPushed = false;  // opened with the button in this visit: closing goes back one step
function syncSettings() {
  const want = location.hash === '#settings';
  if (want && !settingsDlg.open) { settingsDlg.showModal(); showAssets('#ocrassets', ocrOwners()); }
  if (!want && settingsDlg.open) { settingsDlg.close(); settingsPushed = false; }
}
function openSettings() {
  if (location.hash !== '#settings') { history.pushState(null, '', '#settings'); settingsPushed = true; }
  syncSettings();
}
function closeSettings() {
  if (settingsPushed) { history.back(); return; }  // popstate closes it
  history.replaceState(null, '', `#${lastTab}`);  // opened by a reload on #settings: no step to go back to
  syncSettings();
}
$('#settingsbtn').onclick = openSettings;
$('#settingsclose').onclick = closeSettings;
settingsDlg.addEventListener('cancel', (e) => { e.preventDefault(); closeSettings(); });  // Esc
settingsDlg.addEventListener('click', (e) => { if (e.target === settingsDlg) closeSettings(); });  // the backdrop

// ---------------- voice samples: ▶ next to every Voice list plays ~5 s of that voice (D-031)
const sampleAudio = new Audio();
let sampleBtn = null;
// A note after the button while the PC makes the sample: the first one of a session also loads the model (~20 s).
const sampleNote = document.createElement('span');
sampleNote.className = 'muted samplenote';
const resetSample = () => {
  if (sampleBtn) { sampleBtn.textContent = '▶'; sampleBtn.title = t('form.hear'); }
  sampleBtn = null; sampleNote.remove();
};
sampleAudio.onended = resetSample;
// The voice is the one picked in the list the button is next to (data-for), or its own (data-voice, Settings).
async function hear(btn) {
  const playing = sampleBtn === btn;
  sampleAudio.pause(); sampleAudio.removeAttribute('src'); resetSample();
  if (playing) return;  // a second click stops it, also while it is being prepared
  sampleBtn = btn; btn.textContent = '…'; btn.title = t('sample.cancel');
  sampleNote.textContent = t('sample.preparing');
  btn.after(sampleNote);
  const voice = btn.dataset.voice || $(btn.dataset.for).value;
  sampleAudio.src = `${API}/voices/${encodeURIComponent(voice)}/sample`;
  try {
    await sampleAudio.play();
    if (sampleBtn === btn) { btn.textContent = '■'; btn.title = t('sample.stop'); sampleNote.remove(); loadSamples(); }
  } catch (e) {
    if (sampleBtn !== btn || e.name === 'AbortError') return;  // cancelled, or another sample was asked for
    resetSample(); alert(t('sample.error'));
  }
}
document.querySelectorAll('.hear').forEach(btn => btn.onclick = () => hear(btn));

// Voice samples kept on the PC, with a Delete button (in the Speech engine box).
async function loadSamples() {
  try {
    const s = await getJSON('/voices/samples');
    // one decimal, like the app's Settings: "0.0 KB" when there are none
    const size = s.bytes < 1e6 ? `${(s.bytes / 1e3).toFixed(1)} KB` : `${(s.bytes / 1e6).toFixed(1)} MB`;
    $('#samplesinfo').textContent = t('samples.saved', { size });
    $('#samplesdel').disabled = !s.count;
  } catch (e) { $('#samplesinfo').textContent = ''; }
}
$('#samplesdel').onclick = async () => {
  const r = await fetch(`${API}/voices/samples`, { method: 'DELETE' });
  if (r.ok) loadSamples();
};
const goTab = (tab) => { show('#home'); location.hash = tab; showTab(); };

async function loadBooks() {
  const r = await fetch(`${API}/books`);
  if (!r.ok) throw new Error(`GET /books: ${r.status}`);  // not "No books yet.": refresh() tries again
  const books = await r.json();
  $('#books').innerHTML = books.length ? books.map(b => `
    <div class="book" data-id="${b.id}">
      ${b.cover ? `<img class="cover" src="${API}/books/${b.id}/files/${b.cover}">` : `<div class="cover"></div>`}
      <div class="t">${esc(b.title)}</div>
      <div class="muted">${esc(b.author||'')}<br>${fmt(b.duration_ms)} · ${t('library.chapters', { n: b.chapters_total && b.chapters < b.chapters_total ? t('library.of', { n: b.chapters, total: b.chapters_total }) : b.chapters })}${b.converting ? ` · ${t('library.converting')}` : ''}</div>
    </div>`).join('') : `<div class="muted">${t('library.empty')}</div>`;
  document.querySelectorAll('.book').forEach(el => el.onclick = () => openBook(el.dataset.id));
}

const draftStatus = (s) => ({ [DRAFT.CLEANING]: t('status.cleaning'), [DRAFT.REVIEW]: t('status.review'),
  [DRAFT.QUEUED]: t('status.queued'), [DRAFT.CONVERTING]: t('status.converting'), [DRAFT.DONE]: t('status.done'),
  [DRAFT.ERROR]: t('status.error') })[s] || s;
const jobStatus = (s) => ({ [JOB.QUEUED]: t('job.queued'), [JOB.RUNNING]: t('job.running'), [JOB.DONE]: t('job.done'),
  [JOB.ERROR]: t('job.error'), [JOB.CANCELLED]: t('job.cancelled') })[s] || s;

let DRAFTS = [];

// A draft is on the Clean page while it is cleaning (or failed to); once cleaned it waits on the Convert page
// (D-049), under "Ready to convert" until approved, then under "Converting & converted". The server says which.
function renderDrafts(drafts) {
  DRAFTS = drafts;
  const at = (stage) => drafts.filter(d => d.stage === stage), ready = at(STAGE.READY);
  draftList('#drafts', at(STAGE.CLEANING), t('clean.empty'));
  draftList('#ready', ready, t('convert.ready_empty'));
  draftList('#approved', at(STAGE.CONVERTING), t('convert.approved_empty'));
  $('#readycount').textContent = ready.length;
  $('#readycount').hidden = !ready.length;
  document.querySelectorAll('[data-convert]').forEach(el => el.onclick = () => quickConvert(el.dataset.convert, el));
  document.querySelectorAll('[data-review]').forEach(el => el.onclick = () => openReview(el.dataset.review));
  document.querySelectorAll('[data-open]').forEach(el => el.onclick = () => openBook(el.dataset.open));
  document.querySelectorAll('[data-discard]').forEach(el => el.onclick = () => discard(el.dataset.discard));
  document.querySelectorAll('[data-cancel]').forEach(el => el.onclick = () => cancelConversion(`/drafts/${el.dataset.cancel}`));
}

// Stop a conversion (D-038): the server keeps running; finished chapters and sentences are kept for a resume.
async function cancelConversion(path) {
  if (!confirm(t('confirm.cancel'))) return;
  const r = await fetch(`${API}${path}/cancel`, { method: 'POST' });
  if (!r.ok) alert(await errText(r));
  pollNow();
}

function draftList(target, drafts, empty) {
  $(target).innerHTML = drafts.length ? `<div class="card">${drafts.map(d => {
    const pct = d.total ? (100*d.done/d.total).toFixed(0) : 0;
    const info = d.chapters ? ` · ${t('draft.chapters', { n: d.chapters })}${d.checks ? ` · <b>${t('draft.checks', { n: d.checks })}</b>` : ''}` : '';
    // "converted 3 of 12" when only some chapters are in the library (D-035)
    const some = d.converted && d.converted.length && d.converted.length < d.chapters
      ? t('draft.partial', { n: d.converted.length, total: d.chapters }) : '';
    const label = some && d.status === DRAFT.DONE ? some : draftStatus(d.status) + (some ? ` · ${some}` : '');
    // the voice it is (or was) read with, once approved: a one-click Convert shows what it used
    const voice = d.stage === STAGE.CONVERTING && d.voice ? ` · ${esc(d.voice)}` : '';
    const can = d.actions;
    const btns = [
      // every chapter already in the library: nothing new to convert; Review can convert them again
      d.stage === STAGE.READY ? `<button class="primary" data-convert="${d.id}"${can.convert ? ''
        : ` disabled title="${esc(t('convert.nothing_new'))}"`}>${t('btn.convert')}</button>` : '',
      can.cancel ? `<button data-cancel="${d.id}">${t('btn.cancel')}</button>` : '',
      can.review ? `<button data-review="${d.id}">${t('btn.review')}</button>` : '',
      can.listen ? `<button data-open="${d.book_id}">${t('btn.listen')}</button>` : '',
      can.discard ? `<button data-discard="${d.id}">${t('btn.discard')}</button>` : '',
    ].join(' ');
    return `<div class="job"><div class="row" style="justify-content:space-between"><b>${esc(d.file)}</b>
        <span class="muted">${label}${info}${voice}</span></div>
      <div class="row" style="justify-content:space-between"><span class="muted ${d.error?'err':''}">${esc(d.error || d.message)}</span><span>${btns}</span></div>
      ${d.status === DRAFT.CLEANING && d.total ? `<div class="bar"><div style="width:${pct}%"></div></div>` : ''}</div>`;
  }).join('')}</div>` : `<div class="muted">${empty}</div>`;
}

// Convert from "Ready to convert" in one click (D-049): the voice and speed of the Convert page's picker, the server's
// default chapters. The server swaps a voice of the other language for the book's own (D-043). Review picks anything else.
async function quickConvert(id, btn) {
  const d = DRAFTS.find(x => x.id === id);
  if (!d) return;
  btn.disabled = true;
  const [speed, voice] = [+$('#stdspeed').value, await pickedVoice('#stdvoice')];
  if ((d.converted || []).length) {  // chapters already in the library stay: warn when the voice would differ
    const det = await getJSON(`/drafts/${id}`);
    if (det.book_voice && (voice !== det.book_voice || speed !== det.book_speed)
        && !confirm(t('confirm.mix', { voice: det.book_voice, speed: det.book_speed }))) { btn.disabled = false; return; }
  }
  const body = JSON.stringify({ voice, speed, chapters: d.default_chapters });
  const r = await fetch(`${API}/drafts/${id}/approve`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body });
  if (!r.ok) { btn.disabled = false; alert(await errText(r)); }
  pollNow();
}

// What the library depends on (D-072): each job's status, and how many chapters each draft has in the library.
// Not a job's `done`: it counts sentences, so the library would load again on nearly every refresh.
function librarySig(jobs, drafts) {
  return JSON.stringify([jobs.map(j => [j.id, j.status]), drafts.map(d => [d.id, (d.converted || []).length])]);
}

let lastLibrarySig = null;  // librarySig when the library was last loaded. null: not loaded yet, so it loads without jobs too
const pollNow = () => refresh();  // one extra refresh; the 2 s interval keeps running
async function refresh() {
  try {
    const [jobs, drafts] = await Promise.all([getJSON('/jobs'), getJSON('/drafts')]);
    renderDrafts(drafts);
    const shown = jobs.filter(j => j.visible);
    $('#jobs').innerHTML = shown.length ? `<div class="card">${shown.map(j => {
      const pct = j.total ? (100*j.done/j.total).toFixed(1) : 0;
      const stop = j.actions.cancel ? `<button data-canceljob="${j.id}">${t('btn.cancel')}</button>` : '';
      return `<div class="job"><div class="row" style="justify-content:space-between"><b>${esc(j.file)}</b><span class="muted">${jobStatus(j.status)}${j.total?` · ${t('job.progress', { done: j.done, total: j.total, pct })}`:''}</span></div>
        <div class="row" style="justify-content:space-between"><span class="muted">${esc(j.error || j.message)}</span><span>${stop}</span></div>${j.status === JOB.RUNNING ? `<div class="bar"><div style="width:${pct}%"></div></div>`:''}</div>`;
    }).join('')}</div>` : `<div class="muted">${t('job.empty')}</div>`;
    document.querySelectorAll('[data-canceljob]').forEach(el => el.onclick = () => cancelConversion(`/jobs/${el.dataset.canceljob}`));
    const sig = librarySig(jobs, drafts);
    if (sig !== lastLibrarySig) { await loadBooks(); lastLibrarySig = sig; }  // only once loaded: a failure is tried again
  } catch (e) { /* server restarting: try again on the next tick */ }
}

// Each form reports under itself (not in a pop-up), so a slow reply can't look like it came from the other page.
function formMsg(sel, text, isError = false) { $(sel).textContent = text; $(sel).classList.toggle('err', isError); }

// Upload a book to clean; used by the Clean form and by "Clean it now?" on the Convert page.
async function cleanUpload(file, voice, speed, auto, ocr, ocrLang) {
  const fd = new FormData();
  fd.append('file', file);
  fd.append('voice', voice);
  fd.append('speed', speed);
  fd.append('auto', auto);
  fd.append('ocr', ocr);
  fd.append('ocr_lang', ocrLang);
  const r = await fetch(`${API}/drafts`, { method: 'POST', body: fd });
  return r.ok ? null : await errText(r);
}

// The voice shows only for "convert right after cleaning"; otherwise it is picked on the Convert page (D-049).
// Hidden, it still goes with the upload (the API checks it) as the remembered voice.
$('#auto').onchange = () => {
  $('#go').textContent = $('#auto').checked ? t('clean.go_auto') : t('clean.go');
  $('#autovoice').hidden = !$('#auto').checked;
};
$('#form').onsubmit = async (e) => {
  e.preventDefault();
  const file = $('#file').files[0];
  $('#go').disabled = true;
  formMsg('#cleanmsg', t('msg.uploading', { name: file.name }));
  const err = await cleanUpload(file, await pickedVoice('#voice'), $('#speed').value, $('#auto').checked, $('#ocr').value,
                                $('#ocrlang').value);
  $('#go').disabled = false;
  if (err) { formMsg('#cleanmsg', err, true); return; }
  formMsg('#cleanmsg', $('#auto').checked ? t('msg.uploaded_auto', { name: file.name }) : t('msg.uploaded', { name: file.name }));
  $('#file').value = ''; ocrForFile();
  pollNow();
};
// The scan language starts as the page's language: a Chinese page most likely gets Chinese scans (D-054).
const ocrLangDefault = () => (LANG.startsWith('zh') ? 'zh' : 'en');
// OCR only means something for a PDF: greyed out otherwise, with the reason shown. The scan language too, and
// also with OCR set to Never.
function ocrForFile() {
  const pdf = /\.pdf$/i.test($('#file').files[0]?.name || '');
  $('#ocr').disabled = !pdf;
  $('#ocrlang').disabled = !pdf || $('#ocr').value === 'never';
  $('#ocrhint').textContent = pdf ? '' : t('ocr.hint');
  ocrHint();
}
$('#file').onchange = () => { ocrForFile(); formMsg('#cleanmsg', ''); };
$('#ocr').onchange = ocrForFile;
$('#ocrlang').onchange = ocrHint;

$('#stdform').onsubmit = async (e) => {
  e.preventDefault();
  const file = $('#stdfile').files[0];
  $('#stdgo').disabled = true;
  formMsg('#stdmsg', t('msg.uploading', { name: file.name }));
  const [speed, voice] = [$('#stdspeed').value, await pickedVoice('#stdvoice')];
  const fd = new FormData();
  fd.append('file', file);
  fd.append('voice', voice);
  fd.append('speed', speed);
  const r = await fetch(`${API}/drafts/cleaned`, { method: 'POST', body: fd });
  $('#stdgo').disabled = false;
  if (r.ok) {
    formMsg('#stdmsg', t('msg.converting', { name: file.name }));
    $('#stdfile').value = ''; pollNow(); return;
  }
  const err = await readError(r);
  // An original book on this page: offer to clean it instead of only refusing (D-032 follow-up).
  if (err.code === NOT_CLEANED && /\.(epub|azw3|mobi|pdf|txt)$/i.test(file.name)) {
    formMsg('#stdmsg', t('msg.not_cleaned', { name: file.name }), true);
    if (confirm(t('confirm.clean', { name: file.name }))) {
      formMsg('#stdmsg', t('msg.uploading_clean', { name: file.name }));
      const cleanErr = await cleanUpload(file, voice, speed, false, 'auto', ocrLangDefault());
      if (cleanErr) { formMsg('#stdmsg', cleanErr, true); return; }
      formMsg('#stdmsg', ''); $('#stdfile').value = '';
      goTab('clean'); formMsg('#cleanmsg', t('msg.uploaded', { name: file.name })); pollNow();
    }
    return;
  }
  formMsg('#stdmsg', err.text, true);
};
$('#stdfile').onchange = () => formMsg('#stdmsg', '');

async function discard(id) {
  if (!confirm(t('confirm.discard'))) return false;
  const r = await fetch(`${API}/drafts/${id}`, { method: 'DELETE' });
  if (!r.ok) { alert(await errText(r)); return false; }
  return true;
}

// ---------------- review a cleaned book before converting
let draft = null;
const list = (items) => `<ul>${items.map(t => `<li>${esc(t)}</li>`).join('')}</ul>`;

async function openReview(id) {
  const opened = await getJSON(`/drafts/${id}`), rep = opened.report;
  // Chapters added to a library book start on the voice and speed the server gives (D-035, D-057). Otherwise they
  // start on the Convert page's picker (D-049), which the Convert button would use too; when its voice speaks another
  // language than the book (D-043), on this browser's last voice for the book's language.
  const std = await pickedVoice('#stdvoice');
  await setVoice('#rvvoice', rep.language || voiceLang(std) || 'en', opened.start_voice, std);
  draft = opened;
  show('#review'); window.scrollTo(0, 0);
  $('#rvtitle').textContent = draft.file;
  $('#rvmethod').textContent = rep.method;
  $('#rvspeed').value = draft.start_speed || $('#stdspeed').value;
  $('#rvdownload').href = `${API}/drafts/${id}/std.epub`;
  $('#rvchecks').innerHTML = rep.checks.length
    ? `<div class="card checks"><b>${t('review.checks', { n: rep.checks.length })}</b>${list(rep.checks)}</div>` : '';
  // Ticked by default: the same chapters the Convert button would take.
  const conv = new Set(draft.converted || []), ticked = new Set(draft.default_chapters);
  $('#rvchapters').innerHTML = rep.chapters.map(([title, n], i) => {
    const on = ticked.has(i + 1);
    return `<div data-i="${i}"><input type="checkbox" class="pick" data-n="${i+1}"${on ? ' checked' : ''} aria-label="${esc(t('review.pick_aria', { n: i + 1 }))}"> `
      + `${i+1}. ${esc(title)} <span class="muted">${t('review.chars', { n: n.toLocaleString() })}</span>${conv.has(i + 1) ? ` <span class="ok">${t('review.converted')}</span>` : ''}</div>`;
  }).join('');
  document.querySelectorAll('#rvchapters div').forEach(el => el.onclick = () => reviewChapter(+el.dataset.i));
  document.querySelectorAll('#rvchapters input.pick').forEach(cb => {
    cb.onclick = e => e.stopPropagation();  // ticking doesn't open the chapter
    cb.onchange = updatePick;
  });
  updatePick();
  const more = [
    [t('review.removed'), rep.removed.map(([why, text]) => `${why}: ${text}`)],
    [t('review.toc_ignored'), rep.unconfirmed],
    [t('review.notes'), rep.notes],
  ].filter(([, items]) => items.length);
  $('#rvmore').innerHTML = more.map(([title, items]) =>
    `<details class="card" style="margin-top:10px"><summary>${esc(t('review.count', { title, n: items.length }))}</summary>${list(items)}</details>`).join('');
  if (rep.chapters.length) reviewChapter(0);
}

async function reviewChapter(i) {
  document.querySelectorAll('#rvchapters div').forEach((el, k) => el.classList.toggle('on', k === i));
  const r = await fetch(`${API}/drafts/${draft.id}/chapters/${i}`);
  if (!r.ok) { $('#rvtext').textContent = await errText(r); return; }
  const ch = await r.json();
  $('#rvtext').innerHTML = `<h3>${esc(ch.title)}</h3>` + ch.paragraphs.map(p => `<p>${esc(p)}</p>`).join('');
}

const picked = () => [...document.querySelectorAll('#rvchapters input.pick')].filter(cb => cb.checked).map(cb => +cb.dataset.n);

function updatePick() {
  if (!draft) return;
  const all = draft.report.chapters.length, n = picked().length;
  const btn = $('#rvapprove');
  btn.disabled = !n || !draft.actions.approve;
  btn.textContent = n === all ? (draft.status === DRAFT.DONE ? t('review.approve_all_again') : t('review.approve_all'))
    : t(n === 1 ? 'review.approve_one' : 'review.approve_many', { n });
  // Warn when new chapters would be read in another voice than the ones already in the book.
  const kept = (draft.converted || []).filter(k => !picked().includes(k)).length;
  const mix = kept && draft.book_voice
    && ($('#rvvoice').value !== draft.book_voice || +$('#rvspeed').value !== draft.book_speed);
  $('#rvmix').hidden = !mix;
  if (mix) $('#rvmix').textContent = t('review.mix', { voice: draft.book_voice, speed: draft.book_speed });
}
$('#rvvoice').addEventListener('change', updatePick);
$('#rvspeed').addEventListener('input', updatePick);
const setPicks = (want) => (e) => {
  e.preventDefault();
  const conv = new Set(draft.converted || []);
  document.querySelectorAll('#rvchapters input.pick').forEach(cb => cb.checked = want(+cb.dataset.n, conv));
  updatePick();
};
$('#rvall').onclick = setPicks(() => true);
$('#rvnone').onclick = setPicks(() => false);
$('#rvnew').onclick = setPicks((n, conv) => !conv.has(n));

$('#rvback').onclick = () => { show('#home'); draft = null; };
$('#rvapprove').onclick = async () => {
  const voice = await pickedVoice('#rvvoice');
  const body = JSON.stringify({ voice, speed: +$('#rvspeed').value, chapters: picked() });
  const r = await fetch(`${API}/drafts/${draft.id}/approve`,
                        { method: 'POST', headers: { 'Content-Type': 'application/json' }, body });
  if (!r.ok) { alert(await errText(r)); return; }
  goTab('convert'); draft = null;  // the approved book now waits on the Convert page
};
$('#rvupload').onclick = () => $('#rvfile').click();
$('#rvfile').onchange = async () => {
  const fd = new FormData();
  fd.append('file', $('#rvfile').files[0]);
  $('#rvfile').value = '';
  const r = await fetch(`${API}/drafts/${draft.id}/std.epub`, { method: 'PUT', body: fd });
  if (!r.ok) { alert(await errText(r)); return; }
  openReview(draft.id);
};
$('#rvdiscard').onclick = async () => { if (await discard(draft.id)) { show('#home'); draft = null; } };

// ---------------- reader with sentence sync
let book = null, chIdx = 0, starts = [], spans = [], cur = -1;
const audio = $('#audio');

async function openBook(id) {
  book = await getJSON(`/books/${id}`);
  show('#reader'); $('#player').hidden = false;
  $('#rtitle').textContent = book.title; $('#rauthor').textContent = book.author || '';
  const n = book.chapters.length, total = book.chapters_total;
  $('#rdownload').hidden = !n;
  $('#rdownload').href = `${API}/books/${book.id}/download`;
  $('#rdownloadtext').textContent = total && n < total ? t('reader.download_some', { n, total }) : t('reader.download_all');
  $('#chapters').innerHTML = book.chapters.map((c, i) => `<div data-i="${i}">${c.number}. ${esc(c.title)} <span class="muted">${fmt(c.duration_ms)}</span>`
    + `<a class="dl" href="${API}/books/${esc(book.id)}/files/${esc(c.audio)}?download=1" download title="${esc(t('reader.download'))}" aria-label="${esc(t('reader.download_aria', { title: c.title }))}">⬇</a></div>`).join('');
  document.querySelectorAll('#chapters div').forEach(el => el.onclick = () => loadChapter(+el.dataset.i, 0, true));
  document.querySelectorAll('#chapters a.dl').forEach(a => a.onclick = e => e.stopPropagation());  // download only, no chapter switch
  loadChapter(0, 0, false);
}

function loadChapter(i, atMs, play) {
  chIdx = i; const ch = book.chapters[i];
  document.querySelectorAll('#chapters div').forEach((el, k) => el.classList.toggle('on', k === i));
  $('#nowch').textContent = ch.title;
  const paras = [];
  for (const s of ch.sentences) (paras[s.p] ||= []).push(s);
  const gap = book.language === 'zh' ? '' : ' ';  // Chinese sentences follow each other with no space (D-042)
  $('#text').innerHTML = paras.filter(Boolean).map(p => `<p>${p.map(s => `<span data-i="${s.i}">${esc(s.text)}</span>`).join(gap)}</p>`).join('');
  spans = [...document.querySelectorAll('#text span')];
  spans.forEach(el => el.onclick = () => { audio.currentTime = ch.sentences[+el.dataset.i].start_ms / 1000; audio.play(); });
  starts = ch.sentences.map(s => s.start_ms); cur = -1;
  audio.src = `${API}/books/${book.id}/files/${ch.audio}`;
  audio.playbackRate = +$('#rate').value;
  audio.onloadedmetadata = () => { audio.currentTime = atMs / 1000; if (play) audio.play(); };
}

// Binary search: last sentence with start_ms <= t
function sentenceAt(t) {
  let lo = 0, hi = starts.length - 1, ans = 0;
  while (lo <= hi) { const mid = (lo + hi) >> 1; if (starts[mid] <= t) { ans = mid; lo = mid + 1; } else hi = mid - 1; }
  return ans;
}

let userScrollUntil = 0;
addEventListener('wheel', () => userScrollUntil = Date.now() + 4000, { passive: true });
addEventListener('touchmove', () => userScrollUntil = Date.now() + 4000, { passive: true });

function tick() {
  if (book && spans.length) {
    const i = sentenceAt(audio.currentTime * 1000);
    if (i !== cur) {
      spans[cur]?.classList.remove('cur'); spans[i].classList.add('cur'); cur = i;
      if (Date.now() > userScrollUntil) spans[i].scrollIntoView({ block: 'center', behavior: 'smooth' });
    }
  }
  requestAnimationFrame(tick);
}
requestAnimationFrame(tick);

// Sentence buttons, the same rules as the Android app (android/.../SentenceSync.kt): "previous" restarts the current
// sentence when more than 1.5 s into it, else goes to the one before; "next" does nothing on the last sentence.
const RESTART_MS = 1500;
function seekMs(ms) { audio.currentTime = ms / 1000; if (audio.paused) audio.play(); }
$('#prevs').onclick = () => {
  if (!starts.length) return;
  const t = audio.currentTime * 1000, i = sentenceAt(t);
  seekMs(t - starts[i] > RESTART_MS || i === 0 ? starts[i] : starts[i - 1]);
};
$('#nexts').onclick = () => {
  if (!starts.length) return;
  const i = sentenceAt(audio.currentTime * 1000);
  if (i + 1 < starts.length) seekMs(starts[i + 1]);
};

// Text size, remembered in this browser (12–32 px, steps of 2, like the app).
const TEXT_SIZE = { min: 12, max: 32, step: 2, def: 18 };
function textSize() {
  try { return Math.min(TEXT_SIZE.max, Math.max(TEXT_SIZE.min, +localStorage.getItem('textSize') || TEXT_SIZE.def)); }
  catch (e) { return TEXT_SIZE.def; }
}
function setTextSize(px) {
  px = Math.min(TEXT_SIZE.max, Math.max(TEXT_SIZE.min, px));
  try { localStorage.setItem('textSize', px); } catch (e) { /* private mode: not remembered */ }
  $('#text').style.setProperty('--text-size', px + 'px');
  $('#smaller').disabled = px <= TEXT_SIZE.min; $('#larger').disabled = px >= TEXT_SIZE.max;
}
$('#smaller').onclick = () => setTextSize(textSize() - TEXT_SIZE.step);
$('#larger').onclick = () => setTextSize(textSize() + TEXT_SIZE.step);
setTextSize(textSize());

audio.onended = () => { if (chIdx + 1 < book.chapters.length) loadChapter(chIdx + 1, 0, true); };
$('#rate').onchange = () => audio.playbackRate = +$('#rate').value;
$('#back').onclick = () => { audio.pause(); goTab('library'); $('#player').hidden = true; book = null; };

showTab();
Promise.all([loadStrings(), openSession()]).then(() => {
  $('#ocrlang').value = ocrLangDefault(); ocrForFile(); loadInfo(); ttsBackend(); loadSamples(); refresh(); setInterval(refresh, 2000);
});
