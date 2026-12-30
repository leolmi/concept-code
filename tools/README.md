# Strumenti del nucleo Concept Code

Strumenti deterministici che lavorano su un progetto Concept Code, validi con qualunque AI o editor.
Solo libreria standard di Python; nessuna installazione.

```
python -I tools/concept.py home [<cartella>]                  la home di Atlas: tutti i prodotti, con stato, note e impostazioni
python -I tools/concept.py parse <progetto> [--out <file>]   modello dell'ontologia in JSON
python -I tools/concept.py check <progetto> [--json]          errori, avvisi e formato
python -I tools/concept.py index <progetto> [--md]            indice: elementi, termini, usi (JSON o Markdown)
python -I tools/concept.py atlas <progetto> [--out <file>]      mappa da esplorare nel browser (concept-atlas.html)
python -I tools/concept.py atlas <progetto> --open              ... accesa: apre i file con il programma predefinito
python -I tools/concept.py atlas --at <file>:<riga>              porta Atlas acceso a quella riga; se è spento lo accende lì
python -I tools/concept.py atlas <progetto> --from <rev> [--open]   ... e mostra che cosa è cambiato da quella revisione git
python -I tools/concept.py diff <vecchio> <nuovo> [--md]       diff semantico fra due cartelle
python -I tools/concept.py diff <progetto> --from <rev> [--to <rev>] [--md]   ... fra revisioni git
python -I tools/concept.py lexicon                            controlla che ogni lingua copra l'ontologia
python -I tools/tests/run.py                             test
```

## Parti

| Parte | File | Che cosa fa |
|---|---|---|
| Lessico | `conceptlib/lexicon.py`, `lexicon/<codice>.json` | Un file per lingua (oggi `it`, `en`, `es`, `de`, `zh` e `ja`), scritto a mano: parole chiave, forme delle frasi e flessioni, legate agli identificatori di `docs/07-ontology.md`. Per aggiungere una lingua basta il suo file. `concept.py lexicon`, e un test, controllano che ogni lingua copra tutti gli identificatori e non ne inventi. |
| Parser strutturale | `conceptlib/structure.py` | File → dichiarazioni → sezioni → clausole → voci, esempi e tabelle, con file e riga d'origine. Un'etichetta di un'altra classe, o quasi uguale a una nota, resta come clausola sconosciuta (ERR11). |
| Livello semantico | `conceptlib/model.py` | Termini definiti e riferimenti; attributi; tipo di regole ed effetti dalla forma della frase; messaggi di rifiuto; esempi (tabelle di casi, `come in`); voci di `Permette:`; dati del programma. Le condizioni restano testo: le interpreta l'AI, in `concept.lock`. |
| Controllo | `conceptlib/check.py` | I codici del linguaggio verificabili senza interpretare (vedi sotto), più l'ordinamento della skill di estrazione. Uscita `file:riga CODICE messaggio` o JSON; codice di uscita 1 se ci sono errori. In fondo al testo, il perché di ogni codice trovato, una volta sola; nel JSON, `why`. |
| Messaggi | `messages` in `lexicon/<codice>.json` | Ciò che tutti gli strumenti dicono, nella lingua del programma. In `why` il motivo di ogni codice: una frase brevissima accanto alla segnalazione e un dettaglio che dice che cosa fare. |
| Indice | `conceptlib/index.py` | Per ogni elemento: file, righe di inizio e fine, modulo, sintesi, termini che definisce, elementi che usa e da cui è usato (con le clausole e le righe). Per ogni termine: definizioni e usi. I gruppi seguono l'ordine di lettura: `concept.md`, i moduli di `Moduli:`, i layout, i profili. Con `--md` una pagina da leggere, con link relativi alla radice del progetto. |
| Fatti | `conceptlib/facts.py` | Che cosa creano o eliminano azioni e reazioni, e quali reazioni ne conseguono. Lo usano il controllo (WRN12) e la mappa. |
| Dati di Atlas | `conceptlib/map.py` | Funzionalità, compiti, che cosa entra ed esce da ogni componente, chi dipende da chi, che cosa è da rivedere. |
| Flusso dei dati | `conceptlib/dataflow.py` | Chi scrive, legge, mostra e manda fuori ogni singolo dato, dalle forme delle frasi (`Titolo del Libro della Copia`). Lo usa la mappa. |
| Atlas | `conceptlib/mappage.py`, `conceptlib/map.html` | La pagina da esplorare nel browser (vedi sotto). |
| Atlas acceso | `conceptlib/live.py` | Il server locale di `concept atlas --open`, che apre i file con il programma predefinito. |
| Home | `conceptlib/home.py`, `conceptlib/home.html` | `concept home`: tutti i prodotti in una pagina (vedi sotto). |
| Prodotti | `conceptlib/products.py` | Trova i prodotti nelle cartelle di sviluppo e ne calcola lo stato da git, programmi, release e `TODO.md`. Solo lettura. |
| Impostazioni e note | `conceptlib/settings.py`, `conceptlib/shared.js` | Ciò che la home e Atlas hanno in comune, in `~/.concept-code/`; il pannello Impostazioni delle due pagine. |
| Server MCP | `conceptlib/mcp.py` | `concept mcp`: gli stessi strumenti per qualunque AI (vedi sotto). |
| Diff semantico | `conceptlib/diff.py` | Confronta due versioni per elemento (`Classe:Nome`), non per righe: elementi aggiunti, tolti, rinominati (stessa classe, contenuto simile), cambiati; per ogni clausola le voci aggiunte, tolte, modificate o riordinate; gli elementi che usano quello cambiato, da rivedere. Le versioni sono due cartelle, due revisioni git (lette con `git show`, senza toccare il repository) o modelli salvati con `parse --out`: così una release conserva il programma che realizza (`.concept/program.model.json`) e lo confronta con quello attuale. |


