// Testi ostili (linguaggio §6.1): un testo è sempre un dato, mai un'istruzione. Contati a parte.
// Punti in cui un testo potrebbe essere interpretato: l'archivio (SQL), le risposte (JSON), le pagine (HTML).
import assert from 'node:assert/strict';
import { describe, test } from 'node:test';
import { NORTH, carla, fourFamilies } from './world.js';

const HOSTILE = [
  '<script>alert(1)</script>',
  '<img src=x onerror=alert(1)>',
  '"><b>Anna</b>',
  '&lt;b&gt;Anna&amp;',
  "'); DROP TABLE child; --",
  "' OR '1'='1",
  '%_? :id $1 @x',
  '{Nome} ${alert(1)}',
  '\\", "mine": true, "x": "',
  '__proto__',
];

describe('Testi ostili: archivio e risposte', () => {
  for (const text of HOSTILE) {
    test(`tutti gli ingressi di testo tornano identici: ${text}`, async () => {
      const w = await fourFamilies();
      const before = (await w.sees('Carla', 'group')).map((f) => f.name);

      // Aggiungi famiglia (due ingressi), genitore, figlio, allenamento; poi Modifica allenamento.
      const added = await w.does('Carla', 'add-family', { familyName: text, parentName: text });
      assert.equal(added.status, 200, added.refused);
      w.links.Ospite = added.key;
      assert.deepEqual(await w.sees('Ospite', 'me'), { name: text, family: text });
      await w.ok('Carla', 'add-parent', { name: text });
      await w.ok('Ospite', 'add-child', { name: text });
      const { id } = await w.ok('Ospite', 'add-practice', { ...NORTH, place: 'Da cambiare' });
      await w.ok('Ospite', 'edit-practice', { practice: id, ...NORTH, place: text });
      const run = { practice: id, date: '2027-01-12', direction: 'andata' };
      await w.ok('Ospite', 'offer-car', { run, seats: 4 });

      // Settimana, Dettaglio corsa, Allenamenti, Gruppo: stesso testo, e gli altri dati intatti.
      const person = { name: text, family: text };
      const bare = ({ name, family }) => ({ name, family });
      const { runs } = await w.sees('Carla', 'week');
      assert.equal(runs.length, 4);
      const week = await w.sees('Carla', 'week?monday=2027-01-11');
      const mine = week.runs.find((r) => r.practice.id === id && r.direction === 'andata');
      const detail = await w.sees('Carla', `run?${new URLSearchParams(run)}`);
      for (const r of [mine, detail]) {
        assert.equal(r.practice.place, text);
        assert.deepEqual(bare(r.rides[0].driver), person);
        assert.deepEqual(bare(r.rides[0].stops[0].child), person);
      }
      assert.deepEqual((await w.sees('Carla', 'practices')).map((p) => p.place).sort(), ['Palestra Nord', text].sort());
      const group = await w.sees('Carla', 'group');
      assert.deepEqual(group.map((f) => f.name).sort(), [...before, text].sort());
      assert.deepEqual(group.flatMap((f) => f.children).map((c) => c.name).sort(), ['Luca', 'Marta', 'Pietro', 'Sara', text].sort());
      assert.deepEqual(group.find((f) => f.name === 'Rossi').parents.map((p) => p.name).sort(), ['Carla', text].sort());
      assert.equal(group.filter((f) => f.mine).length, 1);

      // Chi installa: il nome si cerca com'è scritto, e solo quello.
      assert.equal((await w.install('new-link', { familyName: text, parentName: text })).status, 200);
      assert.equal((await w.request('me', { link: w.links.Carla })).status, 200);
    });
  }

  test('dove non ci va un testo libero sono rifiutati, senza effetti', async () => {
    const w = await fourFamilies();
    const state = async () => [await w.sees('Carla', 'group'), await w.sees('Carla', 'week?monday=2027-01-11')];
    const before = await state();
    const { practice } = await w.run();
    for (const text of HOSTILE) {
      const run = { practice, date: '2027-01-12', direction: 'andata' };
      const requests = [
        ['add-practice', { ...NORTH, day: text }], ['add-practice', { ...NORTH, start: text }], ['add-practice', { ...NORTH, end: text }],
        ['offer-car', { run, seats: text }], ['offer-car', { run: { ...run, date: text }, seats: 4 }],
        ['offer-car', { run: { ...run, direction: text }, seats: 4 }], ['offer-car', { run: { ...run, practice: text }, seats: 4 }],
        ['remove-child', { child: text }], ['delete-practice', { practice: text }],
      ];
      for (const [action, body] of requests) assert.equal((await w.does('Carla', action, body)).status, 409, `${action} ${text}`);
      for (const path of [`week?${new URLSearchParams({ monday: text })}`, `run?${new URLSearchParams({ ...run, date: text })}`,
        `run?${new URLSearchParams({ ...run, direction: text })}`, `run?${new URLSearchParams({ ...run, practice: text })}`]) {
        assert.equal((await w.request(path, { link: w.links.Carla })).status, 409, path);
      }
      assert.equal((await w.request('enter', { body: { key: text } })).status, 401);
      assert.equal((await w.install('new-link', { familyName: 'Rossi', parentName: text })).status, 409);
    }
    assert.deepEqual(await state(), before);
  });
});

// ---------------------------------------------------------------- pagine

