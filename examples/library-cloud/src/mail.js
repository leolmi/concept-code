// External:Posta: invio SMTP dalla casella della biblioteca (D-04). Non sa nulla del cloud: riceve
// `open()`, che dà { read(): Promise<string> ('' a fine collegamento), write(testo), startTls(), close() }.

const base64 = (text) => btoa(String.fromCharCode(...new TextEncoder().encode(text)));
/** Un testo in un'intestazione: sempre codificato, a pezzi che non spezzano un carattere. */
const header = (text) => (([...text].join('').match(/.{1,12}/gsu)) ?? ['']).map((t) => `=?UTF-8?B?${base64(t)}?=`).join('\r\n ');

/** Il messaggio in forma di email; oggetto e testo sono codificati, quindi non possono cambiarne la struttura. */
export function compose({ from, to, subject, body, now, id }) {
  const encoded = base64(body.replace(/\r?\n/g, '\r\n')).match(/.{1,76}/g) ?? [''];
  return [
    `From: ${header('Biblioteca')} <${from}>`, `To: <${to}>`, `Subject: ${header(subject)}`,
    `Date: ${new Date(now).toUTCString().replace('GMT', '+0000')}`, `Message-ID: <${id}@${from.split('@')[1]}>`,
    'MIME-Version: 1.0', 'Content-Type: text/plain; charset=utf-8', 'Content-Transfer-Encoding: base64', '', ...encoded, '',
  ].join('\r\n');
}

/** @returns {Promise<'sent'|'undeliverable'>}; se la Posta non risponde come deve, un errore: si riprova. */
export async function send({ open, port, user, password, from }, { to, subject, body, now, id }) {
  const line = await open();
  let buffer = '';
  const reply = async () => {
    for (;;) {
      const end = /^(\d{3})(?: .*)?\r?\n/m.exec(buffer);
      if (end) { buffer = buffer.slice(end.index + end[0].length); return Number(end[1]); }
      const more = await line.read();
      if (!more) throw new Error('Posta: collegamento interrotto');
      buffer += more;
    }
  };
  const command = async (text, ...expected) => {
    await line.write(`${text}\r\n`);
    const code = await reply();
    if (!expected.includes(code)) throw new Error(`Posta: risposta ${code} a ${text.split(' ')[0]}`);
  };
  /** Un rifiuto definitivo (5xx) su destinatario o messaggio: non recapitabile. */
  const refused = async (text, ok) => {
    await line.write(`${text}\r\n`);
    const code = await reply();
    if (code >= 500 && code !== 503) return true;
    if (!ok.includes(code)) throw new Error(`Posta: risposta ${code}`);
    return false;
  };
  try {
    if (await reply() !== 220) throw new Error('Posta: non pronta');
    await command('EHLO biblioteca', 250);
    if (port !== 465) {
      await command('STARTTLS', 220);
      buffer = '';
      await line.startTls();
      await command('EHLO biblioteca', 250);
    }
    await command(`AUTH PLAIN ${base64(`\0${user}\0${password}`)}`, 235);
    await command(`MAIL FROM:<${from}>`, 250);
    const outcome = await refused(`RCPT TO:<${to}>`, [250, 251]) ? 'undeliverable' : await (async () => {
      await command('DATA', 354);
      return await refused(`${compose({ from, to, subject, body, now, id })}\r\n.`, [250]) ? 'undeliverable' : 'sent';
    })();
    await line.write('QUIT\r\n').catch?.(() => {});
    return outcome;
  } finally {
    await line.close();
  }
}