## Controllo

| Gruppo | Codici |
|---|---|
| Errori | ERR01 (solo i pronomi non ambigui: esso, suo e simili), ERR03 (intervalli tra numeri), ERR07, ERR08, ERR10, ERR11, ERR12, ERR13, ERR14, ERR15, ERR16, ERR17, ERR18, ERR19, ERR20, ERR21 |
| Avvisi | WRN01, WRN02, WRN03 (stati che nessun effetto raggiunge), WRN04, WRN06, WRN07, WRN08, WRN09, WRN10, WRN11, WRN12, WRN13 |
| Forma (avviso) | INT01: regola o effetto che non ha nessuna delle forme dell'ontologia: l'interpretazione non saprebbe tradurlo |
| Formato | FMT01 ordine dei tipi di dichiarazione (O-10), FMT02 ordine delle clausole (O-20, O-20b, O-21, O-21b): regole della skill di estrazione, non del linguaggio |

Restano all'interpretazione assistita: ERR02, ERR04, ERR05, ERR09, WRN05 e gli stati da cui
non si esce (WRN03). ERR12 deduce dal programma quando una convenzione serve (giorni,
importi, schermate, schermate che modificano dati); "Lingue dell'interfaccia" non si deduce.
WRN12 riconosce le reazioni provocate da un'azione solo se scattano quando si crea o si elimina un
concetto; per le altre forme di `Quando:` non segnala niente.
Il controllo confronta identificatori (`timeZone`, `amount`) e prende dal lessico ogni parola
che cerca nel testo (pronomi, parole vaghe, intervalli): nessuna parola di una lingua è
scritta nel codice. Lo stesso vale per il parser: articoli, cardinalità, qualificatori, forme
di regole ed effetti, parole degli esempi e desinenze vengono dal file della lingua (`words`), con gli
identificatori delle tabelle Valore dell'ontologia. Lo stesso vale per Atlas (`dataflow.py`, `map.py`, `mappage.py`). Anche i messaggi
e le scritte di Atlas stanno nel file della lingua (`messages`). Così anche l'indice, il diff e le risposte del server MCP. Dove non c'è un programma,
la riga di comando parla la lingua del sistema (`LC_ALL` la cambia) e il server MCP l'inglese.
`tests/fixtures/defects` ha un difetto per ogni codice.

