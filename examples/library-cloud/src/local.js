// Prova sul proprio computer: `node src/local.js [porta]`. Dati in `data/biblioteca.db`.
// Le email non partono: si scrivono qui, nel terminale.
import { createServer } from 'node:http';
import { mkdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createService, parseLibrarians, parseServiceKeys } from './service.js';
import { openDatabase } from './sqlite.js';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const FILES = { '/': ['index.html', 'text/html'], '/app.js': ['app.js', 'text/javascript'], '/style.css': ['style.css', 'text/css'] };
const port = Number(process.argv[2] ?? 8787);
const file = process.env.LIBRARY_DB ?? join(ROOT, 'data', 'biblioteca.db');
mkdirSync(dirname(file), { recursive: true });
const { handle, tick, nextWake } = createService({
  db: openDatabase(file), librarians: parseLibrarians(process.env.LIBRARIANS), serviceKeys: parseServiceKeys(process.env.SERVICE_KEYS),
  installKey: process.env.INSTALL_KEY,
  post: async ({ to, subject, body }) => { console.log(`\n--- email a ${to}\n${subject}\n\n${body}\n---`); return 'sent'; },
});

let timer;
async function work() {
  clearTimeout(timer);
  await tick();
  timer = setTimeout(work, Math.min(nextWake() - Date.now(), 36e5));
}
await work();

createServer(async (req, res) => {
  const path = req.url.split('?')[0];
  if (path.startsWith('/api/')) {
    const chunks = [];
    for await (const c of req) chunks.push(c);
    const body = ['GET', 'HEAD'].includes(req.method) ? undefined : Buffer.concat(chunks);
    const out = await handle(new Request(`http://${req.headers.host}${req.url}`, { method: req.method, headers: req.headers, body }));
    res.writeHead(out.status, Object.fromEntries(out.headers));
    res.end(await out.text());
    work();
  } else if (FILES[path]) {
    res.writeHead(200, { 'Content-Type': `${FILES[path][1]}; charset=utf-8` });
    res.end(readFileSync(join(ROOT, 'public', FILES[path][0])));
  } else {
    res.writeHead(404);
    res.end();
  }
}).listen(port, '127.0.0.1', () => console.log(`Biblioteca 1.2: http://127.0.0.1:${port}/  (Ctrl+C per chiudere)`));
