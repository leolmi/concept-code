// Per chi installa.
//   node tools/admin.js service-key <nome>             crea una chiave per Disponibilità libro (D-07)
//   node tools/admin.js journal <indirizzo>            il registro delle azioni (D-08); serve INSTALL_KEY
//   node tools/admin.js undeliverable <indirizzo>      i messaggi non recapitabili (D-04); serve INSTALL_KEY
import { createHash, randomBytes } from 'node:crypto';

const [command, target] = process.argv.slice(2);
if (command === 'service-key' && /^[\w-]+$/.test(target ?? '')) {
  const key = randomBytes(24).toString('hex');
  console.log(`Chiave per ${target}, da consegnare a chi la userà (non si vedrà più):\n${key}\n`);
  console.log(`Da aggiungere a SERVICE_KEYS (voci separate da virgola):\n${target}:${createHash('sha256').update(key).digest('hex')}`);
} else if (['journal', 'undeliverable'].includes(command) && target && process.env.INSTALL_KEY) {
  const res = await fetch(`${new URL(target).origin}/api/install/${command}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${process.env.INSTALL_KEY}` }, body: '{}',
  });
  if (!res.ok) { console.error(`Non riuscito (${res.status}).`); process.exit(1); }
  for (const row of (await res.json()).result) console.log(Object.values(row).map((v) => JSON.stringify(v)).join('  '));
} else {
  console.error('uso: node tools/admin.js service-key <nome> | journal <indirizzo> | undeliverable <indirizzo>');
  process.exit(2);
}