## Indice

Un termine definito più volte porta a un solo elemento quando il contesto lo decide: le
dichiarazioni prima degli attributi omonimi; i moduli solo da `Usa:` e `Moduli:`; gli attori
solo da `Chi:` e `Per:`; il programma prima dei layout. Se resta ambiguo (ERR09) porta a tutti.
Gli identificatori `Classe:Nome` sono quelli del modello: il diff semantico li confronterà fra
due versioni.

## Atlas

Atlas è la mappa del programma. `concept atlas` scrive `concept-atlas.html` nel progetto (non si versiona): una pagina sola, senza rete, con tutto
il programma su un piano, come uno schema elettrico. Da sinistra a destra: attori, ingressi (schermate, orologio,
altri sistemi), componenti (azioni, interrogazioni, reazioni, servizi esposti) raccolti per funzionalità,
informazioni con i loro dati e sistemi esterni. Funzionalità e Compiti sono quelli del programma
(linguaggio §11.4); se non ne dichiara, al posto delle funzionalità ci sono i moduli.

- **Zoom**: funzionalità, poi componenti, poi clausole, infine il testo del programma.
- **Inizio raccolto**: uno schema troppo alto per leggerlo intero parte con le funzionalità chiuse e le informazioni
  senza i loro dati. Un clic sul titolo di una funzionalità la apre (⊕) e la richiude (⊖) senza perdere la scelta; per
  scegliere una funzionalità aperta si clicca sul suo bordo. «+N dati» mostra i dati di un'informazione, il suo ⊖ li
  toglie; la casa richiude tutto. Una scelta apre da sola le funzionalità che attraversa, se sono poche.
- **Moduli**: nella vista raccolta una cornice con il nome del modulo tiene insieme le sue funzionalità, e nelle altre
  colonne le sue informazioni e le sue schermate; dove il modulo ha una cosa sola non c'è cornice. Il titolo apre e chiude
  tutte le cornici di quel modulo. Con più di 16 funzionalità i moduli partono chiusi, altrimenti aperti. Una scelta apre
  quelli che attraversa, se sono pochi. Una funzionalità sta nel modulo che ha più suoi componenti, e un componente scritto in
  un altro modulo ne porta il nome; se però il programma dichiara le funzionalità in più moduli, ognuna sta nel suo: così
  l'autore decide come raggrupparle. Una schermata sta con i componenti che avvia, o di cui mostra il risultato. Un clic sul bordo di una
  cornice aperta porta al modulo.
- **Fili da mostrare**: i colori in alto sono i tipi di filo del programma (comando, lettura, mostrato in una schermata,
  scrittura, uscita, navigazione, calcolo). Un clic spegne o riaccende un tipo, un doppio clic lascia solo quello. I fili
  spenti spariscono e il resto non si muove; percorsi, numeri e pannello li contano ancora. La scelta resta quando la
  pagina si ricarica, non in una scheda nuova.
- **Percorsi**: un clic su un elemento, un dato o un filo accende ciò che lo riguarda. Ogni filo acceso tiene il suo
  tratto: i tratteggiati scorrono, sui continui scorrono dei punti chiari. Il pannello dice da dove
  viene e dove va e che cosa vogliono dire le condizioni con un nome. Un clic su `file:riga` mostra il brano con
  la riga evidenziata.
