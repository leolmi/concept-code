// Un test per ogni esempio del programma, con il suo nome; una riga di tabella conta uno.
import assert from 'node:assert/strict';
import { describe, test } from 'node:test';
import { ROSE, SERVICE_KEY, World } from './world.js';

const MARIO = 'Mario Rossi';
const ANNA = 'Anna Bianchi';

describe('Module:Soci', () => {
  test('Iscrizione', async () => {
    const w = await World.create('2026-02-01');
    for (let i = 1; i <= 40; i++) await w.member(`Socio Numero${i}`);
    assert.equal((await w.member(ANNA)).card, 'T-00041');
    const { id } = await w.ok('enrol', { name: 'Mario', surname: 'Rossi', email: 'mario.rossi@example.org' });
    const m = await w.ok('member', { member: id });
    assert.deepEqual([m.name, m.surname, m.status, m.card, m.joined], ['Mario', 'Rossi', 'attivo', 'T-00042', '2026-02-01']);
  });
  test('Indirizzo email già usato, scritto in modo diverso', async () => {
    const w = await World.create();
    await w.member(ANNA, { email: 'anna.bianchi@example.org' });
    await w.rejected('Esiste già un socio con questo indirizzo email.', 'enrol', { name: 'Anna', surname: 'Bianchi', email: ' Anna.Bianchi@Example.org' });
  });

  const suspended = async () => { const w = await World.create(); const { id } = await w.member(MARIO); await w.ok('suspend', { member: id }); return [w, id]; };
  const ceased = async () => { const [w, id] = await suspended(); await w.ok('cease', { member: id }); return [w, id]; };

  test('Sospensione', async () => {
    const [w] = await suspended();
    assert.equal((await w.sees(MARIO)).status, 'sospeso');
  });
  test('Socio già sospeso', async () => {
    const [w, member] = await suspended();
    await w.rejected('Il socio non è attivo.', 'suspend', { member });
  });
  test('Riattivazione', async () => {
    const [w, member] = await suspended();
    await w.ok('reactivate', { member });
    assert.equal((await w.sees(MARIO)).status, 'attivo');
  });
  test('Socio cessato', async () => {
    const [w, member] = await ceased();
    await w.rejected('Il socio non è sospeso.', 'reactivate', { member });
  });
  test('Cessazione', async () => {
    const [w] = await ceased();
    assert.equal((await w.sees(MARIO)).status, 'cessato');
  });
  test('Socio già cessato', async () => {
    const [w, member] = await ceased();
    await w.rejected('Il socio è già cessato.', 'cease', { member });
  });
});

