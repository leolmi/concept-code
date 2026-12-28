# Release: hello-web

Progetto: ../hello
Programma: Saluti 0.2
Versione linguaggio: 0.1
Profilo: profiles/public-web.profile.concept.md
Layout: nessuno: aspetto deciso dalla release
Realizzata il: 2026-12-24
Controllo del programma: 0 errori, 0 avvisi, 0 di formato
Conferme: progetto confermato dall'utente il 2026-12-24

## Verifica

- Esempi: 4 su 4 superati ("Saluto"; "Nome vuoto o di soli spazi", 2 righe; "Spazi intorno
  al nome")
- Proprietà: 0 su 0
- Altre prove, non derivate da esempi: 15 su 15 (lunghezza e mancanza del Nome; Nome
  su una riga, dal 2026-12-28; pagina; nessun
  invio in rete; testi ostili, 8 prove aggiunte il 2026-12-28)
- Prova dal vivo: pagina servita in locale via HTTP, nel browser a larghezza di telefono (385 px):
  "  Anna " saluta, soli spazi e 51 caratteri rifiutati con il messaggio, marcatura HTML nel
  nome mostrata come testo; pulsante e tasto Invio; a 1280 px guardato solo l'aspetto. Il 2026-12-28 gli 8 testi ostili dei test: mostrati come
  testo e non eseguiti
- Non verificato: pubblicazione in rete; telefono vero; altri browser; apertura diretta di
  `site/index.html` dal file (provata solo in un'anteprima che non carica gli script)

## Lacune lasciate aperte

Nessuna.

## Testi della release

- Titolo della pagina ed etichette: "Benvenuto" (nome della schermata), "Nome" (ingresso),
  "Saluta" (azione): dal programma, nessun testo nuovo.

## Dettagli grafici locali

- Una colonna centrata larga al più 28rem, carattere di sistema; saluto in corpo grande,
  rifiuto in rosso sotto il campo (come `hello-local`).
- Sotto i 40rem di larghezza: meno margine in alto e pulsante più grande.

## Approvazione dell'aspetto

Leo, 2026-12-24, sulla release di Saluti 0.2.