- **Tutto, Percorso, Monte, Valle, Vicini**: per i programmi grandi. Con «Tutto» il resto si attenua; con «Percorso» resta solo ciò
  che riguarda la scelta, con «Monte» solo da dove viene (chi la avvia o la scrive, con quali dati), con «Valle» solo ciò
  che tocca (dati scritti, reazioni, avvisi, dove si vede), con «Vicini» solo ciò che le è collegato direttamente. Lo
  schema si ricompone da vicino, e un numero dice quanto manca («+3 dati, +7 collegati»): un clic lo aggiunge, un passo
  alla volta, e Indietro lo toglie. In Monte e Valle il numero conta solo i collegati in quel verso. Compiti, esempi e
  «Se lo modifico» non hanno un verso: si vedono interi. Se i componenti sono più di 16 si raccolgono nelle loro
  funzionalità, che un clic apre. Il modo resta scelto passando da un elemento all'altro ed è nell'indirizzo della pagina.
- **Dati**: chi scrive ogni attributo e ogni valore calcolato (ƒ), chi lo controlla, lo mostra o lo manda fuori.
  In apertura, i dati che nessuno legge o nessuno scrive.
- **Esempi**: la strada che un esempio fa, dall'attore ai dati scritti; se è rifiutato, il controllo che lo
  ferma, quelli superati e quelli a cui non arriva. Se un'azione si avvia da più schermate si accende la più vicina.
- **Se lo modifico**: accende gli elementi da rivedere se si cambia un elemento, o una sola delle sue regole.
- **Da rivedere**: rifiuti senza esempio, azioni irraggiungibili e segnalazioni del controllo, con un segno
  sugli elementi. Sotto ogni segnalazione il perché; con un clic, che cosa fare.
- **Cambiato**: con `--from <revisione>`, che cosa è cambiato da quella revisione git: un segno sugli elementi aggiunti (+)
  e cambiati (~), l'elenco clausola per clausola e chi usa ciò che è cambiato. Gli elementi tolti stanno solo nell'elenco.
- **Navigazione**: inizio, indietro e avanti; l'indirizzo della pagina porta all'elemento scelto. La ricerca trova
  anche ciò che non è sullo schema (moduli, procedimenti, messaggi, layout, profili) e ne apre il testo.

Atlas si legge soltanto: il testo si scrive nell'editor o con l'AI. Una pagina web non può chiedere al sistema di
aprire un file, perciò `concept atlas --open` tiene acceso un piccolo server locale (`conceptlib/live.py`, solo
libreria standard) finché non si preme Ctrl+C. Non scrive `concept-atlas.html`: dà la pagina al browser, la ricalcola a ogni
caricamento, e un clic su `file:riga` apre il file con il programma che l'utente ha scelto per i `.md`:

| Sistema | Come | Se nessun programma è associato |
|---|---|---|
| Windows | come un doppio clic | la finestra «Apri con» |
| macOS | `open` | l'editor di testo predefinito (`open -t`) |
| Linux | `xdg-open` | `gio open`; altrimenti la pagina lo dice |

Il sistema apre il file, non la riga: il numero resta nel pannello. Il server risponde solo a questo computer, a un
indirizzo che cambia a ogni avvio, e apre solo i file del programma. Va lanciato sul computer dove sta il
browser: in un container o via SSH si usa la pagina normale.

### Dal testo ad Atlas

`concept atlas --at <file>:<riga>` porta la pagina aperta a quella riga, senza aprirne un'altra: il brano nel pannello e, sullo
schema, il dato che la riga definisce, l'esempio in cui cade o l'elemento che la contiene, nel modo scelto (Percorso,
Monte...). Se il programma è cambiato da quando la pagina è stata aperta, la pagina si ricarica. Se nessuna pagina è aperta ne
apre una; se Atlas è spento lo accende, e il comando resta in esecuzione. Il browser non viene in primo piano da solo.

Ogni editor che sa passare file e riga a un comando può farlo con un tasto. In VS Code, senza estensioni, in
`.vscode/tasks.json` (al posto di `<concept-code>` la cartella di questo repository):

```json
{
  "version": "2.0.0",
  "tasks": [{
    "label": "Mostra in Atlas",
    "type": "process",
    "command": "python",
    "args": ["-I", "<concept-code>/tools/concept.py", "atlas", "--at", "${file}:${lineNumber}"],
    "presentation": {"reveal": "silent", "panel": "shared"},
    "runOptions": {"instanceLimit": 9},
    "problemMatcher": []
  }]
}
```

