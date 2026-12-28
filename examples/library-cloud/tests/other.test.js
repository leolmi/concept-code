// Prove non derivate da esempi: regole che nessun esempio copre, accesso, Posta, Cloudflare simulato. Contate a parte.
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
import { describe, test } from 'node:test';
import { compose, send } from '../src/mail.js';
import { parseLibrarians, parseServiceKeys } from '../src/service.js';
import { openDatabase } from '../src/sqlite.js';
import { instantOf, localMoment } from '../src/time.js';
import { INSTALL_KEY, ROSE, SERVICE_KEY, World } from './world.js';

const MARIO = 'Mario Rossi';

describe('Regole che nessun esempio copre', () => {
  test('un Socio vede solo il Catalogo e i propri Prestiti, e non esegue azioni', async () => {
    const w = await World.create();
    await w.member(MARIO);
    await w.member('Anna Bianchi');
    await w.copy('C-001');
    await w.copy('C-002');
    await w.loan(MARIO, 'C-001', '2026-03-10');
    await w.loan('Anna Bianchi', 'C-002', '2026-03-10');
    await w.enter(MARIO, 'mario.rossi@example.org');
    assert.deepEqual(await w.ok('my-loans', {}, MARIO), [{ title: ROSE.title, due: '2026-04-09', overdue: false }]);
    for (const name of ['desk', 'members', 'member', 'copies', 'book', 'overdue', 'enrol', 'suspend', 'reactivate', 'cease', 'add-book', 'add-copy', 'repair', 'repaired', 'dismiss', 'lend', 'give-back']) {
      assert.equal((await w.does(name, { member: 1, copy: 1, book: 1, loan: 1, search: 'a' }, MARIO)).status, 404, name);
    }
  });
  test('un Prestito è scaduto dal giorno dopo la Data di scadenza', async () => {
    const w = await World.create();
    await w.member(MARIO);
    await w.copy('C-001');
    await w.loan(MARIO, 'C-001', '2026-03-10');
    w.at('2026-04-09');
    assert.equal((await w.ok('desk')).overdue, 0);
    assert.equal((await w.sees(MARIO)).overdue, false);
    w.at('2026-04-10');
    assert.equal((await w.ok('desk')).overdue, 1);
    assert.equal((await w.sees(MARIO)).overdue, true);
    assert.deepEqual((await w.ok('overdue')).rows.map((r) => [r.member.surname, r.title, r.due, r.late]), [['Rossi', ROSE.title, '2026-04-09', 1]]);
  });
  test('ordinamenti: Elenco soci, Prestiti scaduti, Catalogo', async () => {
    const w = await World.create('2026-01-02');
    for (const n of ['Zoe Èmili', 'Ada Verdi', 'Bea Emiliani', 'Ada èmili', 'Carlo Fabbri']) await w.member(n, { email: `m${Object.keys(w.members).length}@example.org` });
    assert.deepEqual((await w.ok('members')).rows.map((m) => `${m.surname} ${m.name}`), ['èmili Ada', 'Èmili Zoe', 'Emiliani Bea', 'Fabbri Carlo', 'Verdi Ada']);
    for (const c of ['C-001', 'C-002', 'C-003']) await w.copy(c);
    await w.loan('Ada Verdi', 'C-001', '2026-01-02');
    await w.loan('Carlo Fabbri', 'C-002', '2026-01-02');
    await w.loan('Zoe Èmili', 'C-003', '2026-01-01');
    w.at('2026-03-10');
    assert.deepEqual((await w.ok('overdue')).rows.map((r) => r.member.surname), ['Èmili', 'Fabbri', 'Verdi']);
    for (const title of ['Zanna Bianca', 'È sera', 'Ettore']) await w.book({ title });
    assert.deepEqual((await w.ok('catalogue')).rows.map((b) => b.title), ['È sera', 'Ettore', ROSE.title, 'Zanna Bianca']);
  });
  test('Elenco soci cerca nel Cognome e nel Numero di tessera', async () => {
    const w = await World.create();
    await w.member(MARIO);
    await w.member('Rossana Bianchi');
    assert.deepEqual((await w.ok('members', { search: ' ROSS ' })).rows.map((m) => m.surname), ['Rossi']);
    assert.deepEqual((await w.ok('members', { search: 't-00002' })).rows.map((m) => m.surname), ['Bianchi']);
  });
  test('Cerca copia: per Codice inventario, senza le dismesse; il testo di ricerca è obbligatorio', async () => {
    const w = await World.create();
    await w.copy('C-003');
    assert.deepEqual((await w.ok('copies', { search: 'c-00' })).rows.map((c) => c.code), ['C-003']);
    await w.rejected('Scrivi il testo di ricerca, al più 200 caratteri.', 'copies', { search: '  ' });
  });
  test('gli elenchi lunghi arrivano a parti, senza perdere né ripetere', async () => {
    const w = await World.create();
    for (let i = 0; i < 120; i++) await w.book({ title: `Libro ${i}` });
    const titles = [];
    for (let from = 0; from !== null;) { const p = await w.ok('catalogue', { from }); titles.push(...p.rows.map((b) => b.title)); from = p.next; }
    assert.equal(new Set(titles).size, 120);
    assert.equal(titles.length, 120);
  });
  test('Presta copia dice perché non si può, sulla schermata', async () => {
    const w = await World.create();
    const { id } = await w.member(MARIO);
    await w.ok('repair', { copy: await w.copy('C-001') });
    assert.equal((await w.ok('copies', { search: 'c-001', member: id })).rows[0].cannotLend, 'La copia non è disponibile.');
    await w.ok('suspend', { member: id });
    assert.equal((await w.ok('copies', { search: 'c-001', member: id })).rows[0].cannotLend, 'La tessera del socio non è attiva.');
    assert.deepEqual((await w.sees(MARIO)).cannot, { suspend: 'Il socio non è attivo.', reactivate: null, cease: null });
  });
  test('valori non validi: rifiutati senza effetti', async () => {
    const w = await World.create();
    const good = { name: 'Mario', surname: 'Rossi', email: 'm@example.org' };
    for (const bad of [{ name: ' ' }, { name: 'a'.repeat(101) }, { surname: 'a\nb' }, { surname: 7 }, { email: 'mario' }, { email: 'a b@c.it' }, { phone: 'abc' }, { phone: '12' }]) {
      assert.equal((await w.does('enrol', { ...good, ...bad })).status, 409, JSON.stringify(bad));
    }
    for (const bad of [{ isbn: '9788845200015' }, { isbn: '123' }, { title: '' }, { title: 'a'.repeat(301) }, { authors: [] }, { authors: [' '] }, { authors: 'Eco' }, { year: 'mille' }, { year: 1.5 }, { genre: 'giallo' }]) {
      assert.equal((await w.does('add-book', { ...ROSE, ...bad })).status, 409, JSON.stringify(bad));
    }
    assert.deepEqual([(await w.ok('members')).rows, (await w.ok('catalogue')).rows], [[], []]);
    await w.ok('enrol', { ...good, name: `${'a'.repeat(100)}  `, phone: '+39 02 1234567' });
  });
  test('un codice ISBN di 10 cifre e il suo di 13 sono lo stesso, anche con la X finale', async () => {
    const w = await World.create();
    await w.book({ ...ROSE, isbn: '080442957X' });
    await w.rejected('Il libro è già in catalogo.', 'add-book', { ...ROSE, isbn: '978-0-8044-2957-3' });
  });
  test('garanzia: ogni azione su Prestiti e Copie si registra con chi e quando', async () => {
    const w = await World.create();
    await w.member(MARIO);
    const copy = await w.copy('C-001');
    for (const a of ['repair', 'repaired']) await w.ok(a, { copy });
    await w.ok('give-back', { loan: await w.loan(MARIO, 'C-001', '2026-03-10') });
    await w.ok('dismiss', { copy });
    await w.does('dismiss', { copy });
    const headers = { Authorization: `Bearer ${INSTALL_KEY}` };
    const { result } = await w.request('install/journal', { headers });
    assert.deepEqual(result.map((j) => j.action).reverse(), ['Aggiungi copia', 'Manda in riparazione', 'Rientro da riparazione', 'Presta copia', 'Restituisci copia', 'Dismetti copia']);
    assert.ok(result.every((j) => j.who === 'Bruna <bruna@biblioteca.example>' && j.at === '2026-03-10 12:00'));
    assert.equal((await w.request('install/journal', { headers: { Authorization: 'Bearer altro' } })).status, 401);
  });
  test('fuso orario: le 08:00 sono quelle di Roma, con e senza ora legale', () => {
    assert.equal(new Date(instantOf('2026-01-10', '08:00')).toISOString(), '2026-01-10T07:00:00.000Z');
    assert.equal(new Date(instantOf('2026-07-10', '08:00')).toISOString(), '2026-07-10T06:00:00.000Z');
    assert.equal(localMoment(Date.parse('2026-03-31T22:30:00Z')), '2026-04-01 00:30');
  });
});

