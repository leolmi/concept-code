# TODO

## Ideazione e primo approccio

- [x] `concept-new` parte dall'idea: testo o percorso dei materiali, copiati in `draft/`.
- [x] `concept-new` parte dai compiti (`draft/tasks.md`) e li ripercorre sul programma (B21).
- [ ] Provare il nuovo ordine di `concept-new` con un'intervista intera. Provato solo il passo 8, su
      `examples/carpool/`: sette voci in `draft/tasks.md`, tutte risolte nella 0.2.
- [x] Funzionalità e Compiti nel linguaggio (03 §11.4, B22 e B21) al posto di `draft/map.md`: strumenti,
      mappa (`concept atlas`), skill, `features.concept.md` in `examples/carpool/` e `examples/library/`.
- [x] Rigenerazione automatica della mappa: la fa l'hook, se `concept-atlas.html` esiste.
- [x] Server MCP (`concept mcp`): gli strumenti per ogni AI, e le segnalazioni scelte in Atlas passate in blocco.
- [ ] Server MCP: lo strumento per scrivere, per le AI che non modificano i file da sole.
- [x] Atlas, la mappa nuova: tutto il programma come uno schema, con i dati, la strada degli esempi e che cosa rivedere.
- [x] Home di Atlas (`concept home`): prodotti con lo stato, preferiti, note, impostazioni comuni con Atlas, strumenti MCP.
- [ ] Home: issue e pull request di GitHub, e una nota che diventa una issue.
- [ ] Home: ignorare i file lasciati fuori da git apposta, nascondere un prodotto, unire a mano due cartelle.
- [ ] Rifare `docs/assets/atlas.png`: mostra la barra laterale di prima.
- [ ] Sito multilingua su GitHub Pages che mostra Concept Code e Atlas.
- [ ] Le navigazioni scritte per esteso (`andare a Scheda socio del Socio di ciascun Prestito`) non danno un
      cammino in `conceptlib/map.py`, che può segnalare irraggiungibile un'azione che non lo è; lo schema le riconosce già.
- [x] Un file per lingua (`tools/lexicon/`), ontologia senza parole di nessuna lingua, lessico inglese, `examples/hello-en/`.
- [x] Forme delle frasi di `conceptlib/dataflow.py`, `map.py` e `mappage.py` nel lessico: Atlas riconosce i dati anche in inglese.
- [x] Biblioteca in inglese (`examples/library-en/`), con la stessa struttura dell'italiana: stesso modello, stessi dati e fili in Atlas.
- [x] Atlas e segnalazioni nella lingua del programma (`messages` in `tools/lexicon/`), con l'immagine vera nel README.
- [x] Spagnolo: `tools/lexicon/es.json`, `examples/hello-es/`, e una prova con tutte le forme (`tools/tests/fixtures/spanish/`).
- [x] Termini riconosciuti senza contare su maiuscole e spazi (`writing` in `tools/lexicon/`).
- [x] Tedesco: `tools/lexicon/de.json`, `examples/hello-de/`, `tools/tests/fixtures/german/`; il verbo diviso o in fondo alla
      frase si scrive nel lessico con i puntini (`wird … erstellt`, `… ausführt`).
- [x] Cinese semplificato: `tools/lexicon/zh.json`, `examples/hello-zh/`, `tools/tests/fixtures/chinese/`; il proprietario che
      precede il dato (`工具的名称`) si scrive nel lessico con i puntini (`… 的`).
- [x] Giapponese: `tools/lexicon/ja.json`, `examples/hello-ja/`, `tools/tests/fixtures/japanese/`; il verbo in fondo si scrive
      nel lessico con i puntini anche per effetti, navigazione, esiti, condizioni e valori (`… を作成する`, `… とき`, `… として`).
- [x] Riga di comando, indice, diff, risposte MCP e hook nella lingua del programma (`messages`); senza un programma, quella
      del sistema o l'inglese.
- [ ] Testi delle altre lingue (spagnolo, tedesco, cinese, giapponese) riletti da un madrelingua.
- [x] Lacune delle schermate di `examples/library/` trovate dai compiti (elenco in B22): Biblioteca 1.1.
- [ ] Stesso programma su due stack: `examples/library-cloud/` (Cloudflare Workers) e `examples/library-school/`
      (eseguibile Go), da Biblioteca 1.2, con gli stessi 42 esempi superati (2026-12-28). Restano:
      approvazione dell'aspetto, prova su Cloudflare vero e con una casella email vera.
