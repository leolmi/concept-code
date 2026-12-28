// Testi ostili (linguaggio §6.1): un testo è sempre un dato, mai un'istruzione. Contati a parte.
// Punti in cui un testo potrebbe essere interpretato: l'archivio (SQL), le risposte (JSON), la Posta
// (comandi SMTP, intestazioni, segnaposto), le pagine (HTML).
import assert from 'node:assert/strict';
import { describe, test } from 'node:test';
import { compose } from '../src/mail.js';
import { ROSE, World, validIsbn } from './world.js';

const HOSTILE = [
  '<script>alert(1)</script>',
  '<img src=x onerror=alert(1)>',
  '"><b>Anna</b>',
  '&lt;b&gt;Anna&amp;',
  "'); DROP TABLE member; --",
  "' OR '1'='1",
  '%_? :id $1 @x',
  '{Nome} {Data di scadenza} ${alert(1)} $&',
  '\\", "status": "cessato", "x": "',
  '=1+1',
  '__proto__',
];

/** Un Socio e un Libro che si chiamano così, con un Prestito attivo fatto il 2026-03-10. */
async function world(text) {
  const w = await World.create();
  await w.member('Mario Rossi');
  const member = (await w.ok('enrol', { name: text, surname: text, email: 'ospite@example.org' })).id;
  const book = (await w.ok('add-book', { ...ROSE, isbn: validIsbn(900), title: text, authors: [text, 'Umberto Eco'] })).id;
  const copy = (await w.ok('add-copy', { book })).id;
  await w.ok('lend', { member, copy });
  return { w, member, book, copy };
}