describe('Accesso (D-03)', () => {
  test('senza accesso non si vede nulla; un indirizzo sconosciuto riceve la stessa risposta e nessuna email', async () => {
    const w = await World.create();
    for (const p of ['me', 'desk', 'catalogue', 'enrol']) assert.equal((await w.request(p)).status, 401);
    const known = await w.request('request-link', { body: { email: 'bruna@biblioteca.example' } });
    const unknown = await w.request('request-link', { body: { email: 'nessuno@example.org' } });
    assert.deepEqual([known.status, unknown.status], [200, 200]);
    w.now += 2 * 6e4;
    assert.equal(await w.link('nessuno@example.org'), undefined);
  });
  test('il collegamento vale una volta sola e 15 minuti', async () => {
    const w = await World.create();
    w.now += 2 * 6e4;
    const key = await w.link('bruna@biblioteca.example');
    assert.equal((await w.request('enter', { body: { key } })).status, 200);
    assert.equal((await w.request('enter', { body: { key } })).status, 401);
    w.now += 2 * 6e4;
    const late = await w.link('bruna@biblioteca.example');
    w.now += 16 * 6e4;
    assert.equal((await w.request('enter', { body: { key: late } })).status, 401);
  });
  test('un Socio cessato non entra, e chi era collegato non lo è più', async () => {
    const w = await World.create();
    const { id } = await w.member(MARIO);
    assert.equal(await w.enter(MARIO, 'Mario.Rossi@example.org'), 200);
    await w.ok('suspend', { member: id });
    assert.equal((await w.does('my-loans', {}, MARIO)).status, 200);
    await w.ok('cease', { member: id });
    assert.equal((await w.does('my-loans', {}, MARIO)).status, 401);
    w.now += 2 * 6e4;
    assert.equal(await w.link('mario.rossi@example.org'), undefined);
  });
  test('uscire, e scadenza dopo 90 giorni', async () => {
    const w = await World.create();
    w.now += 89 * 864e5;
    assert.equal((await w.does('me')).status, 200);
    w.now += 2 * 864e5;
    assert.equal((await w.does('me')).status, 401);
    await w.enter('Bruna', 'bruna@biblioteca.example');
    await w.does('leave');
    assert.equal((await w.does('me')).status, 401);
  });
  test('un altro sito non può far eseguire azioni', async () => {
    const w = await World.create();
    assert.equal((await w.request('me', { who: 'Bruna', headers: { Origin: 'http://altro.test' } })).status, 403);
  });
  test('Disponibilità libro solo con una chiave', async () => {
    const w = await World.create();
    const ask = (key, isbn) => w.request(`availability?isbn=${isbn}`, { method: 'GET', headers: { Authorization: `Bearer ${key}` } });
    assert.equal((await ask('altra', ROSE.isbn)).status, 401);
    assert.equal((await ask(SERVICE_KEY, 'abc')).status, 409);
  });
  test('la configurazione di installazione', () => {
    assert.deepEqual(parseLibrarians('Bruna Neri <Bruna@B.it>; Ugo <ugo@b.it>;'), [{ name: 'Bruna Neri', email: 'bruna@b.it' }, { name: 'Ugo', email: 'ugo@b.it' }]);
    assert.deepEqual(parseServiceKeys('comune:abc, scuola:def'), ['abc', 'def']);
  });
});

