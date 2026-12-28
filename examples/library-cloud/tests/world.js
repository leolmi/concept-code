// Il mondo degli esempi: si costruisce e si guarda solo con le richieste, come farebbe un attore.
import assert from 'node:assert/strict';
import { createService, hash } from '../src/service.js';
import { openDatabase } from '../src/sqlite.js';
import { instantOf } from '../src/time.js';

export const INSTALL_KEY = 'chiave-di-prova';
export const SERVICE_KEY = 'chiave-del-comune';
const STAFF = [{ name: 'Bruna', email: 'bruna@biblioteca.example' }];
export const ROSE = { isbn: '9788845200014', title: 'Il nome della rosa', authors: ['Umberto Eco'], year: 1980, genre: 'romanzo' };

export class World {
  static async create(today = '2026-03-10', options = {}) {
    const w = new World();
    Object.assign(w, { now: instantOf(today, '12:00'), inbox: [], cookies: {}, members: {}, copies: {}, books: {}, isbns: 0 });
    w.post = async (m) => { w.inbox.push(m); return 'sent'; };
    w.service = createService({
      db: options.db ?? openDatabase(), librarians: STAFF, serviceKeys: [await hash(SERVICE_KEY)], installKey: INSTALL_KEY,
      clock: () => w.now, post: (m) => w.post(m),
    });
    await w.enter('Bruna', STAFF[0].email);
    return w;
  }

  at(date, time = '12:00') { this.now = instantOf(date, time); }

  async request(path, { body = {}, who, method = 'POST', headers = {} } = {}) {
    const res = await this.service.handle(new Request(`http://prova.test/api/${path}`, {
      method, headers: { ...(method === 'POST' && { 'Content-Type': 'application/json' }), ...(who && { Cookie: `biblioteca=${this.cookies[who]}` }), ...headers },
      body: method === 'POST' ? JSON.stringify(body) : undefined,
    }));
    return { status: res.status, headers: res.headers, ...(await res.json()) };
  }

  /** Il segreto nel collegamento ricevuto per email, che si toglie dalla posta. */
  async link(email) {
    await this.request('request-link', { body: { email } });
    await this.service.tick();
    const i = this.inbox.findIndex((m) => m.to === email.toLowerCase() && m.body.includes('/#k='));
    return i < 0 ? undefined : /#k=([0-9a-f]+)/.exec(this.inbox.splice(i, 1)[0].body)[1];
  }

  async enter(who, email) {
    const r = await this.request('enter', { body: { key: await this.link(email) } });
    if (r.status === 200) this.cookies[who] = /biblioteca=([0-9a-f]+)/.exec(r.headers.get('Set-Cookie'))[1];
    return r.status;
  }

  does(name, body, who = 'Bruna') { return this.request(name, { body, who }); }

  async ok(name, body, who) {
    const r = await this.does(name, body, who);
    assert.equal(r.status, 200, `${name}: ${r.refused}`);
    return r.result;
  }

  async rejected(message, name, body, who) {
    const r = await this.does(name, body, who);
    assert.deepEqual([r.status, r.refused], [409, message]);
  }

  // ------------------------------------------------------------ Dato

  /** `un Socio "Mario Rossi" attivo` */
  async member(fullName, more = {}) {
    const [name, surname] = fullName.split(' ');
    const m = await this.ok('enrol', { name, surname, email: `${name}.${surname}@example.org`.toLowerCase(), ...more });
    this.members[fullName] = m.id;
    return m;
  }

  /** `un Libro …`: se il codice non è detto, uno valido qualsiasi. */
  async book(book = {}) {
    const isbn = book.isbn ?? validIsbn(++this.isbns);
    const { id } = await this.ok('add-book', { ...ROSE, ...book, isbn });
    this.books[book.title ?? ROSE.title] = id;
    return id;
  }

  /** `una Copia "C-00N" … del Libro …`: i codici li assegna il sistema, quindi si creano anche le precedenti, dismesse. */
  async copy(code, book) {
    const id = book ?? this.books[ROSE.title] ?? await this.book();
    for (;;) {
      const next = await this.ok('add-copy', { book: id });
      this.copies[next.code] = next.id;
      if (next.code === code) return next.id;
      await this.ok('dismiss', { copy: next.id });
    }
  }

  /** `un Prestito attivo di … per … con Data di inizio …`; poi si torna al giorno di prima. */
  async loan(member, copy, start) {
    const { now } = this;
    this.at(start);
    const l = await this.ok('lend', { member: this.members[member], copy: this.copies[copy] });
    this.now = now;
    return l.id;
  }

  /** Alcuni Prestiti attivi non scaduti, di copie qualsiasi. */
  async loans(member, n) {
    const book = await this.book({ title: 'Altro libro' });
    for (let i = 0; i < n; i++) await this.ok('lend', { member: this.members[member], copy: (await this.ok('add-copy', { book })).id });
  }

  // ------------------------------------------------------------ Allora

  sees(member) { return this.ok('member', { member: this.members[member] }); }
  async statusOf(copy) {
    const code = Object.keys(this.copies).find((c) => c === copy);
    for (const book of Object.values(this.books)) {
      const found = (await this.ok('book', { book })).copies.find((c) => c.code === code);
      if (found) return found.status;
    }
  }
}

export function validIsbn(n) {
  const body = `978${String(n).padStart(9, '0')}`;
  const sum = [...body].reduce((s, c, i) => s + Number(c) * (i % 2 ? 3 : 1), 0);
  return body + (10 - (sum % 10)) % 10;
}
