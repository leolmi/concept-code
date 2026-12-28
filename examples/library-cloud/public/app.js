// Le schermate (Module:Interazione) nel layout "Classico". Ogni schermata ha il suo indirizzo dopo `#`.
const screen = document.getElementById('screen');
const bar = document.getElementById('bar');
const toastBox = document.getElementById('toast');
const GENRES = ['romanzo', 'saggio', 'poesia', 'ragazzi', 'altro'];

// ---------------------------------------------------------------- mattoni

function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k in el && k !== 'list') el[k] = v;
    else el.setAttribute(k, v);
  }
  el.append(...solid(children));
  return el;
}
const solid = (nodes) => nodes.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false);

const link = (hash, label) => h('a', { href: hash }, label);
const soft = (...c) => h('span', { className: 'soft' }, ...c);
const alarm = (label) => h('p', { className: 'alarm' }, label);
const head = (title, ...details) => h('div', { className: 'head' }, h('h1', {}, title), details.filter(Boolean).map((d) => soft(d)));
const fullName = (p) => `${p.name} ${p.surname}`;
const date = (d) => d.split('-').reverse().join('/');
const euro = (cents) => `${Math.floor(cents / 100)},${String(cents % 100).padStart(2, '0')} €`;

let toastTimer;
function toast(message) {
  toastBox.textContent = message;
  toastBox.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { toastBox.hidden = true; }, 5000);
}

function confirmed(message) {
  const box = document.getElementById('confirm');
  box.querySelector('p').textContent = message;
  return new Promise((resolve) => {
    let answer = false;
    for (const b of box.querySelectorAll('button')) b.onclick = () => { answer = b.value === 'yes'; box.close(); };
    box.onclose = () => resolve(answer);
    box.showModal();
  });
}

/** Una tabella; `columns`: [titolo, contenuto(riga), classe]; `go(riga)`: dove porta la scelta della riga. */
function table(columns, rows, go) {
  const body = h('tbody');
  const add = (more) => body.append(...more.map((r) => h('tr', go ? {
    className: 'go',
    onclick: (e) => { if (!e.target.closest('a, button')) location.hash = go(r); },
  } : {}, columns.map(([label, show, className = ''], i) => h('td', { className, 'data-label': label }, i === 0 && go ? link(go(r), show(r)) : show(r))))));
  add(rows);
  return { add, el: h('table', {}, h('thead', {}, h('tr', {}, columns.map(([label, , className = '']) => h('th', { className, scope: 'col' }, label)))), body) };
}

const NONE = () => h('p', { className: 'soft' }, 'Nessun risultato.');

/** Un elenco che si carica a parti (D-06): scorrendo fino in fondo, o con il pulsante. */
function longTable(columns, first, load, go) {
  if (!first.rows.length) return NONE();
  const t = table(columns, first.rows, go);
  let next = first.next;
  if (next === null) return t.el;
  let loading = false;
  const more = h('button', { type: 'button', onclick: async () => {
    if (loading) return;
    loading = true;
    try {
      const p = await load(next);
      t.add(p.rows);
      next = p.next;
      if (next === null) { watch.disconnect(); more.remove(); }
    } catch (e) { toast(e.message); }
    loading = false;
  } }, 'Mostra altri');
  const watch = new IntersectionObserver((seen) => { if (seen.some((s) => s.isIntersecting)) more.click(); });
  watch.observe(more);
  return [t.el, h('div', { className: 'pages' }, more)];
}

// ---------------------------------------------------------------- richieste

class Refused extends Error {}
class Outside extends Error {}

