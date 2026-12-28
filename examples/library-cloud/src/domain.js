// Il programma Biblioteca: regole, azioni, reazione, interrogazioni. Nessuna dipendenza dal cloud:
// `ctx` = { db: { all(sql, ...valori), transaction(fn) }, now: istante in ms }.
import { addDays, dayOf, daysBetween, localMoment, shown } from './time.js';

export class Refused extends Error {}
const refuse = (message) => { throw new Refused(message); };

export const GENRES = ['romanzo', 'saggio', 'poesia', 'ragazzi', 'altro'];
const LOAN_DAYS = 30;
const MAX_LOANS = 5;
const REMIND_BEFORE = 3;
const PAGE = 50;

// Messaggi del programma, alla lettera.
const M = {
  emailTaken: 'Esiste già un socio con questo indirizzo email.',
  notActive: 'Il socio non è attivo.',
  notSuspended: 'Il socio non è sospeso.',
  alreadyCeased: 'Il socio è già cessato.',
  bookTaken: 'Il libro è già in catalogo.',
  repairOnlyAvailable: 'Solo una copia disponibile può andare in riparazione.',
  notInRepair: 'La copia non è in riparazione.',
  dismissOnLoan: 'Una copia in prestito non può essere dismessa.',
  alreadyDismissed: 'La copia è già dismessa.',
  cardNotActive: 'La tessera del socio non è attiva.',
  hasOverdue: 'Il socio ha prestiti scaduti da restituire.',
  copyNotAvailable: 'La copia non è disponibile.',
  limit: 'Il socio ha raggiunto il limite di prestiti.',
  stillOnLoan: 'Il socio ha ancora prestiti da restituire.',
  loanClosed: 'Il prestito è già stato chiuso.',
};

// Testi della release: valori non validi senza messaggio nel programma (elencati in .concept/release.md).
const R = {
  name: 'Scrivi il nome, al più 100 caratteri.',
  surname: 'Scrivi il cognome, al più 100 caratteri.',
  email: 'Scrivi un indirizzo email valido.',
  phone: 'Il numero di telefono non è valido.',
  isbn: 'Scrivi un codice ISBN valido, di 10 o 13 cifre.',
  title: 'Scrivi il titolo, al più 300 caratteri.',
  authors: 'Scrivi almeno un autore, al più 200 caratteri ciascuno.',
  year: "L'anno di pubblicazione deve essere un numero intero.",
  genre: 'Scegli il genere.',
  search: 'Scrivi il testo di ricerca, al più 200 caratteri.',
  member: 'Socio non trovato.',
  book: 'Libro non trovato.',
  copy: 'Copia non trovata.',
  loan: 'Prestito non trovato.',
};

// ---------------------------------------------------------------- confronto e ordinamento dei testi

/** Convenzione "Confronto testi": senza distinguere maiuscole e minuscole. */
export const key = (text) => text.trim().normalize('NFC').toLowerCase();
/** Ordine alfabetico: le lettere accentate stanno con le altre. */
const sortKey = (text) => key(text).normalize('NFD').replace(/\p{M}/gu, '');

// ---------------------------------------------------------------- ingressi

/** Un testo su una riga: vale senza spazi iniziali e finali; vuoto è mancante. */
function text(raw, max, message, optional = false) {
  const t = typeof raw === 'string' ? raw.trim().normalize('NFC') : '';
  if (!t && optional && (raw === undefined || raw === null || typeof raw === 'string')) return null;
  return t && [...t].length <= max && !/[\r\n\u2028\u2029\0]/.test(t) ? t : refuse(message);
}