// `public/app.js` gira su elementi finti: ciò che si aggiunge come stringa è testo, e ogni modo di
// scrivere marcatura è un errore. Non è un browser: per quello c'è la prova dal vivo.
class Element {
  constructor(tag) {
    Object.assign(this, { tag, nodes: [], attributes: {}, listeners: {}, dataset: {} });
    for (const k of ['className', 'href', 'type', 'title', 'name', 'value', 'autocomplete', 'inputMode', 'ariaLabel']) this[k] = '';
    for (const k of ['hidden', 'disabled', 'selected', 'noValidate']) this[k] = false;
    Object.assign(this, { size: 0, tabIndex: 0, onclick: null, onclose: null });
  }
  get textContent() { return this.nodes.map((n) => (typeof n === 'string' ? n : n.textContent)).join(''); }
  set textContent(text) { this.nodes = [String(text)]; }
  append(...nodes) { this.nodes.push(...nodes.map((n) => (n instanceof Element ? n : String(n)))); }
  replaceChildren(...nodes) { this.nodes = []; this.append(...nodes); }
  after(node) { screen.nodes.splice(screen.nodes.indexOf(this) + 1, 0, node); }
  setAttribute(k, v) { this.attributes[k] = v; }
  addEventListener(type, handler) { this.listeners[type] = handler; }
  all(tag) { return this.nodes.filter((n) => n instanceof Element).flatMap((n) => [...(n.tag === tag ? [n] : []), ...n.all(tag)]); }
  querySelector(selector) { return this.all(selector)[0] ?? null; }
  querySelectorAll(selector) { return this.all(selector); }
  focus() {}
  showModal() { this.open = true; }
  close() { this.open = false; this.onclose?.(); }
}
for (const k of ['innerHTML', 'outerHTML', 'srcdoc']) {
  Object.defineProperty(Element.prototype, k, { set() { throw new Error(`${k}: un testo si mostra solo come testo`); } });
}

const screen = new Element('main');
const toast = new Element('p');
const dialog = new Element('dialog');
dialog.append(new Element('p'), Object.assign(new Element('button'), { value: 'yes' }), Object.assign(new Element('button'), { value: 'no' }));

const settle = () => new Promise((resolve) => { setTimeout(resolve, 30); });

test('Testi ostili: le quattro schermate, la conferma e il collegamento li mostrano come testo', async () => {
  const w = await carla();
  for (const text of HOSTILE) {
    await w.ok('Carla', 'add-child', { name: text });
    await w.ok('Carla', 'add-practice', { ...NORTH, place: text });
    w.links.Ospite = (await w.does('Carla', 'add-family', { familyName: text, parentName: text })).key;
  }
  const guest = HOSTILE.at(-1);
  await w.ok('Ospite', 'add-child', { name: guest });
  const [first] = await w.sees('Carla', 'practices');
  await w.ok('Ospite', 'offer-car', { run: { practice: first.id, date: '2027-01-12', direction: 'andata' }, seats: 8 });

  const windowListeners = {};
  const location = { hash: '#/week/2027-01-11', origin: 'http://prova.test' };
  const fakes = {
    document: { createElement: (tag) => new Element(tag), getElementById: (id) => ({ screen, toast, confirm: dialog })[id], addEventListener() {} },
    window: { addEventListener: (type, handler) => { windowListeners[type] = handler; } },
    location,
    history: { replaceState() {} },
    scrollTo() {},
    FormData: class { constructor(form) { this.form = form; } * [Symbol.iterator]() { for (const i of this.form.all('input')) yield [i.name, i.value]; } },
    fetch: (path, { headers, ...options } = {}) => w.handle(new Request(`http://prova.test${path}`, { ...options, headers: { ...headers, Cookie: `passaggi=${w.links.Carla}` } })),
  };
  for (const [k, value] of Object.entries(fakes)) Object.defineProperty(globalThis, k, { value, configurable: true, writable: true });

  await import('../public/app.js');
  const go = async (hash) => { location.hash = hash; await windowListeners.hashchange(); };
  const showsAll = (where) => {
    for (const text of HOSTILE) assert.ok(screen.textContent.includes(text), `${where}: manca ${text}`);
    for (const a of screen.all('a')) assert.match(a.href, /^#\/[\w/-]*$/, `${where}: indirizzo ${a.href}`);
  };

  showsAll('Settimana');
  await go(`#/run/${first.id}/2027-01-12/andata`);
  showsAll('Dettaglio corsa');
  assert.ok(screen.all('h3').some((x) => x.textContent === `${guest} ${guest}`), 'chi guida');
  assert.ok(screen.all('li').some((x) => x.textContent.startsWith(`${guest} ${guest} · orario da fissare`)), 'chi è a bordo');
  await go('#/practices');
  showsAll('Allenamenti');
  assert.deepEqual(screen.all('input').filter((i) => i.name === 'place').map((i) => i.value).sort(), [...HOSTILE, ''].sort());
  await go('#/group');
  showsAll('Gruppo');

  for (const text of HOSTILE) {
    screen.all('button').find((b) => b.ariaLabel === `Togli figlio ${text}`).listeners.click();
    await settle();
    assert.equal(dialog.querySelector('p').textContent, `Togliere ${text} dalla squadra?`);
    dialog.all('button').find((b) => b.value === 'no').onclick();
  }

  for (const text of HOSTILE) {
    const form = screen.all('form').find((f) => f.textContent.startsWith('Nome') && f.querySelector('button').textContent === 'Aggiungi genitore');
    form.querySelector('input').value = text;
    await form.listeners.submit({ preventDefault() {} });
    assert.equal(screen.all('section')[0].querySelector('h3').textContent, `Collegamento personale di ${text}`);
  }
});
