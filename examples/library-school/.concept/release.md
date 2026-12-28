# Release: library-school

Progetto: ../library
Programma: Biblioteca 1.2
Versione linguaggio: 0.1
Profilo: profiles/school.profile.concept.md
Layout: layouts/classic
Realizzata il: 2026-12-28
Stato: da completare (aspetto da approvare, L-01 aperta, mai installata in una scuola)
Controllo del programma: 0 errori, 0 avvisi, 3 di formato (FMT01, ordine dei tipi in Prestiti)
Conferme: stack, decisioni e le 5 risposte alle lacune confermati dall'utente il 2026-12-28

## Verifica

- Esempi: 42 su 42 superati (ogni riga di una tabella conta uno)
- Proprietà: 2 su 2
- Altre prove, non derivate da esempi: 27 su 27 (permessi, ordinamenti, ricerche, valori non validi,
  registro, fuso orario, accesso, coda, SMTP con un server finto, copie di sicurezza, pagine)
- Testi ostili, contati a parte: 13 su 13 (11 testi e quello innocuo di confronto nelle pagine, 1 prova
  sulla Posta). Tutti gli ingressi di testo nell'archivio, negli otto schermi, nei moduli riproposti e
  nel promemoria; la marcatura delle pagine non cambia con i dati
- Prova dal vivo: eseguibile in locale, nel browser a 1024 px e a 375 px: accesso di Bibliotecario e
  Socio, iscrizione rifiutata e riuscita, libro, copie, riparazione, prestito, Cessa socio rifiutata,
  ritardo di 3 giorni con avviso, restituzione con multa di 1,50 €. L'avviso di uscita è stato provato
  con un evento simulato. Non provate a mano: Sospendi e Riattiva socio, Rientro da riparazione,
  Dismetti copia (coperte dai test)
- Le prove hanno trovato due difetti, corretti: un testo con caratteri non validi era accettato; un
  oggetto già in forma codificata sarebbe stato alterato nell'email
- Non verificato: casella email vera, avvio automatico con Windows, uso da altri PC della rete,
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
- accesso dei Bibliotecari: "Nome o password non corretti.", "Troppi tentativi: riprova fra un minuto."
- schermate: "Multa: …", "Pagina precedente", "Pagina seguente", "Qualcosa non ha funzionato: riprova."
- terminale: l'uso dei comandi e i loro esiti

## Dettagli grafici locali

- Stile in `web/static/style.css`: blu per barra, titoli e azione principale, filo ambra sotto la barra, rosso per gli
  avvisi; titoli con grazie, testo nel carattere di sistema.
- La barra contiene il passaggio alla schermata iniziale, il nome di chi è collegato ed "Esci".
- Sotto i 45 rem le tabelle diventano schede, una per riga.
- Il Codice inventario è ordinato come numero (C-1000 dopo C-999).

## Approvazione dell'aspetto

In attesa dell'utente.