function email(raw) {
  const t = text(raw, 254, R.email);
  return /^[^\s@<>(),;:\\"[\]\p{Cc}]+@[a-z0-9-]+(\.[a-z0-9-]+)+$/iu.test(t) ? t : refuse(R.email);
}

function phone(raw) {
  const t = text(raw, 200, R.phone, true);
  if (t === null) return null;
  const digits = t.replace(/\D/g, '').length;
  return /^\+?[\d ().\/-]+$/.test(t) && digits >= 5 && digits <= 15 ? t : refuse(R.phone);
}

/** La forma a 13 cifre, con cui due Codici ISBN si confrontano (Concept:Libro, Regole); null se non è valido. */
export function isbnKey(raw) {
  const t = raw.replace(/[-\s]/g, '').toUpperCase();
  if (/^\d{9}[\dX]$/.test(t)) {
    const sum = [...t].reduce((n, c, i) => n + (10 - i) * (c === 'X' ? 10 : Number(c)), 0);
    if (sum % 11) return null;
    const body = `978${t.slice(0, 9)}`;
    return body + (10 - (weighted(body) % 10)) % 10;
  }
  return /^97[89]\d{10}$/.test(t) && weighted(t) % 10 === 0 ? t : null;
}
const weighted = (digits) => [...digits].reduce((n, c, i) => n + Number(c) * (i % 2 ? 3 : 1), 0);

function isbn(raw) {
  const t = text(raw, 200, R.isbn);
  return { text: t, key: isbnKey(t) ?? refuse(R.isbn) };
}

function year(raw) {
  if (raw === undefined || raw === null || (typeof raw === 'string' && !raw.trim())) return null;
  const n = typeof raw === 'string' && /^\s*-?\d{1,9}\s*$/.test(raw) ? Number(raw) : raw;
  return Number.isSafeInteger(n) ? n : refuse(R.year);
}

function authors(raw) {
  if (!Array.isArray(raw)) refuse(R.authors);
  const list = raw.map((a) => text(a, 200, R.authors, true)).filter((a) => a !== null);
  return list.length ? list : refuse(R.authors);
}

const genre = (raw) => (GENRES.includes(raw) ? raw : refuse(R.genre));

// ---------------------------------------------------------------- letture

const one = (ctx, sql, ...v) => ctx.db.all(sql, ...v)[0];
const byId = (table, message) => (ctx, id) => (Number.isSafeInteger(id) && one(ctx, `SELECT * FROM ${table} WHERE id = ?`, id)) || refuse(message);
const memberById = byId('member', R.member);
const bookById = byId('book', R.book);
const copyById = byId('copy', R.copy);
const loanById = byId('loan', R.loan);

const today = (ctx) => dayOf(ctx.now);

// ---------------------------------------------------------------- Concept:Prestito, Regole

/** La Data di scadenza è la Data di inizio più 30 giorni. */
const dueOf = (loan) => addDays(loan.start, LOAN_DAYS);
/** Un Prestito attivo è scaduto quando la Data di scadenza è prima di oggi: iniziato prima di questo giorno. */
const overdueBefore = (ctx) => addDays(today(ctx), -LOAN_DAYS);
const isOverdue = (ctx, loan) => loan.returned === null && dueOf(loan) < today(ctx);

const activeLoans = (ctx, memberId) => ctx.db.all('SELECT * FROM loan WHERE member_id = ? AND returned IS NULL ORDER BY start, id', memberId);
const hasOverdue = (ctx, memberId) => activeLoans(ctx, memberId).some((l) => isOverdue(ctx, l));

/** I vincoli sempre veri su un Socio e i suoi Prestiti: si controllano dopo gli effetti. */
function checkMember(ctx, memberId) {
  const count = activeLoans(ctx, memberId).length;
  if (count > MAX_LOANS) refuse(M.limit);
  if (count > 0 && memberById(ctx, memberId).status === 'cessato') refuse(M.stillOnLoan);
}

/** Procedure:Calcola multa, in centesimi. */
function fine(loan) {
  const late = daysBetween(dueOf(loan), loan.returned);
  return late <= 0 ? 0 : Math.min(late * 50, 2000);
}

// ---------------------------------------------------------------- precondizioni: il primo motivo di rifiuto, o null

const first = (...rules) => rules.find(([ok]) => !ok())?.[1] ?? null;
const inState = (item, state, message) => [() => item.status === state, message];
const notInState = (item, state, message) => [() => item.status !== state, message];

const cannot = {
  suspend: (m) => first(inState(m, 'attivo', M.notActive)),
  reactivate: (m) => first(inState(m, 'sospeso', M.notSuspended)),
  cease: (m) => first(notInState(m, 'cessato', M.alreadyCeased)),
  repair: (c) => first(inState(c, 'disponibile', M.repairOnlyAvailable)),
  repaired: (c) => first(inState(c, 'in riparazione', M.notInRepair)),
  dismiss: (c) => first(notInState(c, 'in prestito', M.dismissOnLoan), notInState(c, 'dismessa', M.alreadyDismissed)),
  lend: (ctx, m, c) => first(inState(m, 'attivo', M.cardNotActive), [() => !hasOverdue(ctx, m.id), M.hasOverdue], inState(c, 'disponibile', M.copyNotAvailable)),
  giveBack: (l) => first([() => l.returned === null, M.loanClosed]),
};
const demand = (reason) => { if (reason) refuse(reason); };

// ---------------------------------------------------------------- effetti

const nextNumber = (ctx, table) => (one(ctx, `SELECT MAX(number) AS n FROM ${table}`).n ?? 0) + 1;
const setStatus = (ctx, table, item, status) => ctx.db.all(`UPDATE ${table} SET status = ? WHERE id = ?`, status, item.id);
const insert = (ctx, sql, ...v) => ctx.db.all(`${sql} RETURNING id`, ...v)[0].id;

/** Garanzia: chi ha eseguito l'azione e quando. */
const record = (ctx, me, action, subject) =>
  ctx.db.all('INSERT INTO journal (at, who, action, subject) VALUES (?, ?, ?, ?)', localMoment(ctx.now), me.label, action, subject);

function changeMember(ctx, body, rule, status) {
  const m = memberById(ctx, body.member);
  demand(rule(m));
  setStatus(ctx, 'member', m, status);
  checkMember(ctx, m.id);
  return memberView(memberById(ctx, m.id));
}

function changeCopy(ctx, me, body, rule, status, action) {
  const c = copyById(ctx, body.copy);
  demand(rule(c));
  setStatus(ctx, 'copy', c, status);
  record(ctx, me, action, c.code);
  return copyView(copyById(ctx, c.id));
}

// ---------------------------------------------------------------- azioni: tutte di un Bibliotecario

const ACTIONS = {
  // Action:Iscrivi socio
  enrol(ctx, me, b) {
    const v = { name: text(b.name, 100, R.name), surname: text(b.surname, 100, R.surname), email: email(b.email), phone: phone(b.phone) };
    if (one(ctx, 'SELECT id FROM member WHERE email_key = ?', key(v.email))) refuse(M.emailTaken);
    const number = nextNumber(ctx, 'member');
    const id = insert(ctx, `INSERT INTO member (number, card, name, surname, email, phone, joined, status, surname_key, email_key, surname_sort, name_sort)
      VALUES (?, ?, ?, ?, ?, ?, ?, 'attivo', ?, ?, ?, ?)`,
    number, `T-${String(number).padStart(5, '0')}`, v.name, v.surname, v.email, v.phone, today(ctx), key(v.surname), key(v.email), sortKey(v.surname), sortKey(v.name));
    return memberView(memberById(ctx, id));
  },
  // Action:Sospendi socio, Action:Riattiva socio, Action:Cessa socio
  suspend: (ctx, me, b) => changeMember(ctx, b, cannot.suspend, 'sospeso'),
  reactivate: (ctx, me, b) => changeMember(ctx, b, cannot.reactivate, 'attivo'),
  cease: (ctx, me, b) => changeMember(ctx, b, cannot.cease, 'cessato'),

  // Action:Aggiungi libro
  'add-book'(ctx, me, b) {
    const v = { isbn: isbn(b.isbn), title: text(b.title, 300, R.title), authors: authors(b.authors), year: year(b.year), genre: genre(b.genre) };
    if (one(ctx, 'SELECT id FROM book WHERE isbn_key = ?', v.isbn.key)) refuse(M.bookTaken);
    const id = insert(ctx, 'INSERT INTO book (isbn, isbn_key, title, title_key, title_sort, year, genre) VALUES (?, ?, ?, ?, ?, ?, ?)',
      v.isbn.text, v.isbn.key, v.title, key(v.title), sortKey(v.title), v.year, v.genre);
    for (const a of v.authors) ctx.db.all('INSERT INTO author (book_id, name, name_key) VALUES (?, ?, ?)', id, a, key(a));
    return { id };
  },
  // Action:Aggiungi copia
  'add-copy'(ctx, me, b) {
    const book = bookById(ctx, b.book);
    const number = nextNumber(ctx, 'copy');
    const code = `C-${String(number).padStart(3, '0')}`;
    const id = insert(ctx, "INSERT INTO copy (number, code, book_id, status) VALUES (?, ?, ?, 'disponibile')", number, code, book.id);
    record(ctx, me, 'Aggiungi copia', code);
    return copyView(copyById(ctx, id));
  },
  // Action:Manda in riparazione, Action:Rientro da riparazione, Action:Dismetti copia
  repair: (ctx, me, b) => changeCopy(ctx, me, b, cannot.repair, 'in riparazione', 'Manda in riparazione'),
  repaired: (ctx, me, b) => changeCopy(ctx, me, b, cannot.repaired, 'disponibile', 'Rientro da riparazione'),
  dismiss: (ctx, me, b) => changeCopy(ctx, me, b, cannot.dismiss, 'dismessa', 'Dismetti copia'),

  // Action:Presta copia
  lend(ctx, me, b) {
    const m = memberById(ctx, b.member);
    const c = copyById(ctx, b.copy);
    demand(cannot.lend(ctx, m, c));
    const id = insert(ctx, 'INSERT INTO loan (member_id, copy_id, start) VALUES (?, ?, ?)', m.id, c.id, today(ctx));
    setStatus(ctx, 'copy', c, 'in prestito');
    checkMember(ctx, m.id);
    record(ctx, me, 'Presta copia', `${c.code} a ${m.card}`);
    return { id, due: dueOf(loanById(ctx, id)) };
  },
  // Action:Restituisci copia: restituisce la Multa del Prestito
  'give-back'(ctx, me, b) {
    const loan = loanById(ctx, b.loan);
    demand(cannot.giveBack(loan));
    loan.returned = today(ctx);
    const cents = fine(loan);
    ctx.db.all('UPDATE loan SET returned = ?, fine_cents = ? WHERE id = ?', loan.returned, cents, loan.id);
    const c = copyById(ctx, loan.copy_id);
    setStatus(ctx, 'copy', c, 'disponibile');
    checkMember(ctx, loan.member_id);
    record(ctx, me, 'Restituisci copia', `${c.code} da ${memberById(ctx, loan.member_id).card}`);
    return { fine: cents };
  },
};

// ---------------------------------------------------------------- interrogazioni e dati delle schermate

const person = (m) => ({ id: m.id, name: m.name, surname: m.surname, card: m.card });
const memberView = (m) => ({ ...person(m), status: m.status, email: m.email, phone: m.phone, joined: m.joined });
const copyView = (c) => ({ id: c.id, code: c.code, status: c.status });
const authorsOf = (ctx, bookId) => ctx.db.all('SELECT name FROM author WHERE book_id = ? ORDER BY id', bookId).map((a) => a.name);
const availableOf = (ctx, bookId) => one(ctx, "SELECT COUNT(*) AS n FROM copy WHERE book_id = ? AND status = 'disponibile'", bookId).n;
const titleOf = (ctx, copy) => bookById(ctx, copy.book_id).title;

/** Una parte dell'elenco, e se ce n'è ancora (D-06). */
function page(ctx, from, sql, values, view) {
  const start = Number.isSafeInteger(from) && from > 0 ? from : 0;
  const rows = ctx.db.all(`${sql} LIMIT ${PAGE + 1} OFFSET ?`, ...values, start);
  return { rows: rows.slice(0, PAGE).map(view), next: rows.length > PAGE ? start + PAGE : null };
}

const search = (raw) => { const t = text(raw, 200, R.search, true); return t && key(t); };

const STAFF = {
  // Screen:Banco
  desk: (ctx) => ({ overdue: one(ctx, 'SELECT COUNT(*) AS n FROM loan WHERE returned IS NULL AND start < ?', overdueBefore(ctx)).n }),

  // Query:Elenco soci
  members(ctx, me, b) {
    const q = search(b.search);
    return page(ctx, b.from, `SELECT * FROM member ${q ? 'WHERE instr(surname_key, ?) > 0 OR instr(lower(card), ?) > 0' : ''}
      ORDER BY surname_sort, name_sort, id`, q ? [q, q] : [], (m) => ({ ...person(m), status: m.status }));
  },

  // Screen:Scheda socio
  member(ctx, me, b) {
    const m = memberById(ctx, b.member);
    const loans = activeLoans(ctx, m.id);
    return {
      ...memberView(m),
      overdue: loans.some((l) => isOverdue(ctx, l)),
      loans: loans.map((l) => { const c = copyById(ctx, l.copy_id); return { id: l.id, code: c.code, title: titleOf(ctx, c), due: dueOf(l), overdue: isOverdue(ctx, l) }; }),
      cannot: { suspend: cannot.suspend(m), reactivate: cannot.reactivate(m), cease: cannot.cease(m) },
    };
  },

  // Query:Cerca copia; con `member`, anche se la Copia gli si può prestare
  copies(ctx, me, b) {
    const q = search(b.search) ?? refuse(R.search);
    const m = b.member === undefined ? null : memberById(ctx, b.member);
    return page(ctx, b.from, `SELECT copy.*, book.title FROM copy JOIN book ON book.id = copy.book_id
      WHERE copy.status <> 'dismessa' AND (instr(lower(copy.code), ?) > 0 OR instr(book.title_key, ?) > 0) ORDER BY copy.number`, [q, q], (c) => {
      const l = one(ctx, 'SELECT * FROM loan WHERE copy_id = ? AND returned IS NULL', c.id);
      return {
        ...copyView(c), title: c.title,
        loan: l ? { id: l.id, member: person(memberById(ctx, l.member_id)), due: dueOf(l) } : null,
        ...(m && { cannotLend: cannot.lend(ctx, m, c) }),
      };
    });
  },

  // Screen:Scheda libro
  book(ctx, me, b) {
    const k = bookById(ctx, b.book);
    return {
      id: k.id, isbn: k.isbn, title: k.title, authors: authorsOf(ctx, k.id), year: k.year, genre: k.genre,
      copies: ctx.db.all('SELECT * FROM copy WHERE book_id = ? ORDER BY number', k.id).map((c) => ({
        ...copyView(c), cannot: { repair: cannot.repair(c), repaired: cannot.repaired(c), dismiss: cannot.dismiss(c) },
      })),
    };
  },

  // Query:Prestiti scaduti
  overdue: (ctx, me, b) => page(ctx, b.from, `SELECT loan.*, member.name, member.surname, member.card, book.title FROM loan
    JOIN member ON member.id = loan.member_id JOIN copy ON copy.id = loan.copy_id JOIN book ON book.id = copy.book_id
    WHERE returned IS NULL AND start < ? ORDER BY start, surname_sort, loan.id`, [overdueBefore(ctx)], (l) => ({
    member: { id: l.member_id, name: l.name, surname: l.surname, card: l.card }, title: l.title, due: dueOf(l), late: daysBetween(dueOf(l), today(ctx)),
  })),
};

// Query:Catalogo, di un Bibliotecario o di un Socio
function catalogue(ctx, me, b) {
  const q = search(b.search);
  return page(ctx, b.from, `SELECT * FROM book ${q ? `WHERE instr(title_key, ?) > 0
    OR id IN (SELECT book_id FROM author WHERE instr(name_key, ?) > 0)` : ''} ORDER BY title_sort, id`, q ? [q, q] : [],
  (k) => ({ id: k.id, title: k.title, authors: authorsOf(ctx, k.id), available: availableOf(ctx, k.id) }));
}

const MEMBER = {
  // Query:I miei prestiti
  'my-loans': (ctx, me) => activeLoans(ctx, me.member).map((l) => ({ title: titleOf(ctx, copyById(ctx, l.copy_id)), due: dueOf(l), overdue: isOverdue(ctx, l) })),
};

const who = (ctx, me) => ({ role: me.role, name: me.name });
const COMMANDS = {
  staff: { me: who, catalogue, ...STAFF, ...ACTIONS },
  member: { me: who, catalogue, ...MEMBER },
};

/** Esegue un'azione o un'interrogazione per chi la chiede; `undefined` se per il suo ruolo non esiste. */
export function perform(ctx, me, name, body) {
  if (!Object.hasOwn(COMMANDS[me.role], name)) return undefined;
  const input = body !== null && typeof body === 'object' && !Array.isArray(body) ? body : {};
  const run = () => COMMANDS[me.role][name](ctx, me, input);
  return Object.hasOwn(ACTIONS, name) ? ctx.db.transaction(run) : run();
}

/** Service:Disponibilità libro */
export function availability(ctx, raw) {
  const book = one(ctx, 'SELECT id FROM book WHERE isbn_key = ?', isbn(raw).key);
  return book ? availableOf(ctx, book.id) : 'sconosciuto';
}

/** Actor:Socio: un Socio non cessato, riconosciuto dal suo Indirizzo email. */
export const memberByEmail = (ctx, emailKey) => one(ctx, "SELECT * FROM member WHERE email_key = ? AND status <> 'cessato'", emailKey);

// ---------------------------------------------------------------- Reaction:Promemoria di scadenza

export const REMINDER_TIME = '08:00';

/** Una volta al giorno, dalle 08:00 in poi: se il sistema era fermo, appena riparte nello stesso giorno. */
export function remind(ctx) {
  const [day, time] = localMoment(ctx.now).split(' ');
  if (time < REMINDER_TIME) return;
  ctx.db.transaction(() => {
    if (ctx.db.all('INSERT OR IGNORE INTO reminder_day (day) VALUES (?) RETURNING day', day).length === 0) return;
    for (const l of ctx.db.all('SELECT * FROM loan WHERE returned IS NULL AND start = ? ORDER BY id', addDays(day, REMIND_BEFORE - LOAN_DAYS))) {
      const m = memberById(ctx, l.member_id);
      // Message:Promemoria scadenza
      queue(ctx, {
        address: m.email,
        subject: `Il tuo prestito scade il ${shown(dueOf(l))}`,
        body: `Ciao ${m.name}, ti ricordiamo di restituire «${titleOf(ctx, copyById(ctx, l.copy_id))}»\nentro il ${shown(dueOf(l))}.`,
      });
    }
  });
}

/** External:Posta, Invia messaggio: si mette in coda, nella stessa transazione dei dati. */
export const queue = (ctx, { address, subject, body, expires = null }) =>
  ctx.db.all("INSERT INTO message (address, subject, body, status, attempts, next_at, expires_at) VALUES (?, ?, ?, 'pending', 0, ?, ?)", address, subject, body, ctx.now, expires);