describe('Module:Catalogo', () => {
  test('Nuovo libro', async () => {
    const w = await World.create();
    const { id } = await w.ok('add-book', ROSE);
    const b = await w.ok('book', { book: id });
    assert.deepEqual([b.title, b.copies], ['Il nome della rosa', []]);
  });
  test('Libro già in catalogo', async () => {
    const w = await World.create();
    await w.book(ROSE);
    await w.rejected('Il libro è già in catalogo.', 'add-book', { ...ROSE, title: 'Il nome della rosa (nuova edizione)', year: undefined });
  });
  for (const isbn of ['978-88-452-0001-4', '88-452-0001-9']) {
    test(`Stesso codice, scritto in modo diverso: ${isbn}`, async () => {
      const w = await World.create();
      await w.book(ROSE);
      await w.rejected('Il libro è già in catalogo.', 'add-book', { ...ROSE, isbn, year: undefined });
    });
  }
  test('Nuova copia', async () => {
    const w = await World.create();
    const book = await w.book(ROSE);
    await w.copy('C-041', book);
    const c = await w.ok('add-copy', { book });
    assert.deepEqual([c.code, c.status], ['C-042', 'disponibile']);
    assert.ok((await w.ok('book', { book })).copies.some((x) => x.code === 'C-042' && x.status === 'disponibile'));
  });

  const copyWorld = async (...actions) => {
    const w = await World.create();
    const copy = await w.copy('C-001');
    for (const a of actions) await w.ok(a, { copy });
    return [w, copy];
  };
  const onLoan = async () => { const [w, copy] = await copyWorld(); await w.member(MARIO); await w.loan(MARIO, 'C-001', '2026-03-10'); return [w, copy]; };

  test('Riparazione', async () => {
    const [w, copy] = await copyWorld();
    await w.ok('repair', { copy });
    assert.equal(await w.statusOf('C-001'), 'in riparazione');
  });
  test('Riparazione di una copia in prestito', async () => {
    const [w, copy] = await onLoan();
    await w.rejected('Solo una copia disponibile può andare in riparazione.', 'repair', { copy });
  });
  test('Rientro', async () => {
    const [w, copy] = await copyWorld('repair');
    await w.ok('repaired', { copy });
    assert.equal(await w.statusOf('C-001'), 'disponibile');
  });
  test('Copia non in riparazione', async () => {
    const [w, copy] = await copyWorld();
    await w.rejected('La copia non è in riparazione.', 'repaired', { copy });
  });
  test('Dismissione dalla riparazione', async () => {
    const [w, copy] = await copyWorld('repair');
    await w.ok('dismiss', { copy });
    assert.equal(await w.statusOf('C-001'), 'dismessa');
  });
  test('Dismissione di una copia in prestito', async () => {
    const [w, copy] = await onLoan();
    await w.rejected('Una copia in prestito non può essere dismessa.', 'dismiss', { copy });
  });
  test('Dismissione di una copia già dismessa', async () => {
    const [w, copy] = await copyWorld('dismiss');
    await w.rejected('La copia è già dismessa.', 'dismiss', { copy });
  });

  test('Ricerca per autore', async () => {
    const w = await World.create();
    const rose = await w.book(ROSE);
    await w.ok('add-copy', { book: rose });
    await w.ok('add-copy', { book: rose });
    const pendulum = await w.book({ title: 'Il pendolo di Foucault' });
    await w.member(MARIO);
    await w.ok('lend', { member: w.members[MARIO], copy: (await w.ok('add-copy', { book: pendulum })).id });
    await w.ok('add-copy', { book: await w.book({ title: 'Se questo è un uomo', authors: ['Primo Levi'] }) });
    await w.enter(MARIO, 'mario.rossi@example.org');
    const { rows } = await w.ok('catalogue', { search: 'eco' }, MARIO);
    assert.deepEqual(rows.map((r) => [r.title, r.authors, r.available]), [['Il nome della rosa', ['Umberto Eco'], 2], ['Il pendolo di Foucault', ['Umberto Eco'], 0]]);
  });

  const ask = (w, isbn) => w.request(`availability?isbn=${isbn}`, { method: 'GET', headers: { Authorization: `Bearer ${SERVICE_KEY}` } });
  test('Libro presente', async () => {
    const w = await World.create();
    const book = await w.book(ROSE);
    for (let i = 0; i < 2; i++) await w.ok('add-copy', { book });
    await w.member(MARIO);
    await w.ok('lend', { member: w.members[MARIO], copy: (await w.ok('add-copy', { book })).id });
    assert.equal((await ask(w, '9788845200014')).available, 2);
  });
  test('Libro sconosciuto', async () => {
    const w = await World.create();
    assert.equal((await ask(w, '9788804000013')).available, 'sconosciuto');
  });
});

