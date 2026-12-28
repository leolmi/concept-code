# Decisioni della release

Una voce per scelta. Una decisione cambia solo se cambia il punto che la motiva, o se lo
chiede l'utente.

Programma: Biblioteca. Profilo: `school`. Layout: `classic`.
Stato: confermate dall'utente il 2026-12-28.

## D-01 Un solo eseguibile Go sul PC della scuola

Scelta: un servizio HTTP in Go, con pagine, stile e script dentro l'eseguibile.
Motivo: Vincoli: "si installa copiando una cartella e si avvia con un solo comando".
Alternative scartate:
- un ambiente da installare a parte (Node, .NET, Java): un componente in più da aggiornare.
Conseguenze: per una versione nuova si sostituisce l'eseguibile; i dati restano.

## D-02 Dati in un file SQLite

Scelta: SQLite con `modernc.org/sqlite`, unica dipendenza diretta (ne porta altre 9
indirette). Le azioni passano una alla volta, ciascuna in una transazione.
Motivo: Vincoli: "i dati restano nella scuola"; Dati: "8.000 Prestiti l'anno".
Alternative scartate:
- un database server: da installare e mantenere.
- il driver `mattn/go-sqlite3`: richiede un compilatore C.
Conseguenze: l'eseguibile pesa circa 21 MB. Ordinamenti e ricerche senza accenti usano una tabella
scritta a mano per le lettere latine, non una libreria in più.

## D-03 Pagine preparate dal server

Scelta: HTML generato con `html/template`; ogni azione è l'invio di un modulo, poi la pagina si
rilegge. Script minimo, solo per l'uscita con modifiche non salvate e per le righe degli elenchi:
senza script tutto il resto funziona.
Motivo: Priorità: "semplicità di installazione e manutenzione".
Alternative scartate:
- pagina unica con richieste in JavaScript: due programmi da tenere allineati.
Conseguenze: gli elenchi lunghi sono divisi in pagine.

## D-04 Password per i Bibliotecari, collegamento per email per i Soci

Scelta: i Bibliotecari entrano con nome e password, creati con un comando della release; i Soci
con un collegamento ricevuto per email, valido 15 minuti e una volta sola.
Motivo: Vincoli: "il banco lavora anche quando manca internet"; programma: Fuori perimetro "modo di
accedere al sistema".
Alternative scartate:
- collegamento per email per tutti: senza internet i Bibliotecari non entrerebbero.
- password anche per i Soci: da reimpostare per 600 persone.
Dettagli: la password la genera la release e si vede una volta sola; il Bibliotecario resta collegato
12 ore, il Socio 30 giorni; al più 5 password sbagliate al minuto per nome.
Conseguenze: aggiunge una pagina di accesso, che non è una schermata del programma. Nella rete
interna il traffico non è cifrato, a meno che il tecnico non fornisca un certificato: chi
controlla la rete potrebbe leggere le password. Fuori dalla scuola i Soci non entrano.

## D-05 Posta con la casella della scuola

Scelta: invio SMTP cifrato, con una coda nei dati: se la Posta o internet mancano si riprova a
intervalli crescenti; se l'indirizzo è rifiutato si registra "non recapitabile" e non si riprova.
Motivo: Collegamenti: "la casella email della scuola"; Sistema esterno Posta: "si riprova; il
messaggio non va perso".
Alternative scartate:
- invio immediato senza coda: senza internet il messaggio andrebbe perso.
Conseguenze: la casella deve accettare SMTP con password.

## D-06 Promemoria con un pianificatore interno

Scelta: l'eseguibile esegue la reazione alle 08:00 di Europe/Rome e ricorda l'ultimo giorno
eseguito; i dati dei fusi orari sono dentro l'eseguibile.
Motivo: Reazione Promemoria di scadenza: "Ogni giorno alle 08:00".
Alternative scartate:
- l'Utilità di pianificazione di Windows: un'altra cosa da configurare.
Conseguenze: a PC spento la reazione non parte; al riavvio vale la regola del modulo Prestiti sul
sistema fermo alle 08:00.

## D-07 Copia di sicurezza ogni notte

Scelta: ogni notte una copia del file dei dati in una cartella indicata all'installazione,
meglio se su un altro disco; si tengono le ultime 30.
Motivo: Garanzie: "Nessuna azione confermata va persa"; il PC è uno solo.
Alternative scartate:
- lasciarla al tecnico: copiare il file mentre il servizio scrive può dare una copia rovinata.
Conseguenze: se il disco si rompe si perdono le azioni dall'ultima copia. La garanzia vale per
un arresto improvviso, non per la rottura del disco.

## D-08 Servizio Disponibilità libro con una chiave

Scelta: una richiesta HTTP con il Codice ISBN e una chiave per ciascun sistema autorizzato,
creata con un comando della release; risponde solo nella rete interna.
Motivo: Servizio esposto: "Per: sistemi esterni autorizzati".
Alternative scartate:
- ometterlo perché la scuola non ha un portale: la release realizza tutto il programma.

## D-09 Registro delle azioni

Scelta: ogni azione su Prestiti e Copie scrive, nella stessa transazione, chi, quando e su che
cosa. Nessuna schermata lo mostra: si legge con un comando della release.
Motivo: Garanzie: "si registra con chi l'ha eseguita e quando".
Alternative scartate:
- un file di registro a parte: potrebbe non corrispondere ai dati.
