// Le richieste: riconosce chi esegue (D-03), chiama il dominio, risponde in JSON; e il lavoro a tempo:
// promemoria (D-05) e coda della Posta (D-04). Lo stesso codice gira nel Durable Object e in locale.
import * as domain from './domain.js';
import { SCHEMA } from './schema.js';
import { addDays, instantOf, localMoment } from './time.js';

const COOKIE = 'biblioteca';
const MINUTE = 6e4;
const TICKET = 15 * MINUTE;
const SESSION = 90 * 24 * 60 * MINUTE;

const hex = (bytes) => [...new Uint8Array(bytes)].map((b) => b.toString(16).padStart(2, '0')).join('');
export const hash = async (secret) => hex(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(secret)));
const newSecret = () => hex(crypto.getRandomValues(new Uint8Array(20)));

const json = (status, body, headers = {}) => new Response(JSON.stringify(body), {
  status, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff', ...headers },
});

/** "Nome Cognome <indirizzo>; …" */
export function parseLibrarians(text = '') {
  return text.split(';').map((x) => /^\s*(.+?)\s*<\s*(\S+@\S+)\s*>\s*$/.exec(x)).filter(Boolean).map(([, name, email]) => ({ name, email: domain.key(email) }));
}
/** "nome:impronta, …" */
export const parseServiceKeys = (text = '') => text.split(',').map((x) => x.trim().split(':')[1]).filter(Boolean);

/**
 * @param db adattatore SQLite; @param librarians [{ name, email }]; @param serviceKeys impronte delle chiavi (D-07);
 * @param installKey segreto di chi installa; @param post (messaggio) => 'sent' | 'undeliverable', o un errore
 */
