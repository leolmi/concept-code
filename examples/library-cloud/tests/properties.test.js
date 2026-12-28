// Un test per ogni proprietà del programma: molte sequenze casuali di azioni, sempre uguali (seme fisso).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { ROSE, World } from './world.js';

function random(seed) {
  return (n) => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return Math.floor((seed / 2 ** 32) * n);
  };
}

async function explore(check) {
  let done = 0;
  for (let seed = 1; seed <= 12; seed++) {
    const pick = random(seed);
    const w = await World.create();
    const members = [];
    for (const n of ['Mario Rossi', 'Anna Bianchi', 'Luca Verdi']) members.push((await w.member(n)).id);
    const book = await w.book(ROSE);
    const copies = [];
    for (let i = 0; i < 8; i++) copies.push((await w.ok('add-copy', { book })).id);
    const loans = [];
    for (let step = 0; step < 60; step++) {
      if (pick(6) === 0) w.now += pick(12) * 864e5;
      const member = members[pick(3)];
      const copy = copies[pick(8)];
      const [action, body] = [
        ['lend', { member, copy }], ['lend', { member, copy }], ['lend', { member, copy }], ['give-back', { loan: loans[pick(loans.length || 1)] }],
        ['give-back', { loan: loans[pick(loans.length || 1)] }], ['repair', { copy }], ['repaired', { copy }],
        [['suspend', 'reactivate', 'reactivate', 'cease', 'dismiss'][pick(5)], { member, copy }],
      ][pick(8)];
      const r = await w.does(action, body);
      if (r.status === 200) { done++; if (action === 'lend') loans.push(r.result.id); }
      const active = [];
      for (const m of members) active.push(...(await w.ok('member', { member: m })).loans.map((l) => l.code));
      check(active, (await w.ok('book', { book })).copies);
    }
  }
  assert.ok(done > 200, `solo ${done} azioni riuscite`);
}

test('Concept:Prestito: una Copia non è mai in due Prestiti attivi', () => explore((active) => {
  assert.equal(new Set(active).size, active.length);
}));

test('Concept:Prestito: una Copia è in prestito se e solo se esiste un Prestito attivo di quella Copia', () => explore((active, copies) => {
  assert.deepEqual(copies.filter((c) => c.status === 'in prestito').map((c) => c.code).sort(), [...active].sort());
}));