describe('Module:Prestiti', () => {
  const start = async (today = '2026-03-10') => { const w = await World.create(today); await w.member(MARIO); return w; };
  const lend = (w, member, copy) => ['lend', { member: w.members[member], copy: w.copies[copy] }];

  test('Un socio con prestiti aperti non può cessare', async () => {
    const w = await start();
    await w.copy('C-001');
    await w.loan(MARIO, 'C-001', '2026-03-10');
    await w.rejected('Il socio ha ancora prestiti da restituire.', 'cease', { member: w.members[MARIO] });
    assert.equal((await w.sees(MARIO)).status, 'attivo');
  });
  test('Prestito normale', async () => {
    const w = await start();
    await w.copy('C-001');
    await w.ok(...lend(w, MARIO, 'C-001'));
    assert.deepEqual((await w.sees(MARIO)).loans.map((l) => [l.code, l.due]), [['C-001', '2026-04-09']]);
    assert.equal(await w.statusOf('C-001'), 'in prestito');
  });
  test('Limite raggiunto', async () => {
    const w = await World.create();
    await w.member(ANNA);
    await w.copy('C-002');
    await w.loans(ANNA, 5);
    await w.rejected('Il socio ha raggiunto il limite di prestiti.', ...lend(w, ANNA, 'C-002'));
    assert.equal(await w.statusOf('C-002'), 'disponibile');
  });
  test('Più motivi di rifiuto: vale il primo', async () => {
    const w = await World.create();
    const { id } = await w.member('Luca Verdi');
    await w.ok('suspend', { member: id });
    await w.ok('repair', { copy: await w.copy('C-003') });
    await w.rejected('La tessera del socio non è attiva.', ...lend(w, 'Luca Verdi', 'C-003'));
  });
  test('Socio con un prestito scaduto', async () => {
    const w = await start('2026-04-12');
    await w.copy('C-001');
    await w.copy('C-002');
    await w.loan(MARIO, 'C-001', '2026-03-10');
    await w.rejected('Il socio ha prestiti scaduti da restituire.', ...lend(w, MARIO, 'C-002'));
  });
  test('Copia non disponibile', async () => {
    const w = await start();
    await w.ok('repair', { copy: await w.copy('C-003') });
    await w.rejected('La copia non è disponibile.', ...lend(w, MARIO, 'C-003'));
  });

  const returned = async (today) => {
    const w = await start(today);
    await w.copy('C-001');
    const loan = await w.loan(MARIO, 'C-001', '2026-03-10');
    return [w, loan, await w.ok('give-back', { loan })];
  };
  test('Restituzione in ritardo', async () => {
    const [w, , { fine }] = await returned('2026-04-12');
    assert.equal(fine, 150);
    assert.equal(await w.statusOf('C-001'), 'disponibile');
  });
  test('Restituzione puntuale', async () => {
    const [w, , { fine }] = await returned('2026-04-09');
    assert.equal(fine, 0);
    assert.deepEqual((await w.sees(MARIO)).loans, []);
  });
  test('Prestito già chiuso', async () => {
    const [w, loan] = await returned('2026-04-01');
    await w.rejected('Il prestito è già stato chiuso.', 'give-back', { loan });
  });

  // Data di scadenza del Prestito: 2026-04-09.
  for (const [late, day, cents] of [[-5, '2026-04-04', 0], [0, '2026-04-09', 0], [1, '2026-04-10', 50], [39, '2026-05-18', 1950], [40, '2026-05-19', 2000], [100, '2026-07-18', 2000]]) {
    test(`Multe: ${late} giorni di ritardo`, async () => assert.equal((await returned(day))[2].fine, cents));
  }

  test('Promemoria solo a chi scade fra 3 giorni', async () => {
    const w = await start('2026-03-12');
    await w.member(ANNA);
    await w.copy('C-001');
    await w.copy('C-002');
    await w.loan(MARIO, 'C-001', '2026-03-10');
    await w.loan(ANNA, 'C-002', '2026-03-12');
    await onlyMario(w, '2026-04-06', '08:00');
  });
  const onlyMario = async (w, day, time) => {
    w.at(day, time);
    await w.service.tick();
    assert.deepEqual(w.inbox.map((m) => [m.to, m.subject, m.body]), [['mario.rossi@example.org', 'Il tuo prestito scade il 09/04/2026',
      'Ciao Mario, ti ricordiamo di restituire «Il nome della rosa»\nentro il 09/04/2026.']]);
  };
  const marioOnly = async () => { const w = await start('2026-03-10'); await w.copy('C-001'); await w.loan(MARIO, 'C-001', '2026-03-10'); return w; };
  test('Sistema fermo alle 08:00', async () => onlyMario(await marioOnly(), '2026-04-06', '10:30'));
  test('Sistema fermo per tutto il giorno', async () => {
    const w = await marioOnly();
    w.at('2026-04-07', '10:30');
    await w.service.tick();
    assert.deepEqual(w.inbox, []);
  });

  test('Chi ha la copia', async () => {
    const w = await start();
    const rose = await w.book(ROSE);
    await w.copy('C-001', rose);
    await w.copy('C-002', rose);
    await w.ok('dismiss', { copy: await w.copy('C-003', rose) });
    await w.copy('C-004', await w.book({ title: 'Se questo è un uomo', authors: ['Primo Levi'] }));
    await w.loan(MARIO, 'C-001', '2026-03-10');
    const { rows } = await w.ok('copies', { search: 'rosa' });
    assert.deepEqual(rows.map((r) => [r.code, r.title, r.status, r.loan && `${r.loan.member.name} ${r.loan.member.surname}`, r.loan && r.loan.due]), [
      ['C-001', 'Il nome della rosa', 'in prestito', 'Mario Rossi', '2026-04-09'],
      ['C-002', 'Il nome della rosa', 'disponibile', null, null],
    ]);
  });
});
