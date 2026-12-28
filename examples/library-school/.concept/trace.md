# Tracciabilità

Una riga per ogni elemento di `concept.py index <progetto> --md`, nel suo ordine (programma e
moduli compresi; layout, profili, Funzionalità e Compiti no).
I percorsi sono relativi alla radice della release.

| Elemento | Realizzato in | Provato da |
|---|---|---|
| Program:Biblioteca | main.go (versione, avvio, comandi), README.md, go.mod, library/store.go (dati, D-02, D-07) | library/other_test.go: garanzia sul registro, fuso orario, copia di sicurezza; web/web_test.go: TestTestiOstili (ingressi di testo) |
| Module:Soci | library/actions.go, library/queries.go | library/examples_test.go: TestSoci |
| Concept:Socio | library/store.go, library/values.go, library/actions.go | library/other_test.go: valori non validi |
| Actor:Bibliotecario | library/access.go, web/web.go (accesso, D-04) | library/other_test.go: TestAccesso; web/web_test.go: TestPagine |
| Actor:Socio | library/access.go, web/web.go (accesso, D-04) | library/other_test.go: TestAccesso, un Socio non esegue azioni; web/web_test.go: TestPagine |
| Action:Iscrivi socio | library/actions.go, web/web.go | library/examples_test.go: Iscrizione, Indirizzo email già usato, scritto in modo diverso |
| Action:Sospendi socio | library/actions.go, web/web.go | library/examples_test.go: Sospensione, Socio già sospeso |
| Action:Riattiva socio | library/actions.go, web/web.go | library/examples_test.go: Riattivazione, Socio cessato |
| Action:Cessa socio | library/actions.go, web/web.go | library/examples_test.go: Cessazione, Socio già cessato |
| Query:Elenco soci | library/queries.go, web/web.go | library/other_test.go: ordinamenti, ricerche |
| Module:Catalogo | library/actions.go, library/queries.go | library/examples_test.go: TestCatalogo |
| Concept:Libro | library/store.go, library/values.go, library/actions.go | library/other_test.go: valori non validi, un codice ISBN di 10 cifre e il suo di 13 |
| Concept:Copia | library/store.go, library/values.go, library/actions.go | library/examples_test.go: gli esempi di Aggiungi copia |
| Action:Aggiungi libro | library/actions.go, web/web.go | library/examples_test.go: Nuovo libro, Libro già in catalogo, Stesso codice, scritto in modo diverso |
| Action:Aggiungi copia | library/actions.go, web/web.go | library/examples_test.go: Nuova copia |
| Action:Manda in riparazione | library/actions.go, web/web.go | library/examples_test.go: Riparazione, Riparazione di una copia in prestito |
| Action:Rientro da riparazione | library/actions.go, web/web.go | library/examples_test.go: Rientro, Copia non in riparazione |
| Action:Dismetti copia | library/actions.go, web/web.go | library/examples_test.go: Dismissione dalla riparazione, Dismissione di una copia in prestito, Dismissione di una copia già dismessa |
| Query:Catalogo | library/queries.go, web/web.go | library/examples_test.go: Ricerca per autore; library/other_test.go: ordinamenti, gli elenchi lunghi |
| Service:Disponibilità libro | library/queries.go, web/web.go, main.go (chiavi, D-08) | library/examples_test.go: Libro presente, Libro sconosciuto; web/web_test.go: Disponibilità libro solo con una chiave |
| Module:Prestiti | library/actions.go, library/queries.go | library/examples_test.go: TestPrestiti (anche Sistema fermo) |
| Concept:Prestito | library/store.go, library/values.go, library/actions.go | library/examples_test.go: Un socio con prestiti aperti non può cessare; library/properties_test.go (le due proprietà); library/other_test.go: un Prestito è scaduto dal giorno dopo |
| Action:Presta copia | library/actions.go, web/web.go | library/examples_test.go: Prestito normale, Limite raggiunto, Più motivi di rifiuto: vale il primo, Socio con un prestito scaduto, Copia non disponibile |
| Action:Restituisci copia | library/actions.go, web/web.go | library/examples_test.go: Restituzione in ritardo, Restituzione puntuale, Prestito già chiuso |
| Procedure:Calcola multa | library/actions.go | library/examples_test.go: Multe |
| Reaction:Promemoria di scadenza | library/post.go, main.go (D-06) | library/examples_test.go: Promemoria solo a chi scade fra 3 giorni, Sistema fermo alle 08:00, Sistema fermo per tutto il giorno; library/other_test.go: fuso orario |
| Query:Cerca copia | library/queries.go, web/web.go | library/examples_test.go: Chi ha la copia; library/other_test.go: ricerche |
| Message:Promemoria scadenza | library/post.go, mail/mail.go | web/web_test.go: TestTestiOstili |
| Query:Prestiti scaduti | library/queries.go, web/web.go | library/other_test.go: ordinamenti, un Prestito è scaduto dal giorno dopo |
| Query:I miei prestiti | library/queries.go, web/web.go | library/other_test.go: un Socio non esegue azioni né vede dati degli altri |
| Module:Sistemi esterni | mail/mail.go | mail/mail_test.go |
| External:Posta | mail/mail.go, library/post.go (coda, D-05) | mail/mail_test.go; library/other_test.go: TestPostaECopie |
| Module:Interazione | web/web.go, web/templates/pages.html, web/static/style.css, web/static/guard.js | web/web_test.go: TestPagine, TestTestiOstili; prova dal vivo |
| Screen:Banco | web/web.go, web/templates/pages.html | web/web_test.go: TestPagine, TestTestiOstili; prova dal vivo |
| Screen:Elenco soci | web/web.go, web/templates/pages.html | web/web_test.go: TestPagine, TestTestiOstili; prova dal vivo |
| Screen:Scheda socio | web/web.go, web/templates/pages.html | web/web_test.go: TestPagine, TestTestiOstili; prova dal vivo |
| Screen:Restituzione | web/web.go, web/templates/pages.html | web/web_test.go: TestPagine, TestTestiOstili; prova dal vivo |
| Screen:Catalogo | web/web.go, web/templates/pages.html | web/web_test.go: TestPagine, TestTestiOstili; prova dal vivo |
| Screen:Scheda libro | web/web.go, web/templates/pages.html | web/web_test.go: TestPagine, TestTestiOstili; prova dal vivo |
| Screen:Prestiti scaduti | web/web.go, web/templates/pages.html | web/web_test.go: TestPagine, TestTestiOstili; prova dal vivo |
| Screen:I miei prestiti | web/web.go, web/templates/pages.html | web/web_test.go: TestPagine, TestTestiOstili; prova dal vivo |
