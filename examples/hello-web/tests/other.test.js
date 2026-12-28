// Prove non derivate da esempi (contate a parte): regole che nessun esempio copre, e la pagina.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { greet } = require('../site/greetings.js');

const REFUSAL = 'Scrivi il tuo nome, al più 50 caratteri.';
const read = (file) => fs.readFileSync(path.join(__dirname, '..', 'site', file), 'utf8');

test('Nome di 50 caratteri', () => {
  assert.deepEqual(greet('a'.repeat(50)), { result: `Ciao, ${'a'.repeat(50)}!` });
});
test('Nome di 51 caratteri', () => {
  assert.deepEqual(greet('a'.repeat(51)), { refused: REFUSAL });
});
test('50 caratteri fuori dal piano base valgono 50', () => {
  assert.deepEqual(greet('😀'.repeat(50)), { result: `Ciao, ${'😀'.repeat(50)}!` });
});
test('Nome mancante', () => {
  assert.deepEqual(greet(undefined), { refused: REFUSAL });
});
test('Nome con un a capo', () => {
  // Un testo sta su una riga (linguaggio §3); a capo all'inizio e alla fine sono spazi intorno.
  for (const name of ['Anna\nBianchi', 'Anna\r\nBianchi', 'Anna\rBianchi']) assert.deepEqual(greet(name), { refused: REFUSAL });
  assert.deepEqual(greet('Anna\n'), { result: 'Ciao, Anna!' });
});
test('Benvenuto: titolo, ingresso e azione', () => {
  const page = read('index.html');
  assert.match(page, /<h1>Benvenuto<\/h1>/);
  assert.match(page, /<label for="name">Nome<\/label>/);
  assert.match(page, /<button type="submit">Saluta<\/button>/);
});
test('Nessuna risorsa esterna e nessun invio in rete', () => {
  for (const file of ['index.html', 'page.js', 'greetings.js']) {
    assert.doesNotMatch(read(file), /https?:\/\/|fetch\(|XMLHttpRequest|sendBeacon|localStorage|cookie/);
  }
});

// Testi ostili (linguaggio §6.1): un testo è sempre un dato, mai un'istruzione.
const HOSTILE = [
  '<script>alert(1)</script>',
  '<img src=x onerror=alert(1)>',
  '"><b>Anna</b>',
  '&lt;b&gt;Anna&amp;',
  "'; alert(1); //",
  '${alert(1)}',
  '{Nome}',
  '$& $1 %s',
];

// Esegue gli script della pagina su elementi finti che accettano solo testo: scriverci in un altro
// modo (innerHTML, insertAdjacentHTML…) è un errore. Non è un browser: vedi la prova dal vivo.
function submitName(name) {
  const texts = {};
  const element = (id, allowed) => new Proxy(allowed, {
    get(target, key) {
      if (key in target) return target[key];
      throw new Error(`${id}: lettura non prevista di ${String(key)}`);
    },
    set(target, key, value) {
      assert.equal(key, 'textContent', `${id}: il testo si mostra solo come testo`);
      texts[id] = value;
      return true;
    },
  });
  let submit;
  const elements = {
    'greet-form': element('greet-form', { addEventListener: (type, handler) => { submit = handler; } }),
    name: element('name', { value: name }),
    refusal: element('refusal', {}),
    result: element('result', {}),
  };
  const context = vm.createContext({ document: { getElementById: (id) => elements[id] } });
  vm.runInContext(read('greetings.js'), context);
  vm.runInContext(read('page.js'), context);
  submit({ preventDefault() {} });
  return texts;
}

for (const name of HOSTILE) {
  test(`Testi ostili: Saluta e Benvenuto con ${name}`, () => {
    assert.deepEqual(greet(name), { result: `Ciao, ${name}!` });
    assert.deepEqual(submitName(name), { refusal: '', result: `Ciao, ${name}!` });
  });
}