describe('Posta (External:Posta)', () => {
  const reminder = async () => {
    const w = await World.create();
    await w.member(MARIO);
    await w.copy('C-001');
    await w.loan(MARIO, 'C-001', '2026-03-10');
    w.at('2026-04-06', '08:00');
    return w;
  };
  test('se non risponde si riprova, e il messaggio parte una volta sola', async () => {
    const w = await reminder();
    let calls = 0;
    w.post = async () => { calls++; throw new Error('Posta: prova'); };
    await w.service.tick();
    await w.service.tick();
    assert.equal(calls, 1);
    assert.equal(w.service.nextWake(), w.now + 6e4);
    w.post = async (m) => { w.inbox.push(m); return 'sent'; };
    w.now += 6e4;
    await w.service.tick();
    await w.service.tick();
    assert.equal(w.inbox.length, 1);
  });
  test('se non recapitabile si registra e non si riprova', async () => {
    const w = await reminder();
    let calls = 0;
    w.post = async () => { calls++; return 'undeliverable'; };
    await w.service.tick();
    w.now += 864e5;
    await w.service.tick();
    assert.equal(calls, 1);
    const { result } = await w.request('install/undeliverable', { headers: { Authorization: `Bearer ${INSTALL_KEY}` } });
    assert.deepEqual(result, [{ address: 'mario.rossi@example.org', subject: 'Il tuo prestito scade il 09/04/2026' }]);
  });
  test('la prossima sveglia è alle 08:00 del giorno dopo', async () => {
    const w = await World.create();
    assert.equal(w.service.nextWake(), instantOf('2026-03-11', '08:00'));
  });

  const MESSAGE = { to: 'mario@example.org', subject: 'Il tuo prestito scade il 09/04/2026', body: 'Ciao Mario\nentro', now: 0, id: '1' };
  /** Un server SMTP finto: risponde secondo il comando. */
  const server = (answers = {}) => {
    const log = [];
    const pending = ['220 pronto\r\n'];
    let data = false;
    const connection = {
      read: async () => pending.shift() ?? '',
      write: async (text) => {
        log.push(text);
        if (data) { data = false; return void pending.push(answers.end ?? '250 preso\r\n'); }
        const verb = text.split(/[ \r]/)[0];
        data = verb === 'DATA';
        const reply = answers[verb] ?? { EHLO: '250-prova\r\n250 AUTH PLAIN\r\n', STARTTLS: '220 via\r\n', AUTH: '235 bene\r\n', DATA: '354 scrivi\r\n' }[verb] ?? '250 bene\r\n';
        pending.push(reply.slice(0, 5), reply.slice(5));
      },
      startTls: () => log.push('(tls)'),
      close: async () => log.push('(chiuso)'),
    };
    return { log, run: (port = 465) => send({ open: async () => connection, port, user: 'u', password: 'p', from: 'biblioteca@example.org' }, MESSAGE) };
  };
  test('SMTP: invio con cifratura dall\'inizio e con STARTTLS', async () => {
    const direct = server();
    assert.equal(await direct.run(465), 'sent');
    assert.ok(!direct.log.includes('(tls)'));
    const upgraded = server();
    assert.equal(await upgraded.run(587), 'sent');
    assert.ok(upgraded.log.indexOf('(tls)') < upgraded.log.findIndex((l) => l.startsWith('AUTH')));
    assert.equal(upgraded.log.at(-1), '(chiuso)');
  });
  test('SMTP: destinatario rifiutato, non recapitabile; rifiuto temporaneo o accesso negato, si riprova', async () => {
    assert.equal(await server({ RCPT: '550 non esiste\r\n' }).run(), 'undeliverable');
    assert.equal(await server({ end: '554 rifiutato\r\n' }).run(), 'undeliverable');
    await assert.rejects(server({ RCPT: '451 piu tardi\r\n' }).run());
    await assert.rejects(server({ AUTH: '535 no\r\n' }).run());
    await assert.rejects(server({ STARTTLS: '500 no\r\n' }).run(587));
  });
  test('SMTP: oggetto e testo si rileggono identici', () => {
    const mail = compose({ ...MESSAGE, from: 'b@example.org', subject: 'È «prova» '.repeat(9), body: 'Però\r\n.\r\n€ 📚' });
    const [head, body] = mail.split('\r\n\r\n');
    const decode = (b) => Buffer.from(b, 'base64').toString('utf8');
    const subject = /^Subject: ((?:.*)(?:\r\n .*)*)/m.exec(head)[1];
    assert.equal([...subject.matchAll(/=\?UTF-8\?B\?(.*?)\?=/g)].map((m) => decode(m[1])).join(''), 'È «prova» '.repeat(9));
    assert.equal(decode(body), 'Però\r\n.\r\n€ 📚');
    assert.ok(mail.split('\r\n').every((l) => l.length <= 78));
  });
});

