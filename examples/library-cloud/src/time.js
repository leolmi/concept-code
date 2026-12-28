// Date e fuso del programma (convenzioni "Fuso orario: Europe/Rome", "Calendario: giorni di calendario").
// Date come `2026-04-09`: si confrontano come testi. Istanti in millisecondi.

const ROME = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Europe/Rome', hourCycle: 'h23',
  year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
});

/** L'istante `ms` come `2026-04-09 08:00` nel fuso di progetto. */
export function localMoment(ms) {
  const p = Object.fromEntries(ROME.formatToParts(new Date(ms)).map((x) => [x.type, x.value]));
  return `${p.year}-${p.month}-${p.day} ${p.hour}:${p.minute}`;
}

export const dayOf = (ms) => localMoment(ms).slice(0, 10);

const DAY = 864e5;
const utc = (date) => Date.parse(`${date}T00:00:00Z`);

export const addDays = (date, n) => new Date(utc(date) + n * DAY).toISOString().slice(0, 10);

/** I giorni da una data all'altra; negativi se la seconda viene prima. */
export const daysBetween = (from, to) => Math.round((utc(to) - utc(from)) / DAY);

/** L'istante in cui nel fuso di progetto è quel giorno a quell'ora (fuori dal cambio d'ora legale). */
export function instantOf(date, time) {
  const guess = Date.parse(`${date}T${time}:00Z`);
  return [1, 2].map((h) => guess - h * 36e5).find((ms) => localMoment(ms) === `${date} ${time}`);
}

/** Come si mostra una data (Garanzie: gg/mm/aaaa). */
export const shown = (date) => date.split('-').reverse().join('/');