async function call(name, body = {}) {
  let res;
  try {
    res = await fetch(`/api/${name}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  } catch {
    throw new Refused('Collegamento non riuscito: riprova.');
  }
  if (res.status === 401) throw new Outside();
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Refused(data.refused ?? 'Qualcosa non ha funzionato: riprova.');
  return data.result;
}

// ---------------------------------------------------------------- azioni

/** Un'azione; se `blocked`, si vede non disponibile, con il motivo accanto. */
function button(label, blocked, act, props = {}) {
  if (blocked) return h('span', {}, h('button', { type: 'button', ...props, className: '', 'aria-disabled': 'true', onclick: () => toast(blocked) }, label), h('span', { className: 'why' }, blocked));
  return h('button', { type: 'button', ...props, onclick: act }, label);
}

/** Esegue un'azione e rilegge la schermata: ciò che si vede corrisponde ai dati (linguaggio §7.2). */
async function act(name, body, done) {
  if (!(await mayLeave())) return;
  try {
    const result = await call(name, body);
    if (done) await done(result);
  } catch (e) {
    if (e instanceof Outside) return start();
    toast(e.message);
  }
  await render();
}

/** Un modulo: campi, un pulsante, e il rifiuto accanto. `quiet`: una ricerca, che non è una modifica da salvare. */
function form(label, fields, submit, { quiet = false, className = 'fields' } = {}) {
  const error = h('p', { className: 'error', role: 'alert' });
  const el = h('form', {
    noValidate: true,
    oninput: () => { if (!quiet) el.dataset.dirty = '1'; },
    onsubmit: async (ev) => {
      ev.preventDefault();
      error.textContent = '';
      const send = el.querySelector('button');
      send.disabled = true;
      try {
        await submit(Object.fromEntries(new FormData(el)), () => { delete el.dataset.dirty; });
      } catch (e) {
        if (e instanceof Outside) return void start();
        if (!(e instanceof Refused)) throw e;
        error.textContent = e.message;
      } finally {
        send.disabled = false;
      }
    },
  }, h('div', { className }, fields, h('button', { className: quiet ? '' : 'main' }, label)), error);
  return el;
}

const field = (label, name, props = {}) => h('label', {}, label, h('input', { name, autocomplete: 'off', ...props }));

/** La ricerca di una schermata: mostra il risultato sotto, senza toccare il resto. */
function searchBox(label, state, show) {
  return form('Cerca', [field(label, 'search', { type: 'search', value: state.search ?? '' })], async (v) => {
    state.search = v.search;
    await show();
  }, { quiet: true });
}

/** L'azione di creazione: un pulsante a destra che apre il modulo. */
function creation(label, fields, submit) {
  const box = h('section', { className: 'card stack', hidden: true }, h('h2', {}, label), form(label, fields, submit, { className: '' }));
  const open = h('button', { type: 'button', className: 'main', onclick: () => { box.hidden = !box.hidden; if (!box.hidden) box.querySelector('input').focus(); } }, label);
  return [open, box];
}

// ---------------------------------------------------------------- modifiche non salvate

const dirty = () => screen.querySelector('form[data-dirty]') !== null;
const mayLeave = async () => !dirty() || confirmed('I dati che hai scritto e non inviato andranno persi. Continuare?');
window.addEventListener('beforeunload', (e) => { if (dirty()) e.preventDefault(); });

// ---------------------------------------------------------------- Screen:Banco

async function deskScreen() {
  const { overdue } = await call('desk');
  return ['Banco', [
    h('h1', {}, `Prestiti scaduti: ${overdue}`),
    overdue > 0 && alarm('Prestiti scaduti'),
    h('nav', { className: 'tiles' }, link('#/members', 'Elenco soci'), link('#/catalogue', 'Catalogo'), link('#/return', 'Restituzione'), link('#/overdue', 'Prestiti scaduti')),
  ]];
}

// ---------------------------------------------------------------- schermate a elenco

/** Finestra "Elenco": titolo, ricerca e creazione, tabella. `initial`: se l'elenco si vede prima di cercare. */
async function listScreen(title, state, { query, columns, go, label, create, initial = true, notice }) {
  const results = h('div');
  const load = (from) => call(query, { search: state.search, from });
  const show = async () => results.replaceChildren(...solid([longTable(columns, await load(0), load, go)]));
  if (initial || state.search) await show();
  return [title, [
    head(title), notice,
    (label || create) && h('div', { className: 'tools' }, label && searchBox(label, state, show), create?.[0]),
    create?.[1], results,
  ]];
}

// Screen:Elenco soci
const membersScreen = (state) => listScreen('Elenco soci', state, {
  query: 'members', label: 'Cognome o numero di tessera', go: (m) => `#/member/${m.id}`,
  columns: [['Nome e cognome', fullName], ['Numero di tessera', (m) => m.card], ['Stato', (m) => m.status]],
  create: creation('Iscrivi socio', [field('Nome', 'name'), field('Cognome', 'surname'), field('Indirizzo email', 'email', { type: 'email' }), field('Telefono (facoltativo)', 'phone', { type: 'tel' })],
    async (v, saved) => { const m = await call('enrol', v); saved(); location.hash = `#/member/${m.id}`; }),
});

// Screen:Catalogo
const catalogueScreen = (state) => listScreen('Catalogo', state, {
  query: 'catalogue', label: 'Titolo o autore', go: me.role === 'staff' ? (b) => `#/book/${b.id}` : undefined,
  columns: [['Titolo', (b) => b.title], ['Autori', (b) => b.authors.join(', ')], ['Copie disponibili', (b) => String(b.available), 'number']],
  create: me.role === 'staff' ? creation('Aggiungi libro', [
    field('Codice ISBN', 'isbn'), field('Titolo', 'title'),
    h('label', {}, 'Autori, uno per riga', h('textarea', { name: 'authors', rows: 3 })),
    field('Anno di pubblicazione (facoltativo)', 'year', { inputMode: 'numeric' }),
    h('label', {}, 'Genere', h('select', { name: 'genre' }, h('option', { value: '' }, '—'), GENRES.map((g) => h('option', { value: g }, g)))),
  ], async (v, saved) => { const b = await call('add-book', { ...v, authors: v.authors.split(/\r?\n/) }); saved(); location.hash = `#/book/${b.id}`; }) : undefined,
});

// Screen:Prestiti scaduti
const overdueScreen = (state) => listScreen('Prestiti scaduti', state, {
  query: 'overdue', go: (l) => `#/member/${l.member.id}`,
  columns: [['Socio', (l) => fullName(l.member)], ['Titolo', (l) => l.title], ['Data di scadenza', (l) => date(l.due)], ['Giorni di ritardo', (l) => String(l.late), 'number']],
});

// Screen:Restituzione
const returnScreen = (state) => listScreen('Restituzione', state, {
  query: 'copies', label: 'Codice inventario o titolo', initial: false, notice: fineNotice(state),
  columns: [...COPY_COLUMNS,
    ['Azioni', (c) => c.loan && button('Restituisci copia', null, () => giveBack(state, c.loan.id), { ariaLabel: `Restituisci copia ${c.code}` })]],
});

const COPY_COLUMNS = [
  ['Codice inventario', (c) => c.code], ['Titolo', (c) => c.title], ['Stato', (c) => c.status],
  ['Socio', (c) => c.loan && link(`#/member/${c.loan.member.id}`, fullName(c.loan.member))], ['Data di scadenza', (c) => c.loan && date(c.loan.due)],
];

/** Il risultato di Restituisci copia: la Multa del Prestito. */
const fineNotice = (state) => state.fine !== undefined && h('p', { className: 'result', role: 'status' }, `Multa: ${euro(state.fine)}`);
const giveBack = (state, loan) => act('give-back', { loan }, ({ fine }) => { state.fine = fine; });

// Screen:I miei prestiti
async function myLoansScreen() {
  const loans = await call('my-loans');
  return ['I miei prestiti', [
    head('I miei prestiti'),
    loans.length ? table([['Titolo', (l) => l.title], ['Data di scadenza', (l) => date(l.due)], ['Stato', (l) => l.overdue && h('span', { className: 'late' }, 'scaduto')]], loans).el
      : h('p', { className: 'soft' }, 'Non hai libri in prestito.'),
    h('p', {}, link('#/catalogue', 'Catalogo')),
  ]];
}

// ---------------------------------------------------------------- Screen:Scheda socio

async function memberScreen(state, id) {
  const member = Number(id);
  const m = await call('member', { member });
  const results = h('div');
  const load = (from) => call('copies', { search: state.search, member, from });
  const show = async () => results.replaceChildren(...solid([longTable([
    ...COPY_COLUMNS, ['Azioni', (c) => button('Presta copia', c.cannotLend, () => act('lend', { member, copy: c.id }), { ariaLabel: `Presta copia ${c.code}` })],
  ], await load(0), load)]));
  if (state.search) await show();
  return [fullName(m), [
    head(fullName(m), m.card, m.status),
    h('div', { className: 'sheet' },
      h('div', {},
        m.overdue && alarm('Prestiti scaduti'),
        fineNotice(state),
        h('p', {}, soft('Indirizzo email: '), m.email),
        m.phone && h('p', {}, soft('Telefono: '), m.phone),
        h('h2', {}, 'Prestiti attivi'),
        m.loans.length ? table([['Titolo', (l) => l.title], ['Codice inventario', (l) => l.code],
          ['Data di scadenza', (l) => h('span', { className: l.overdue ? 'late' : '' }, date(l.due))],
          ['Azioni', (l) => button('Restituisci copia', null, () => giveBack(state, l.id), { ariaLabel: `Restituisci copia ${l.code}` })]], m.loans).el
          : h('p', { className: 'soft' }, 'Nessun prestito attivo.'),
        h('h2', {}, 'Cerca copia'),
        searchBox('Codice inventario o titolo', state, show),
        results),
      h('aside', { className: 'side' },
        button('Sospendi socio', m.cannot.suspend, () => act('suspend', { member }), { className: 'main' }),
        button('Riattiva socio', m.cannot.reactivate, () => act('reactivate', { member })),
        button('Cessa socio', m.cannot.cease, () => act('cease', { member })))),
  ]];
}

// ---------------------------------------------------------------- Screen:Scheda libro

async function bookScreen(state, id) {
  const book = Number(id);
  const b = await call('book', { book });
  const action = (label, name, c) => button(label, c.cannot[name], () => act(name, { copy: c.id }), { ariaLabel: `${label} ${c.code}` });
  return [b.title, [
    head(b.title, b.authors.join(', ')),
    h('div', { className: 'sheet' },
      h('div', {},
        b.year !== null && h('p', {}, soft('Anno di pubblicazione: '), String(b.year)),
        h('p', {}, soft('Genere: '), b.genre),
        h('p', {}, soft('Codice ISBN: '), b.isbn),
        h('h2', {}, 'Copie'),
        b.copies.length ? table([['Codice inventario', (c) => c.code], ['Stato', (c) => c.status],
          ['Azioni', (c) => h('div', { className: 'row' }, action('Manda in riparazione', 'repair', c), action('Rientro da riparazione', 'repaired', c), action('Dismetti copia', 'dismiss', c))]], b.copies).el
          : h('p', { className: 'soft' }, 'Nessuna copia.')),
      h('aside', { className: 'side' }, button('Aggiungi copia', null, () => act('add-copy', { book }), { className: 'main' }))),
  ]];
}

// ---------------------------------------------------------------- accesso (D-03)

function accessScreen() {
  const box = h('section', { className: 'card narrow stack' }, h('h1', {}, 'Biblioteca'),
    h('p', {}, 'Scrivi il tuo indirizzo email: ti mandiamo un collegamento per entrare.'),
    form('Mandami il collegamento', [field('Indirizzo email', 'email', { type: 'email', autocomplete: 'email' })], async (v) => {
      await call('request-link', v);
      box.replaceChildren(h('h1', {}, 'Biblioteca'), h('p', {}, "Se l'indirizzo è conosciuto, fra poco arriva un'email con il collegamento, valido 15 minuti."));
    }, { quiet: true, className: '' }));
  return box;
}

// ---------------------------------------------------------------- navigazione

const STAFF = { members: membersScreen, member: memberScreen, return: returnScreen, catalogue: catalogueScreen, book: bookScreen, overdue: overdueScreen };
const MEMBER = { catalogue: catalogueScreen };

let me = null;
let current = location.hash;
let state = {};
let turn = 0;

async function render() {
  const mine = ++turn;
  const [, name, ...args] = current.replace(/^#/, '').split('/');
  const screens = me.role === 'staff' ? STAFF : MEMBER;
  let title, content;
  try {
    if (Object.hasOwn(screens, name ?? '')) [title, content] = await screens[name](state, ...args);
    else [title, content] = me.role === 'staff' ? await deskScreen() : await myLoansScreen();
  } catch (e) {
    if (e instanceof Outside) return start();
    if (!(e instanceof Refused)) throw e;
    [title, content] = ['Biblioteca', [h('p', { className: 'error' }, e.message)]];
  }
  if (mine !== turn) return;
  document.title = `${title} · Biblioteca`;
  screen.replaceChildren(...solid([content]));
}

/** Chi è collegato; se nessuno, la pagina di accesso. */
async function start() {
  turn++;
  try {
    me = await call('me');
  } catch (e) {
    me = null;
    document.body.className = '';
    document.title = 'Biblioteca';
    bar.replaceChildren();
    screen.replaceChildren(e instanceof Outside ? accessScreen() : h('p', { className: 'error' }, e.message));
    return;
  }
  document.body.className = me.role;
  // Convenzione "Comandi sempre disponibili".
  bar.replaceChildren(link('#/', me.role === 'staff' ? 'Banco' : 'I miei prestiti'), h('span', { className: 'push' }, me.name),
    h('button', { type: 'button', onclick: async () => { if (await mayLeave()) { screen.replaceChildren(); await call('leave').catch(() => {}); await start(); } } }, 'Esci'));
  await render();
}

async function enter() {
  const key = /^#k=([0-9a-f]+)$/.exec(location.hash)?.[1];
  if (!key) return false;
  history.replaceState(null, '', '#/');
  current = '#/';
  try { await call('enter', { key }); } catch (e) { toast(e instanceof Outside ? 'Il collegamento non vale più: chiedine un altro.' : e.message); }
  return true;
}

window.addEventListener('hashchange', async () => {
  if (await enter()) return start();
  if (!me || location.hash === current) return;
  const next = location.hash;
  if (!(await mayLeave())) return history.replaceState(null, '', current || '#/');
  current = next;
  state = {};
  scrollTo(0, 0);
  await render();
});
document.addEventListener('visibilitychange', () => {
  // Tornando sulla pagina si rilegge, senza toccare ciò che si sta scrivendo.
  if (me && !document.hidden && !dirty()) render();
});

await enter();
await start();
