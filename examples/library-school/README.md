# Biblioteca — release `library-school`

Realizzazione del programma Concept Code [Biblioteca](../library/concept.md) 1.2 per il profilo
[Biblioteca scolastica](../library/profiles/school.profile.concept.md).

Un solo eseguibile per il PC della scuola, con i dati in un file SQLite accanto.
**Da completare**: mai installato in una scuola (vedi `.concept/release.md`).

## Compilazione

Serve Go 1.27. L'unica dipendenza diretta è `modernc.org/sqlite`.

```powershell
go build -trimpath -o biblioteca.exe .
```

## Installazione

1. Copiare `biblioteca.exe` in una cartella e creare il primo Bibliotecario. La password si vede una
   volta sola; ripetendo il comando se ne fa una nuova.

   ```powershell
   .\biblioteca.exe librarian "Bruna Neri"
   ```

2. Completare `biblioteca.json`, creato accanto all'eseguibile:

   | Voce | Valore |
   |---|---|
   | `listen` | dove ascolta; `:8080` vuol dire tutta la rete interna |
   | `address` | l'indirizzo con cui gli altri PC lo raggiungono, scritto nei collegamenti ai Soci |
   | `data` | il file dei dati |
   | `backups` | la cartella delle copie di sicurezza, meglio se su un altro disco |
   | `mailbox` | la casella della scuola: `host`, `port` (465 o 587), `user`, `password`, `from` |

3. Avviare `biblioteca.exe`. Windows può chiedere di consentire l'accesso alla rete.

`biblioteca.json` contiene la password della casella: la cartella va protetta. Il traffico nella rete
interna non è cifrato (D-04).

## Comandi

```
biblioteca remove-librarian <nome>   toglie l'accesso a un Bibliotecario
biblioteca service-key <nome>        crea una chiave per Disponibilità libro
biblioteca journal                   il registro delle azioni
biblioteca undeliverable             i messaggi non recapitabili
```

Disponibilità libro: `GET /api/availability?isbn=…` con intestazione `Authorization: Bearer <chiave>`.

## Copie di sicurezza

Una ogni notte dopo le 02:00, o al primo avvio del giorno; restano le ultime 30. Per tornare a una
copia: fermare il servizio, togliere dalla cartella dei dati `biblioteca.db` e gli eventuali
`biblioteca.db-wal` e `biblioteca.db-shm`, e mettere al loro posto la copia con il nome `biblioteca.db`.

## Test

```
go test ./...
```

`library/examples_test.go` contiene gli esempi del programma, `library/properties_test.go` le proprietà,
`web/web_test.go` le pagine e i testi ostili; le altre prove stanno in `library/other_test.go` e
`mail/mail_test.go`.

La cartella `.concept/` registra da che cosa è nata la release.
