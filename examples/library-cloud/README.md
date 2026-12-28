# Biblioteca — release `library-cloud`

Realizzazione del programma Concept Code [Biblioteca](../library/concept.md) 1.2 per il profilo
[Biblioteca di quartiere](../library/profiles/neighborhood.profile.concept.md).

Un servizio Cloudflare Workers con i dati in un solo Durable Object (SQLite). Nessuna libreria.
**Da completare**: mai pubblicato, provato solo sul proprio computer (vedi `.concept/release.md`).

## Prova sul proprio computer

Serve Node.js 24, senza pacchetti da installare. In PowerShell:

```powershell
$env:LIBRARIANS = "Bruna Neri <bruna@prova.example>"
npm start
```

Si apre l'indirizzo mostrato e si chiede il collegamento per `bruna@prova.example`. In locale le email
non partono: si leggono nel terminale. Per un'altra porta: `node src/local.js 8900`. I dati stanno in
`data/` (o nel file indicato da `LIBRARY_DB`).

## Test

```
node --test
```

`tests/examples.test.js` contiene gli esempi del programma, `tests/properties.test.js` le proprietà,
`tests/hostile.test.js` le prove con testi ostili, `tests/other.test.js` le altre.

## Pubblicazione

Servono un account Cloudflare e lo strumento `wrangler`.

1. `wrangler deploy`
2. `wrangler secret put <NOME>` per ciascun valore:

| Nome | Valore |
|---|---|
| `LIBRARIANS` | i Bibliotecari: `Nome <email>; Nome <email>` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` | la casella della biblioteca (porta 465, oppure 587) |
| `MAIL_FROM` | l'indirizzo da cui partono i messaggi |
| `INSTALL_KEY` | un valore lungo e casuale, per leggere il registro |
| `SERVICE_KEYS` | le chiavi di Disponibilità libro, se servono |

## Per chi installa

```
node tools/admin.js service-key <nome>
node tools/admin.js journal https://<indirizzo>
node tools/admin.js undeliverable https://<indirizzo>
```

Il primo crea una chiave per `GET /api/availability?isbn=…` (intestazione `Authorization: Bearer …`);
gli altri, con `INSTALL_KEY` nell'ambiente, mostrano il registro delle azioni e i messaggi non
recapitabili.

La cartella `.concept/` registra da che cosa è nata la release.
