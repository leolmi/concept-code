// Convenzione "Uscita con modifiche non salvate": chi lascia un modulo compilato e non inviato conferma prima.
let dirty = false;
for (const form of document.querySelectorAll('form[data-guard]')) {
  form.addEventListener('input', () => { dirty = true; });
  form.addEventListener('submit', () => { dirty = false; });
}
// Un modulo tornato indietro con un rifiuto non è stato inviato con successo.
if (document.querySelector('form[data-guard] .error')) dirty = true;
window.addEventListener('beforeunload', (e) => { if (dirty) e.preventDefault(); });
// La riga di un elenco porta alla sua scheda, come il collegamento che contiene.
for (const row of document.querySelectorAll('tr.go')) {
  row.addEventListener('click', (e) => { if (!e.target.closest('a, button')) row.querySelector('a').click(); });
}
