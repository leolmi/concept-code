# Strumenti del nucleo Concept Code

Strumenti deterministici che lavorano su un progetto Concept Code, validi con qualunque AI o editor.
Solo libreria standard di Python; nessuna installazione.

```
python -I tools/concept.py parse <progetto> [--out <file>]   modello dell'ontologia in JSON
python -I tools/concept.py check <progetto> [--json]          errori, avvisi e formato
python -I tools/concept.py index <progetto> [--md]            indice: elementi, termini, usi (JSON o Markdown)
python -I tools/concept.py map <progetto> [--out <file>]      mappa da esplorare nel browser (concept-map.html)
python -I tools/concept.py atlas <progetto> [--out <file>]    cartina: lo schema di tutto il programma (concept-atlas.html)
python -I tools/concept.py diff <vecchio> <nuovo> [--md]       diff semantico fra due cartelle
python -I tools/concept.py diff <progetto> --from <rev> [--to <rev>] [--md]   ... fra revisioni git
python -I tools/concept.py lexicon [--check]                  rigenera (o confronta) il lessico
python -I tools/tests/run.py                             test
```

## Parti

| Parte | File | Che cosa fa |
|---|---|---|
| Lessico | `conceptlib/lexicon.py`, `lexicon/it.json` | Ricava dalle tabelle di `docs/07-ontology.md` le parole chiave di una lingua e le lega agli identificatori dell'ontologia, compresi gli insiemi chiusi delle tabelle **Valore** (convenzioni, tipi di valore, parole della diagnostica). Non si scrive a mano: `concept.py lexicon` lo rigenera, il test controlla che sia allineato. |
| Parser strutturale | `conceptlib/structure.py` | File → dichiarazioni → sezioni → clausole → voci, esempi e tabelle, con file e riga d'origine. Un'etichetta di un'altra classe, o quasi uguale a una nota, resta come clausola sconosciuta (ERR11). |
| Livello semantico | `conceptlib/model.py` | Termini definiti e riferimenti; attributi; tipo di regole ed effetti dalla forma della frase; messaggi di rifiuto; esempi (tabelle di casi, `come in`); voci di `Permette:`; dati del programma. Le condizioni restano testo: le interpreta l'AI, in `concept.lock`. |
| Controllo | `conceptlib/check.py` | I codici del linguaggio verificabili senza interpretare (vedi sotto), più l'ordinamento della skill di estrazione. Uscita `file:riga CODICE messaggio` o JSON; codice di uscita 1 se ci sono errori. |
| Indice | `conceptlib/index.py` | Per ogni elemento: file, righe di inizio e fine, modulo, sintesi, termini che definisce, elementi che usa e da cui è usato (con le clausole e le righe). Per ogni termine: definizioni e usi. I gruppi seguono l'ordine di lettura: `concept.md`, i moduli di `Moduli:`, i layout, i profili. Con `--md` una pagina da leggere, con link relativi alla radice del progetto. |
| Fatti | `conceptlib/facts.py` | Che cosa creano o eliminano azioni e reazioni, e quali reazioni ne conseguono. Lo usano il controllo (WRN12) e la mappa. |
| Mappa | `conceptlib/map.py`, `conceptlib/map.html` | La pagina da esplorare nel browser (vedi sotto). |
| Flusso dei dati | `conceptlib/dataflow.py` | Chi scrive, legge, mostra e manda fuori ogni singolo dato, dalle forme delle frasi (`Titolo del Libro della Copia`). Lo usa la cartina. |
| Cartina | `conceptlib/atlas.py`, `conceptlib/atlas.html` | Lo schema di tutto il programma nel browser (vedi sotto). |
| Diff semantico | `conceptlib/diff.py` | Confronta due versioni per elemento (`Classe:Nome`), non per righe: elementi aggiunti, tolti, rinominati (stessa classe, contenuto simile), cambiati; per ogni clausola le voci aggiunte, tolte, modificate o riordinate; gli elementi che usano quello cambiato, da rivedere. Le versioni sono due cartelle, due revisioni git (lette con `git show`, senza toccare il repository) o modelli salvati con `parse --out`: così una release conserva il programma che realizza (`.concept/program.model.json`) e lo confronta con quello attuale. |


## Controllo

