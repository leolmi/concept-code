# Decisioni della release

Una voce per scelta. Una decisione cambia solo se cambia il punto che la motiva, o se lo
chiede l'utente.

Programma: Biblioteca. Profilo: `neighborhood`. Layout: `classic`.
Stato: confermate dall'utente il 2026-12-28.

## D-01 Un servizio in cloud senza server, con i dati in un solo oggetto

Scelta: Cloudflare Workers per le pagine e le richieste; un solo Durable Object con SQLite
conserva i dati ed esegue le azioni, una alla volta.
Motivo: Dove gira: "in cloud, senza server da gestire"; Vincoli: "costo mensile il più basso
possibile" (il piano gratuito comprende i Durable Object con SQLite).
Alternative scartate:
- database in cloud separato: due prestiti contemporanei della stessa copia andrebbero gestiti
  a mano.
- una macchina sempre accesa: ha un costo e va mantenuta.
Conseguenze: serve un account Cloudflare; superati i limiti giornalieri del piano gratuito il
servizio si ferma fino al giorno dopo. I dati si possono riportare a un momento degli ultimi 30
giorni.

## D-02 JavaScript senza librerie, dominio separato dal cloud

Scelta: dominio in JavaScript semplice, con un adattatore per il Durable Object e uno per
`node:sqlite`, usato dai test e dalla prova sul proprio computer.
Motivo: Vincoli: "manutenzione da parte di un volontario senza competenze tecniche specifiche".
Alternative scartate:
- un framework: dipendenze da aggiornare.
Conseguenze: per provare basta Node.js 24; `wrangler` serve solo per pubblicare.

## D-03 Accesso con un collegamento ricevuto per email

Scelta: chi entra scrive il proprio indirizzo email e riceve un collegamento valido 15 minuti e
una volta sola; il dispositivo resta poi collegato per 90 giorni. I Soci si riconoscono
dall'Indirizzo email del programma, i Bibliotecari da un elenco di installazione (nome e
indirizzo). La risposta è la stessa se l'indirizzo non è conosciuto.
Motivo: programma: Fuori perimetro "modo di accedere al sistema"; Priorità: "semplicità di
manutenzione" (nessuna password da conservare o reimpostare).
Alternative scartate:
- password: da reimpostare per 400 Soci, senza una schermata nel programma per farlo.
- Numero di tessera: è progressivo, quindi si indovina.
Conseguenze: aggiunge una pagina di accesso, che non è una schermata del programma. Se la Posta
non funziona, chi non è già collegato non entra.

## D-04 Posta con la casella della biblioteca

Scelta: invio SMTP cifrato dalla casella esistente. I messaggi passano da una coda nei dati: se
la Posta non risponde si riprova a intervalli crescenti; se l'indirizzo è rifiutato si registra
"non recapitabile" e non si riprova.
Motivo: Collegamenti: "la casella email della biblioteca"; Sistema esterno Posta: "si riprova; il
messaggio non va perso".
Alternative scartate:
- un servizio di invio: un altro account, forse un altro costo.
Conseguenze: la casella deve accettare SMTP con password. L'invio da Cloudflare a una casella
vera resta da provare al momento della pubblicazione. Un rifiuto comunicato più tardi, con una
email di ritorno, non viene riconosciuto.

## D-05 Promemoria con la sveglia del Durable Object

Scelta: la sveglia è fissata alle 08:00 di Europe/Rome, ora legale compresa; ogni promemoria si
mette in coda una volta sola per Prestito.
Motivo: Reazione Promemoria di scadenza: "Ogni giorno alle 08:00".
Alternative scartate:
- le pianificazioni di Workers: sono in ora UTC, e cambierebbero ora con l'ora legale.
Conseguenze: nessuna.

## D-06 Una pagina sola

Scelta: HTML, CSS e JavaScript senza librerie grafiche; ogni schermata ha il proprio indirizzo,
gli elenchi lunghi si caricano scorrendo.
Motivo: Vincoli: "nessuna app da installare per i Soci"; Dati: "circa 8.000 Libri".
Alternative scartate:
- una libreria di componenti: peso e aggiornamenti per poche tabelle e moduli.

## D-07 Servizio Disponibilità libro con una chiave

Scelta: una richiesta HTTP con il Codice ISBN e una chiave per ciascun sistema autorizzato,
creata con uno strumento della release.
Motivo: Servizio esposto: "Per: sistemi esterni autorizzati".
Alternative scartate:
- aperto a tutti: il programma dice "autorizzati".

## D-08 Registro delle azioni

Scelta: ogni azione su Prestiti e Copie scrive, nella stessa transazione, chi, quando e su che
cosa. Nessuna schermata lo mostra: si legge con uno strumento della release.
Motivo: Garanzie: "si registra con chi l'ha eseguita e quando".
Alternative scartate:
- il registro delle richieste di Cloudflare: dura poco e non è legato all'esito dell'azione.