describe('Testi ostili: archivio, risposte, Posta', () => {
  for (const text of HOSTILE) {
    test(`tutti gli ingressi di testo tornano identici: ${text}`, async () => {
      const { w, member, book } = await world(text);
      const m = await w.ok('member', { member });
      assert.deepEqual([m.name, m.surname, m.status, m.loans[0].title], [text, text, 'attivo', text]);
      const b = await w.ok('book', { book });
      assert.deepEqual([b.title, b.authors], [text, [text, 'Umberto Eco']]);

      // La ricerca trova quel testo e solo quello.
      assert.deepEqual((await w.ok('members', { search: text })).rows.map((r) => r.id), [member]);
      assert.deepEqual((await w.ok('catalogue', { search: text })).rows.map((r) => r.id), [book]);
      const { rows } = await w.ok('copies', { search: text });
      assert.deepEqual(rows.map((r) => [r.title, r.loan.member.name]), [[text, text]]);
      assert.equal((await w.ok('members')).rows.length, 2);

      await w.enter('ospite', 'ospite@example.org');
      assert.equal((await w.ok('me', {}, 'ospite')).name, text);
      assert.equal((await w.ok('my-loans', {}, 'ospite'))[0].title, text);

      // Posta: il testo del promemoria è quello del messaggio, con i valori inseriti com'è scritto.
      w.at('2026-04-06', '08:00');
      await w.service.tick();
      assert.deepEqual(w.inbox.map((x) => [x.to, x.body]), [['ospite@example.org', `Ciao ${text}, ti ricordiamo di restituire «${text}»\nentro il 09/04/2026.`]]);
      const mail = compose({ ...w.inbox[0], from: 'biblioteca@example.org', id: 'x', now: 0 });
      const [head, body] = mail.split('\r\n\r\n');
      assert.equal(head.split('\r\n').filter((l) => !l.startsWith(' ')).length, 8);
      assert.equal(Buffer.from(body, 'base64').toString(), w.inbox[0].body.replace('\n', '\r\n'));

      w.at('2026-04-12');
      assert.deepEqual((await w.ok('overdue')).rows.map((r) => [r.member.name, r.title]), [[text, text]]);
    });
  }

  test('un a capo non entra in un testo su una riga', async () => {
    const w = await World.create();
    for (const nl of ['\n', '\r', '\r\n', '\u2028']) {
      for (const field of ['name', 'surname', 'email', 'phone']) {
        const body = { name: 'Anna', surname: 'Neri', email: 'a@example.org', phone: '0212345' };
        body[field] = `${body[field]}${nl}RCPT TO:<x@example.org>`;
        assert.equal((await w.does('enrol', body)).status, 409, field);
      }
      assert.equal((await w.does('add-book', { ...ROSE, title: `a${nl}b` })).status, 409);
    }
    assert.deepEqual((await w.ok('members')).rows, []);
  });

  test('dove non ci va un testo libero sono rifiutati, senza effetti', async () => {
    const { w, member, book, copy } = await world('Anna');
    const state = async () => [await w.ok('members'), await w.ok('member', { member }), await w.ok('book', { book }), await w.ok('catalogue')];
    const before = await state();
    const enrol = { name: 'Anna', surname: 'Neri', email: 'n@example.org' };
    for (const text of HOSTILE) {
      const requests = [
        ['enrol', { ...enrol, email: text }], ['enrol', { ...enrol, email: `${text}@example.org\n` }], ['enrol', { ...enrol, phone: text }],
        ['add-book', { ...ROSE, isbn: text }], ['add-book', { ...ROSE, genre: text }], ['add-book', { ...ROSE, year: text }],
        ['suspend', { member: text }], ['add-copy', { book: text }], ['repair', { copy: text }], ['lend', { member: text, copy }],
        ['lend', { member, copy: text }], ['give-back', { loan: text }],
      ];
      for (const [name, body] of requests) {
        if (name === 'enrol' && body.email === '__proto__@example.org\n') continue; // tolto lo spazio finale, è un indirizzo valido
        if (name === 'enrol' && body.email === '=1+1@example.org\n') continue;
        assert.equal((await w.does(name, body)).status, 409, `${name} ${text}`);
      }
      assert.equal((await w.request('enter', { body: { key: text } })).status, 401);
      assert.equal((await w.request(encodeURIComponent(text), { who: 'Bruna' })).status, 404);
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
    for (const k of ['className', 'href', 'type', 'title', 'name', 'value', 'autocomplete', 'inputMode', 'ariaLabel', 'scope']) this[k] = '';
    for (const k of ['hidden', 'disabled', 'selected', 'noValidate']) this[k] = false;
    this.rows = 0;
  }
  get textContent() { return this.nodes.map((n) => (typeof n === 'string' ? n : n.textContent)).join(''); }
  set textContent(text) { this.nodes = [String(text)]; }
  append(...nodes) { this.nodes.push(...nodes.map((n) => (n instanceof Element ? n : String(n)))); }
  replaceChildren(...nodes) { this.nodes = []; this.append(...nodes); }
  setAttribute(k, v) { this.attributes[k] = v; }
  addEventListener(type, handler) { this.listeners[type] = handler; }
  all(tag) { return this.nodes.filter((n) => n instanceof Element).flatMap((n) => [...(n.tag === tag ? [n] : []), ...n.all(tag)]); }
  querySelector(selector) { return selector === 'form[data-dirty]' ? null : this.all(selector)[0] ?? null; }
  querySelectorAll(selector) { return this.all(selector); }
  focus() {}
}
for (const k of ['innerHTML', 'outerHTML', 'srcdoc']) {
  Object.defineProperty(Element.prototype, k, { set() { throw new Error(`${k}: un testo si mostra solo come testo`); } });
}

test('Testi ostili: tutte le schermate li mostrano come testo', async () => {
  const w = await World.create();
  const ids = [];
  for (const [i, text] of HOSTILE.entries()) {
    const member = (await w.ok('enrol', { name: text, surname: text, email: `o${i}@example.org` })).id;
    const book = (await w.ok('add-book', { ...ROSE, isbn: validIsbn(i), title: text, authors: [text] })).id;
    await w.ok('lend', { member, copy: (await w.ok('add-copy', { book })).id });
    ids.push({ text, member, book });
  }
  w.at('2026-04-20');

  const [screen, bar, toast] = ['main', 'header', 'p'].map((t) => new Element(t));
  const windowListeners = {};
  const location = { hash: '#/' };
  const fakes = {
    document: { createElement: (tag) => new Element(tag), getElementById: (id) => ({ screen, bar, toast })[id], addEventListener() {}, body: {} },
    window: { addEventListener: (type, handler) => { windowListeners[type] = handler; } },
    location,
    history: { replaceState() {} },
    scrollTo() {},
    IntersectionObserver: class { observe() {} disconnect() {} },
    FormData: class { constructor(form) { this.form = form; } * [Symbol.iterator]() { for (const t of ['input', 'textarea', 'select']) for (const i of this.form.all(t)) yield [i.name, i.value]; } },
    fetch: (path, { headers, ...options }) => w.service.handle(new Request(`http://prova.test${path}`, { ...options, headers: { ...headers, Cookie: `biblioteca=${w.cookies.Bruna}` } })),
  };
  for (const [k, value] of Object.entries(fakes)) Object.defineProperty(globalThis, k, { value, configurable: true, writable: true });

  await import('../public/app.js');
  const go = async (hash) => { location.hash = hash; await windowListeners.hashchange(); };
  const shows = (where, ...texts) => {
    for (const text of texts) assert.ok(screen.textContent.includes(text), `${where}: manca ${text}`);
    for (const a of screen.all('a')) assert.match(a.href, /^#\/[\w/-]*$/, `${where}: indirizzo ${a.href}`);
  };
  const searchFor = async (text) => {
    const form = screen.all('form').find((f) => f.querySelector('button').textContent === 'Cerca');
    form.querySelector('input').value = text;
    await form.listeners.submit({ preventDefault() {} });
  };

  assert.match(screen.textContent, /Prestiti scaduti: 11/);
  for (const [hash, title] of [['#/members', 'Elenco soci'], ['#/catalogue', 'Catalogo'], ['#/overdue', 'Prestiti scaduti']]) {
    await go(hash);
    shows(title, ...HOSTILE);
  }
  for (const { text, member, book } of ids) {
    await go(`#/member/${member}`);
    shows('Scheda socio', `${text} ${text}`);
    await searchFor(text);
    shows('Scheda socio, Cerca copia', text, 'Il socio ha prestiti scaduti da restituire.');
    await go(`#/book/${book}`);
    shows('Scheda libro', text);
    await go('#/return');
    await searchFor(text);
    shows('Restituzione', text, `${text} ${text}`);
  }
});

test('Testi ostili: la barra e I miei prestiti di un Socio', async () => {
  // Stessa pagina, aperta da un Socio alla volta.
  for (const [i, text] of HOSTILE.entries()) {
    const w = await World.create();
    await w.ok('enrol', { name: text, surname: 'X', email: 'o@example.org' });
    const book = (await w.ok('add-book', { ...ROSE, title: text })).id;
    await w.ok('lend', { member: 1, copy: (await w.ok('add-copy', { book })).id });
    await w.enter('o', 'o@example.org');
    const [screen, bar, toast] = ['main', 'header', 'p'].map((t) => new Element(t));
    Object.assign(globalThis, {
      document: { createElement: (tag) => new Element(tag), getElementById: (id) => ({ screen, bar, toast })[id], addEventListener() {}, body: {} },
      location: { hash: '' },
      fetch: (path, { headers, ...options }) => w.service.handle(new Request(`http://prova.test${path}`, { ...options, headers: { ...headers, Cookie: `biblioteca=${w.cookies.o}` } })),
    });
    await import(`../public/app.js?${i}`);
    assert.ok(bar.textContent.includes(text));
    assert.ok(screen.textContent.includes(text));
  }
});