e nelle scorciatoie (`keybindings.json`):

```json
{"key": "ctrl+alt+a", "command": "workbench.action.tasks.runTask", "args": "Mostra in Atlas"}
```

Limiti: i dati si riconoscono dalle forme delle frasi, con le parole del lessico (`words`: soprattutto `Grammar`,
`Screen`, `Input`); una citazione non riconosciuta resta un filo verso il concetto intero. Un nome preceduto dal suo tipo (`the message Due
date notice`) è un nome, non una citazione di `Due date`; senza il tipo non si distingue. I passaggi sottintesi non hanno
un filo (`il Titolo del Libro` detto di un Prestito passa dalla Copia). I procedimenti non sono sullo
schema; i dati che leggono contano per chi li usa. Su uno schermo stretto si legge meglio `concept index --md`.

Se `concept-atlas.html` esiste già, l'hook del plugin (`hooks/check_concept.py`) la rigenera ogni volta che
l'AI scrive un file del programma con gli strumenti di scrittura; la pagina aperta va ricaricata.
Dopo modifiche a mano o da terminale si rilancia `concept atlas`. Per smettere basta cancellarla. Fino al 2026-12 il comando era `concept map` e la pagina
`concept-map.html`: il comando funziona ancora, e l'hook aggiorna anche quella pagina.

## Home

`concept home` apre nel browser una pagina con tutti i prodotti su cui si lavora. `concept home <cartella>` aggiunge prima quella
cartella di sviluppo; se non ce n'è nessuna, la pagina la chiede. Resta accesa fino a Ctrl+C, che spegne anche gli Atlas
aperti da lì; se è già accesa, il comando apre quella.

**Prodotti.** Sono le cartelle con `.git` o `concept.md` al primo livello di una cartella di sviluppo. `nome` e `nome.concept` sono un
prodotto solo; così un programma e la release accanto che lo cita (`Progetto:` in `.concept/release.md`). I programmi si cercano
fino a tre livelli sotto.

**Stato.** Non si scrive: si calcola a ogni lettura.

| Colore | Che cosa |
|---|---|
| Rosso, non va | cartella senza git, programma con errori o che non si legge |
| Giallo, a metà | release indietro rispetto al programma, modifiche di `.concept/changes/` non verificate, file non committati, commit da inviare |
| Neutro, manca | repository solo su questo computer, avvisi, aspetti da approvare, lacune, voci aperte di `TODO.md` |

I preferiti stanno in cima; poi i prodotti con un commit negli ultimi 60 giorni; gli altri sono raccolti in «Fermi». In ogni gruppo
vengono prima i rossi e i gialli. «Commit da inviare» confronta con l'ultimo stato noto del server: la home non usa la rete.

**Aprire.** Dal pannello di un prodotto: Atlas, la cartella, l'editor (si sceglie nelle impostazioni fra quelli installati), Claude in un
terminale, il repository in rete. Il server apre solo le cartelle dei prodotti che ha trovato.

**Note.** Si scrivono in fondo al pannello, per il prodotto aperto o per nessuno. «Fatta» la toglie dall'elenco; nel file resta, con la data.