export function createService({ db, librarians = [], serviceKeys = [], installKey, post, clock = Date.now }) {
  for (const statement of SCHEMA) db.all(statement);
  const context = () => ({ db, now: clock() });
  const one = (sql, ...v) => db.all(sql, ...v)[0];

  // -------------------------------------------------------------- accesso

  function person(emailKey) {
    const staff = librarians.find((l) => l.email === emailKey);
    if (staff) return { role: 'staff', name: staff.name, label: `${staff.name} <${staff.email}>` };
    const m = domain.memberByEmail(context(), emailKey);
    return m && { role: 'member', name: m.name, label: m.card, member: m.id };
  }

  /** Mette in coda il collegamento per entrare; chi chiede non viene a sapere se l'indirizzo è conosciuto. */
  async function requestLink(body, origin) {
    const emailKey = typeof body?.email === 'string' ? domain.key(body.email) : '';
    const secret = newSecret();
    const digest = await hash(secret);
    const now = clock();
    db.transaction(() => {
      db.all('DELETE FROM ticket WHERE created_at < ?', now - TICKET);
      db.all('DELETE FROM session WHERE expires_at < ?', now);
      if (!person(emailKey) || one('SELECT 1 FROM ticket WHERE email_key = ? AND created_at > ?', emailKey, now - MINUTE)) return;
      db.all('INSERT INTO ticket (hash, email_key, created_at) VALUES (?, ?, ?)', digest, emailKey, now);
      domain.queue(context(), {
        address: emailKey, expires: now + TICKET, subject: 'Il tuo collegamento per entrare in Biblioteca',
        body: `Per entrare apri questo collegamento entro 15 minuti:\n${origin}/#k=${secret}\n\nSe non l'hai chiesto tu, ignora questo messaggio.`,
      });
    });
  }

  async function enter(body, secure) {
    const digest = await hash(typeof body?.key === 'string' ? body.key : '');
    const secret = newSecret();
    const session = await hash(secret);
    const now = clock();
    const me = db.transaction(() => {
      const ticket = db.all('DELETE FROM ticket WHERE hash = ? AND created_at >= ? RETURNING email_key', digest, now - TICKET)[0];
      const found = ticket && person(ticket.email_key);
      if (found) db.all('INSERT INTO session (hash, email_key, expires_at) VALUES (?, ?, ?)', session, ticket.email_key, now + SESSION);
      return found;
    });
    return me ? json(200, {}, { 'Set-Cookie': cookieFor(secret, SESSION / 1000, secure) }) : json(401, {});
  }

  const cookieFor = (value, age, secure) => `${COOKIE}=${value}; Path=/api; Max-Age=${age}; HttpOnly; SameSite=Strict${secure ? '; Secure' : ''}`;
  const sessionHash = async (request) => hash(new RegExp(`(?:^|;\\s*)${COOKIE}=([0-9a-f]+)`).exec(request.headers.get('Cookie') ?? '')?.[1] ?? '');

  async function performer(request) {
    const s = one('SELECT email_key FROM session WHERE hash = ? AND expires_at > ?', await sessionHash(request), clock());
    return s && person(s.email_key);
  }

  const bearer = async (request) => hash((request.headers.get('Authorization') ?? '').replace(/^Bearer /, ''));

  // -------------------------------------------------------------- richieste

  async function route(request) {
    const url = new URL(request.url);
    const path = url.pathname.replace(/^\/api\//, '');

    // Service:Disponibilità libro (D-07)
    if (path === 'availability') {
      if (request.method !== 'GET') return json(405, {});
      if (!serviceKeys.includes(await bearer(request))) return json(401, {});
      return json(200, { available: domain.availability(context(), url.searchParams.get('isbn')) });
    }

    if (request.method !== 'POST') return json(405, {});
    // Solo dalla pagina stessa: un altro sito non può far eseguire azioni a chi è collegato.
    const origin = request.headers.get('Origin');
    if (origin && origin !== url.origin) return json(403, {});
    if (!(request.headers.get('Content-Type') ?? '').startsWith('application/json')) return json(415, {});
    const raw = await request.text();
    if (raw.length > 50_000) return json(413, {});
    let body;
    try { body = JSON.parse(raw || '{}'); } catch { return json(400, {}); }
    const secure = url.protocol === 'https:';

    if (path === 'request-link') { await requestLink(body, url.origin); return json(200, {}); }
    if (path === 'enter') return enter(body, secure);
    if (path === 'leave') {
      db.all('DELETE FROM session WHERE hash = ?', await sessionHash(request));
      return json(200, {}, { 'Set-Cookie': cookieFor('', 0, secure) });
    }
    if (path === 'install/journal' || path === 'install/undeliverable') {
      if (!installKey || (await bearer(request)) !== (await hash(installKey))) return json(401, {});
      return json(200, { result: path === 'install/journal' ? db.all('SELECT at, who, action, subject FROM journal ORDER BY id DESC LIMIT 1000')
        : db.all("SELECT address, subject FROM message WHERE status = 'undeliverable' ORDER BY id DESC LIMIT 1000") });
    }

    const me = await performer(request);
    if (!me) return json(401, {});
    const result = domain.perform(context(), me, path, body);
    return result === undefined ? json(404, {}) : json(200, { result });
  }

  async function handle(request) {
    try {
      return await route(request);
    } catch (e) {
      if (e instanceof domain.Refused) return json(409, { refused: e.message });
      console.error(e);
      return json(500, {});
    }
  }

  // -------------------------------------------------------------- lavoro a tempo

  let busy = false;

  /** Ciò che è da fare adesso: il promemoria del giorno, poi i messaggi in coda. */
  async function tick() {
    if (busy) return;
    busy = true;
    try {
      domain.remind(context());
      for (const m of db.all("SELECT * FROM message WHERE status = 'pending' AND next_at <= ? ORDER BY id LIMIT 50", clock())) {
        let status;
        if (m.expires_at !== null && m.expires_at < clock()) status = 'expired';
        else {
          try {
            status = await post({ to: m.address, subject: m.subject, body: m.body, now: clock(), id: `${m.id}.${m.next_at}` });
          } catch (e) {
            console.error(e.message);
            // Se non risponde si riprova, a intervalli crescenti fino a 6 ore: il messaggio non va perso.
            db.all('UPDATE message SET attempts = attempts + 1, next_at = ? WHERE id = ?', clock() + Math.min(2 ** m.attempts, 360) * MINUTE, m.id);
            continue;
          }
        }
        // Del messaggio concluso resta l'esito, non il testo: può contenere un collegamento per entrare.
        db.all("UPDATE message SET status = ?, body = '' WHERE id = ?", status, m.id);
      }
    } finally {
      busy = false;
    }
  }

  /** L'istante del prossimo lavoro. */
  function nextWake() {
    const now = clock();
    const [day] = localMoment(now).split(' ');
    const done = one('SELECT 1 AS yes FROM reminder_day WHERE day = ?', day);
    const reminder = instantOf(done ? addDays(day, 1) : day, domain.REMINDER_TIME);
    const mail = one("SELECT MIN(next_at) AS at FROM message WHERE status = 'pending'").at;
    return Math.max(now, Math.min(reminder, mail ?? Infinity));
  }

  return { handle, tick, nextWake };
}
