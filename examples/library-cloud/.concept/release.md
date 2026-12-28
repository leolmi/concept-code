# Release: library-cloud

Progetto: ../library
Programma: Biblioteca 1.2
Versione linguaggio: 0.1
Profilo: profiles/neighborhood.profile.concept.md
Layout: layouts/classic
Realizzata il: 2026-12-28
Stato: da completare (aspetto da approvare, L-01 aperta, mai eseguita su Cloudflare)
Controllo del programma: 0 errori, 0 avvisi, 3 di formato (FMT01, ordine dei tipi in Prestiti)
Conferme: stack, decisioni e le 5 risposte alle lacune confermati dall'utente il 2026-12-28

## Verifica

- Esempi: 42 su 42 superati (ogni riga di una tabella conta uno)
- Proprietà: 2 su 2
- Altre prove, non derivate da esempi: 25 su 25 (permessi, ordinamenti, ricerche, valori non validi,
  registro, fuso orario, accesso, coda e SMTP con un server finto, Cloudflare simulato)
- Testi ostili, contati a parte: 15 su 15. Tutti gli ingressi di testo (dati di Socio e Libro,
  ricerche, indirizzo di accesso) nell'archivio, nelle risposte, nella Posta e nelle schermate
- Prova dal vivo: servizio in locale, nel browser a 1024 px e a 375 px: accesso di Bibliotecario e
  Socio, iscrizione rifiutata e riuscita, libro, copie, riparazione, prestito, ritardo di 3 giorni con
  avviso, restituzione con multa di 1,50 €, conferma d'uscita. Non provate a mano: Sospendi, Riattiva
  e Cessa socio, Rientro da riparazione, Dismetti copia (coperte dai test)
- La prova dal vivo ha trovato un difetto dello stile (stati e date spezzati nelle tabelle), corretto;
  la correzione è stata riguardata solo in parte: l'ultimo ritocco, sulla larghezza minima delle
  colonne, si è visto in library-school, che ha lo stesso stile
- Non verificato: Cloudflare vero (nulla è pubblicato, `wrangler` mai eseguito), casella email vera,
  telefono vero, altri browser

## Lacune lasciate aperte

- L-01 Il programma non dice per quanto tempo si conservano i dati di un Socio cessato. Nel
  frattempo restano nei dati e in Elenco soci, senza scadenza.
- L-02 "Le date si mostrano nella forma gg/mm/aaaa" sta nelle Garanzie, perché il linguaggio non ha
  una convenzione per la forma dei valori. Nel frattempo vale per schermate e messaggi.

## Testi della release

Dove il programma non ha un testo:

- valori mancanti o non validi: "Scrivi il nome, al più 100 caratteri.", "Scrivi il cognome, al più
  100 caratteri.", "Scrivi un indirizzo email valido.", "Il numero di telefono non è valido.",
  "Scrivi un codice ISBN valido, di 10 o 13 cifre.", "Scrivi il titolo, al più 300 caratteri.",
  "Scrivi almeno un autore, al più 200 caratteri ciascuno.", "L'anno di pubblicazione deve essere un
  numero intero.", "Scegli il genere.", "Scrivi il testo di ricerca, al più 200 caratteri."
- elementi che non ci sono: "Socio non trovato.", "Libro non trovato.", "Copia non trovata.",
  "Prestito non trovato."
- elenchi vuoti: "Nessun risultato.", "Nessun prestito attivo.", "Nessuna copia.", "Non hai libri in
  prestito."
- accesso: "Scrivi il tuo indirizzo email: ti mandiamo un collegamento per entrare.", "Mandami il
  collegamento", "Se l'indirizzo è conosciuto, fra poco arriva un'email con il collegamento, valido
  15 minuti.", "Il collegamento non vale più: chiedine un altro.", e l'email con il collegamento
- schermate: "Conferma", "Annulla", "I dati che hai scritto e non inviato andranno persi. Continuare?",
  "Collegamento non riuscito: riprova.", "Qualcosa non ha funzionato: riprova."

Un Bibliotecario che è anche Socio con lo stesso indirizzo email entra come Bibliotecario.

## Dettagli grafici locali

- Stile in `public/style.css`: blu per barra, titoli e azione principale, filo ambra sotto la barra, rosso per gli
  avvisi; titoli con grazie, testo nel carattere di sistema.
- La barra contiene il passaggio alla schermata iniziale, il nome di chi è collegato ed "Esci".
- Sotto i 45 rem le tabelle diventano schede, una per riga.
- Il Codice inventario è ordinato come numero (C-1000 dopo C-999).

## Approvazione dell'aspetto

In attesa dell'utente.