test('Cloudflare simulato: richieste, sveglia e oggetto riaperto', async () => {
  registerHooks({ resolve: (name, context, next) => (name === 'cloudflare:sockets' ? { url: 'data:text/javascript,export const connect = () => { throw new Error("nessuna rete"); };', shortCircuit: true } : next(name, context)) });
  const { default: worker, Library } = await import('../src/worker.js');
  const db = openDatabase();
  const alarms = [];
  const storage = { sql: { exec: (sql, ...v) => ({ toArray: () => db.all(sql, ...v) }) }, transactionSync: (fn) => db.transaction(fn), setAlarm: async (at) => { alarms.push(at); } };
  const settings = { LIBRARIANS: 'Bruna <bruna@example.org>', SMTP_HOST: 'posta.example', SMTP_USER: 'u', SMTP_PASSWORD: 'p', MAIL_FROM: 'b@example.org' };
  let object = new Library({ storage }, settings);
  const env = { LIBRARY: { idFromName: (n) => n, get: () => ({ fetch: (r) => object.fetch(r) }) } };
  const ask = (path, body) => worker.fetch(new Request(`https://b.example/api/${path}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }), env);
  assert.equal((await worker.fetch(new Request('https://b.example/altro'), env)).status, 404);
  assert.equal((await ask('me', {})).status, 401);
  assert.equal(alarms.length, 1);
  assert.equal((await ask('request-link', { email: 'bruna@example.org' })).status, 200);
  assert.ok(alarms.at(-1) <= Date.now());
  await object.alarm();
  const [m] = db.all('SELECT status, attempts FROM message');
  assert.deepEqual({ ...m }, { status: 'pending', attempts: 1 });
  assert.ok(alarms.at(-1) > Date.now());
  object = new Library({ storage }, settings);
  assert.equal((await ask('me', {})).status, 401);
  db.close();
});
