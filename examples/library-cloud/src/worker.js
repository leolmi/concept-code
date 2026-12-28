// Cloudflare: le pagine sono file statici; `/api/` va all'unico oggetto che conserva i dati (D-01).
import { connect } from 'cloudflare:sockets';
import { send } from './mail.js';
import { createService, parseLibrarians, parseServiceKeys } from './service.js';

export default {
  fetch(request, env) {
    if (!new URL(request.url).pathname.startsWith('/api/')) return new Response(null, { status: 404 });
    return env.LIBRARY.get(env.LIBRARY.idFromName('library')).fetch(request);
  },
};

/** Il collegamento alla casella, come lo vuole `mail.js`. */
function opener(host, port) {
  return async () => {
    let socket = connect({ hostname: host, port }, { secureTransport: port === 465 ? 'on' : 'starttls', allowHalfOpen: false });
    let reader, writer, decoder;
    const attach = () => { reader = socket.readable.getReader(); writer = socket.writable.getWriter(); decoder = new TextDecoder(); };
    attach();
    const timer = setTimeout(() => socket.close(), 30_000);
    return {
      read: async () => { const { value, done } = await reader.read(); return done ? '' : decoder.decode(value, { stream: true }); },
      write: (text) => writer.write(new TextEncoder().encode(text)),
      startTls: () => { reader.releaseLock(); writer.releaseLock(); socket = socket.startTls(); attach(); },
      close: async () => { clearTimeout(timer); await Promise.resolve(socket.close()).catch(() => {}); },
    };
  };
}

export class Library {
  constructor(ctx, env) {
    this.storage = ctx.storage;
    const db = {
      all: (sql, ...values) => ctx.storage.sql.exec(sql, ...values).toArray(),
      transaction: (fn) => ctx.storage.transactionSync(fn),
    };
    const port = Number(env.SMTP_PORT ?? 465);
    const mailbox = { open: opener(env.SMTP_HOST, port), port, user: env.SMTP_USER, password: env.SMTP_PASSWORD, from: env.MAIL_FROM };
    this.service = createService({
      db, librarians: parseLibrarians(env.LIBRARIANS), serviceKeys: parseServiceKeys(env.SERVICE_KEYS), installKey: env.INSTALL_KEY,
      post: (message) => send(mailbox, message),
    });
  }

  async fetch(request) {
    const response = await this.service.handle(request);
    await this.arm();
    return response;
  }

  async alarm() {
    await this.service.tick();
    this.armed = undefined;
    await this.arm();
  }

  /** La sveglia sta sempre al prossimo lavoro; si scrive solo se cambia. */
  async arm() {
    const next = this.service.nextWake();
    if (this.armed !== undefined && this.armed <= next) return;
    await this.storage.setAlarm(next);
    this.armed = next;
  }
}