| Gruppo | Codici |
|---|---|
| Errori | ERR01 (solo i pronomi non ambigui: esso, suo e simili), ERR03 (intervalli tra numeri), ERR07, ERR08, ERR10, ERR11, ERR12, ERR13, ERR14, ERR15, ERR16, ERR17, ERR18, ERR19, ERR20, ERR21 |
| Avvisi | WRN01, WRN02, WRN03 (stati che nessun effetto raggiunge), WRN04, WRN06, WRN07, WRN08, WRN09, WRN10, WRN11, WRN12 |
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
di regole ed effetti, parole degli esempi e desinenze vengono dalle tabelle Valore
dell'ontologia (§12 Grammatica e le tabelle delle classi). Restano in italiano solo i messaggi.
`tests/fixtures/defects` ha un difetto per ogni codice.

## Indice

Un termine definito più volte porta a un solo elemento quando il contesto lo decide: le
dichiarazioni prima degli attributi omonimi; i moduli solo da `Usa:` e `Moduli:`; gli attori
solo da `Chi:` e `Per:`; il programma prima dei layout. Se resta ambiguo (ERR09) porta a tutti.
Gli identificatori `Classe:Nome` sono quelli del modello: il diff semantico li confronterà fra
due versioni.

## Mappa

`concept map` scrive `concept-map.html` nel progetto (non si versiona): una pagina sola, senza
rete, che presenta il programma come un grafo in cui muoversi un nodo alla volta. I nodi sono
attori, funzionalità (che si aprono in azioni, interrogazioni, reazioni e servizi esposti) e informazioni (i concetti); le
funzionalità si collegano fra loro solo attraverso le informazioni. **Ingresso** è ciò che viene da
altri nodi e serve a consumare il nodo: chi lo avvia e le informazioni citate da `Richiede:`,
`Quando:`, `Effetto:`, dalle regole che possono rifiutare e dalle condizioni con un nome.
**Uscita** è ciò che crea, cambia o elimina, e gli attori che avvisa. Le reazioni sono nodi: le fa
scattare un'azione o il tempo, e stanno nella funzionalità che le provoca (o in quella che le cita
con `Reazioni:`). Sotto il nodo, il
dettaglio con file e riga e gli elementi da rivedere se lo si cambia.
La sintesi in apertura è la descrizione sotto `# Programma:`; Funzionalità e Compiti sono quelli
del programma (linguaggio §11.4). Se non ne dichiara, al posto delle funzionalità ci sono i moduli. Codice in `conceptlib/map.py`, pagina in `conceptlib/map.html`.

Se `concept-map.html` (o `concept-atlas.html`) esiste già, l'hook del plugin (`hooks/check_concept.py`) la rigenera ogni volta che
l'AI scrive un file del programma con gli strumenti di scrittura; la pagina aperta va ricaricata.
Dopo modifiche a mano o da terminale si rilancia il comando. Per smettere basta cancellarla.

## Cartina

`concept atlas` scrive `concept-atlas.html` nel progetto (non si versiona): una pagina sola, senza rete, con
tutto il programma su un piano, come uno schema elettrico. La mappa si percorre un nodo alla volta; la
cartina fa vedere l'insieme. Da sinistra a destra: attori, ingressi (schermate, orologio, altri
sistemi), componenti raccolti per funzionalità, informazioni con i loro dati e sistemi esterni.

- **Zoom**: funzionalità, poi componenti, poi clausole, infine il testo del programma.
- **Percorsi**: un clic su un elemento, un dato o un filo accende ciò che lo riguarda. Il pannello dice da dove
  viene e dove va, con file e riga.
- **Dati**: chi scrive ogni attributo e ogni valore calcolato (ƒ), chi lo controlla, lo mostra o lo manda fuori.
  In apertura, i dati che nessuno legge o nessuno scrive.
- **Esempi**: la strada che un esempio fa, dall'attore ai dati scritti; se è rifiutato, il controllo che lo
  ferma, quelli superati e quelli a cui non arriva. Se un'azione si avvia da più schermate si accende la più vicina.
- **Navigazione**: inizio, indietro e avanti; l'indirizzo della pagina porta all'elemento scelto.

Limiti: i dati si riconoscono dalle forme delle frasi, scritte in `dataflow.py` per l'italiano e non prese dal
lessico; una citazione non riconosciuta resta un filo verso il concetto intero. I passaggi sottintesi non hanno
un filo (`il Titolo del Libro` detto di un Prestito passa dalla Copia). I procedimenti non sono sulla
cartina, e i loro esempi nemmeno; i dati che leggono contano per chi li usa.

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
