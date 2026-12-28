# Tracciabilità

Una riga per ogni elemento di `concept.py index <progetto> --md`, nel suo ordine (programma e
moduli compresi; layout, profili, Funzionalità e Compiti no).
I percorsi sono relativi alla radice della release.

| Elemento | Realizzato in | Provato da |
|---|---|---|
| Program:Biblioteca | package.json (versione), README.md, src/service.js, src/local.js, src/worker.js, src/sqlite.js, wrangler.jsonc | tests/other.test.js: garanzia sul registro, fuso orario, Cloudflare simulato; tests/hostile.test.js (ingressi di testo) |
| Module:Soci | src/domain.js, src/schema.js | tests/examples.test.js |
| Concept:Socio | src/domain.js, src/schema.js | tests/other.test.js: valori non validi |
| Actor:Bibliotecario | src/service.js (accesso, D-03) | tests/other.test.js: Accesso, un Socio vede solo il Catalogo e i propri Prestiti |
| Actor:Socio | src/service.js (accesso, D-03) | tests/other.test.js: Accesso, un Socio vede solo il Catalogo e i propri Prestiti |
| Action:Iscrivi socio | src/domain.js, public/app.js | tests/examples.test.js: Iscrizione, Indirizzo email già usato, scritto in modo diverso |
| Action:Sospendi socio | src/domain.js, public/app.js | tests/examples.test.js: Sospensione, Socio già sospeso |
| Action:Riattiva socio | src/domain.js, public/app.js | tests/examples.test.js: Riattivazione, Socio cessato |
| Action:Cessa socio | src/domain.js, public/app.js | tests/examples.test.js: Cessazione, Socio già cessato |
| Query:Elenco soci | src/domain.js, public/app.js | tests/other.test.js: ordinamenti, Elenco soci cerca nel Cognome e nel Numero di tessera |
| Module:Catalogo | src/domain.js, src/schema.js | tests/examples.test.js |
| Concept:Libro | src/domain.js, src/schema.js | tests/other.test.js: valori non validi, un codice ISBN di 10 cifre e il suo di 13 |
| Concept:Copia | src/domain.js, src/schema.js | tests/examples.test.js: gli esempi di Aggiungi copia |
| Action:Aggiungi libro | src/domain.js, public/app.js | tests/examples.test.js: Nuovo libro, Libro già in catalogo, Stesso codice, scritto in modo diverso |
| Action:Aggiungi copia | src/domain.js, public/app.js | tests/examples.test.js: Nuova copia |
| Action:Manda in riparazione | src/domain.js, public/app.js | tests/examples.test.js: Riparazione, Riparazione di una copia in prestito |
| Action:Rientro da riparazione | src/domain.js, public/app.js | tests/examples.test.js: Rientro, Copia non in riparazione |
| Action:Dismetti copia | src/domain.js, public/app.js | tests/examples.test.js: Dismissione dalla riparazione, Dismissione di una copia in prestito, Dismissione di una copia già dismessa |
| Query:Catalogo | src/domain.js, public/app.js | tests/examples.test.js: Ricerca per autore; tests/other.test.js: ordinamenti, gli elenchi lunghi |
| Service:Disponibilità libro | src/domain.js, src/service.js, tools/admin.js (chiavi, D-07) | tests/examples.test.js: Libro presente, Libro sconosciuto; tests/other.test.js: Disponibilità libro solo con una chiave |
| Module:Prestiti | src/domain.js, src/schema.js | tests/examples.test.js (anche Sistema fermo) |
| Concept:Prestito | src/domain.js, src/schema.js | tests/examples.test.js: Un socio con prestiti aperti non può cessare; tests/properties.test.js (le due proprietà); tests/other.test.js: un Prestito è scaduto dal giorno dopo |
| Action:Presta copia | src/domain.js, public/app.js | tests/examples.test.js: Prestito normale, Limite raggiunto, Più motivi di rifiuto: vale il primo, Socio con un prestito scaduto, Copia non disponibile |
| Action:Restituisci copia | src/domain.js, public/app.js | tests/examples.test.js: Restituzione in ritardo, Restituzione puntuale, Prestito già chiuso |
| Procedure:Calcola multa | src/domain.js | tests/examples.test.js: Multe |
| Reaction:Promemoria di scadenza | src/service.js, src/time.js, src/worker.js (sveglia, D-05) | tests/examples.test.js: Promemoria solo a chi scade fra 3 giorni, Sistema fermo alle 08:00, Sistema fermo per tutto il giorno; tests/other.test.js: la prossima sveglia, fuso orario |
| Query:Cerca copia | src/domain.js, public/app.js | tests/examples.test.js: Chi ha la copia; tests/other.test.js: Cerca copia |
| Message:Promemoria scadenza | src/mail.js, src/service.js | tests/examples.test.js: Promemoria solo a chi scade fra 3 giorni; tests/hostile.test.js |
| Query:Prestiti scaduti | src/domain.js, public/app.js | tests/other.test.js: ordinamenti, un Prestito è scaduto dal giorno dopo |
| Query:I miei prestiti | src/domain.js, public/app.js | tests/other.test.js: un Socio vede solo il Catalogo e i propri Prestiti |
| Module:Sistemi esterni | src/mail.js | tests/other.test.js: Posta |
| External:Posta | src/mail.js, src/service.js (coda, D-04) | tests/other.test.js: Posta (coda e SMTP) |
| Module:Interazione | public/index.html, public/app.js, public/style.css | tests/hostile.test.js (tutte le schermate); prova dal vivo |
| Screen:Banco | public/app.js, src/domain.js | tests/hostile.test.js; prova dal vivo |
| Screen:Elenco soci | public/app.js, src/domain.js | tests/hostile.test.js; prova dal vivo |
| Screen:Scheda socio | public/app.js, src/domain.js | tests/hostile.test.js; prova dal vivo |
| Screen:Restituzione | public/app.js, src/domain.js | tests/hostile.test.js; prova dal vivo |
| Screen:Catalogo | public/app.js, src/domain.js | tests/hostile.test.js; prova dal vivo |
| Screen:Scheda libro | public/app.js, src/domain.js | tests/hostile.test.js; prova dal vivo |
| Screen:Prestiti scaduti | public/app.js, src/domain.js | tests/hostile.test.js; prova dal vivo |
| Screen:I miei prestiti | public/app.js, src/domain.js | tests/hostile.test.js; prova dal vivo |