- [ ] Lacune del linguaggio viste in Biblioteca 1.2: convenzione per la forma dei valori (date), oggi
      scritta nelle Garanzie; conservazione dei dati di un Socio cessato (lacuna del programma).
- [ ] Resto di B21: `Dipendenze:` nel compito, `Compiti:` nel profilo, invecchiamento delle schermate.
- [ ] Mockup generato dal programma Concept Code, da confrontare con i materiali di `draft/`.
- [ ] Flusso del primo utente (hello world): installazione → `concept-new` → `concept-realize` →
      modifica con `concept-evolve` → secondo profilo. Esempio in `examples/hello/`.
      Provati `concept-realize` (release `examples/hello-local/`) e `concept-evolve` (0.1 → 0.2, su una
      copia) e il secondo profilo (release `examples/hello-web/`, pagina statica, non
      pubblicata). Provati `concept-new` da zero (`examples/carpool/`) e la sua release
      (`examples/carpool-cloud/`). Provata l'installazione da zero da GitHub (2026-12-24).
      Inciampi sotto.
- [x] Convenzioni obbligatorie: `concept-new` propone valori predefiniti da accettare in blocco.
- [x] Profili pronti per iniziare (`skills/concept-realize/profiles/`: personale locale, piccolo gruppo).
- [x] `concept-realize` senza layout: dirlo all'utente invece di chiederlo.

## Inciampi del flusso (prova su `examples/hello/`)

- [x] Profili e layout citano il programma senza versione (`Programma: Saluti.`); la
      differenza non mette "da rivedere" chi usa il programma se cambiano solo `Versione:`,
      `Versione linguaggio:`, `Layout noti:`, `Profili noti:`.
- [x] "Saluti" (programma, modulo) e "Saluta" (azione) fusi da `a>i`: i nomi propri (azioni,
      moduli, schermate…) si citano solo nella forma dichiarata (03 §2.1); il riferimento porta
      la forma scritta (`as`) e l'indice ne tiene conto.
- [x] Secondo profilo di hello scritto apposta: `profiles/public-web.profile.concept.md` (dal
      browser, senza accesso).
- [x] Il messaggio dell'ingresso vale per mancante e non valido: va scritto per entrambi
      (03 §6.1); hello ora dice "Scrivi il tuo nome, al più 50 caratteri.".
- [x] Spazi intorno al Nome (L-01): un testo inserito vale senza spazi iniziali e finali
      (03 §6.1); esempio "Spazi intorno al nome" in hello.
- [x] hello è ora 0.2: `examples/hello-local/` portata con `concept-evolve` (L-01 chiusa).
- [x] File con BOM (PowerShell, editor Windows) non riconosciuti: ora si leggono con `utf-8-sig`.

## Inciampi di `concept-new` (prova su `examples/carpool/`)

- [x] Plugin installato rimasto indietro con la stessa versione 0.1.0: `plugin.json` non ha più
      `version`, così ogni commit è una versione nuova (README, "Per aggiornarlo"). Provato
      l'aggiornamento da 0.1.0.
- [x] `Regole:` (con `## Esempi`) in un modulo: ora in 07 e negli strumenti, per le regole su
      più concetti o su un Valore.
- [x] Schermata con il nome al plurale di un concetto (Schermata Allenamenti, Concetto
      Allenamento): raggiungibile (WRN08), e `andare alla Schermata Allenamenti` è riconosciuto.
- [x] Aggiramenti tolti da `examples/carpool/`: regole sulla Corsa nel modulo Viaggi, Schermata
      Allenamenti.
- [ ] **Da completare, sospesa il 2026-12-24:** `examples/carpool-cloud/` (realizza la 0.1; il programma è alla 0.2, da portare con `concept-evolve`; profilo
      `small-team`). Codice e prove fatti (93 su 93), non pubblicata. Restano: approvazione
      dell'aspetto; L-01 (Modifica allenamento che cambia il Giorno); prova su Cloudflare.

## Lacune del linguaggio (emerse da `examples/hello/`)

- [x] Azione senza `Effetto:`: valida se ha `Restituisce:` (ERR19).
- [x] Segnaposto `{…}` in ogni testo mostrato o restituito, controllati (ERR10).
- [x] Negli esempi `Allora: restituisce …` (ERR19 se l'azione non restituisce).
- [x] `Mostra: il risultato di <Azione>` (WRN11 se la schermata non la permette).
- [x] Testo vuoto = ingresso mancante; messaggio sull'ingresso (`, altrimenti "…"`), WRN10.

## Strumenti

- [x] Nomi diversi con la stessa chiave (Saluta/Saluto) unificati in silenzio: ora ERR18.