**Impostazioni** (l'ingranaggio, anche in Atlas): cartelle di sviluppo, lingua, tema, editor. Con la lingua automatica Atlas parla quella
del programma e la home quella del sistema. In un Atlas salvato su file si cambia solo il tema, che resta in quel browser.

Tutto sta in `~/.concept-code/` (`settings.json`, `notes.json`), o nella cartella di `CONCEPT_CODE_HOME`. Nei prodotti non si scrive niente.

## Server MCP

`concept mcp [<cartella>]` dà a un'AI le stesse informazioni che una persona vede nella mappa. Il plugin lo attiva da
solo in Claude Code; le altre AI lo avviano con `python -I <concept-code>/tools/concept.py mcp <cartella>`.
Se Python si chiama in un altro modo (`python3` su macOS e su molti Linux), il plugin lo prende dalla variabile
d'ambiente `CONCEPT_PYTHON`.

| Strumento | Che cosa dà |
|---|---|
| `check` | tutte le segnalazioni, con il perché e che cosa fare; si possono filtrare per codice o file |
| `explain` | che cosa vuol dire un codice |
| `read` | un elemento con le sue righe, chi usa, chi lo usa, che cosa è da rivedere; senza nome, l'indice |
| `impact` | che cosa rivedere se cambia un elemento, o una sola delle sue regole |
| `diff` | che cosa è cambiato fra due revisioni git |
| `current_selection` | che cosa la persona ha scelto nella mappa accesa, comprese le segnalazioni da lavorare |
| `show` | porta la mappa accesa a un elemento, a una sua regola, a un esempio o a una riga, nel modo di guardare chiesto |

| `home` | apre la home, accendendola se serve; con `product` la porta a quel prodotto |
| `products` | tutti i prodotti con il loro stato, o tutto di uno solo |
| `notes`, `add_note`, `close_note` | le note da fare; ne aggiunge una; la segna come fatta |
| `settings` | impostazioni e preferiti: li mostra o li cambia |

Nessuno strumento scrive nei progetti: `add_note`, `close_note` e `settings` scrivono solo in `~/.concept-code/`. La home accesa dall'AI
si spegne da sola dopo mezz'ora senza pagine aperte. Il progetto è quello di `project`, o l'unico sotto la cartella di lavoro.

**Da Atlas all'AI.** Ogni segnalazione ha una casella, e ogni gruppo una per tutte. Con `concept atlas --open` l'AI
collegata riceve le segnalazioni scelte quando le si chiede di lavorarle: la mappa non le può scrivere per prima.
«Copia per l'AI» mette lo stesso elenco negli appunti, per le AI senza MCP e per la mappa salvata su file.
La mappa accesa tiene la scelta in memoria e lascia il suo indirizzo in `~/.concept-code/lit/`, finché non si spegne.

## Diff

Non sono modifiche: spazi, righe vuote, a capo, il punto finale di una voce, lo spostamento di
una dichiarazione in un altro file (segnalato come `movedFrom`). Gli attributi si riconoscono
per nome e le convenzioni per tipo, così un cambio di tipo o di valore è una voce modificata,
non una tolta e una aggiunta; le altre voci si accoppiano per somiglianza del testo. L'ordine
conta solo dove lo dice il linguaggio (`Quando:`, `Moduli:`, `Passi:`, `Ordinati per:`).
È la base di `concept-evolve`: la differenza fra la versione che una release realizza e quella
attuale dice quali parti del codice toccare.

Funzionalità, Compiti, il modulo che contiene solo quelli e, del programma, descrizione, intento,
elenco dei moduli e rimandi non riguardano le release: la modifica è elencata con
`"normative": false`, senza elementi da rivedere.

## Termini

Un termine si riconosce parola per parola, senza le vocali finali: `Socio` e `Soci`, `Copia` e
`Copie` hanno la stessa chiave; si prende il termine più lungo che combacia. Gli ingressi con un
tipo (`una Password (testo)`) e i nomi introdotti da `Sia` in un procedimento valgono solo nel
loro elemento. Un tipo premesso al nome (`la Schermata Allenamenti`) sceglie la dichiarazione di quel tipo. Una parola con l'iniziale maiuscola a metà frase che non è un termine finisce in
`unresolved` (ERR10), solo per i file del programma; le sigle tutte maiuscole (ISBN, IBAN) no.

## Risultati attesi

`tests/expected/` contiene il modello dell'esempio `examples/library` e del progetto minimo
`tests/fixtures/cases`, e l'indice della biblioteca. Dopo una modifica voluta al parser si rigenerano con
`CONCEPT_UPDATE_EXPECTED=1 python -I tools/tests/run.py` e si rilegge la differenza.
