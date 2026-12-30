# Ontologia del linguaggio

> Bozza, allineata a [Linguaggio](03-language.md) bozza 0.1. Il linguaggio spiega e dà
> esempi; questo file fissa la **struttura**: che cosa esiste in un progetto Concept Code, con quali
> proprietà e quali legami. Se i due divergono, è un difetto da correggere; una modifica del
> linguaggio si scrive prima qui.

L'ontologia è il bersaglio di tutto ciò che lavora sui programmi Concept Code:

- la **forma canonica** (§14 del linguaggio, `concept.lock`) è un insieme di istanze di queste
  classi;
- la **diagnostica** (ERR, WRN) è il controllo che un programma rispetti i vincoli scritti
  qui;
- l'**estrazione** (skill `concept-extraction`) traduce il software esistente in istanze di
  queste classi.

## 1. Lingue: tre livelli di nome

| Livello | Lingua | Dove compare | Esempio |
|---|---|---|---|
| **Identificatore** dell'ontologia | inglese, sempre | qui, nella forma canonica, in `concept.lock`, nella diagnostica, negli strumenti e nelle regole della skill | `Concept`, `Action.requires` |
| **Parola chiave** | la lingua del programma (`Lingua:` in `concept.md`), presa dal lessico | il testo del programma | `# Concetto:`, `Richiede:` |
| **Termine di dominio** | la lingua del programma, mai tradotto | il testo del programma e la forma canonica | `Prestito`, `Data di scadenza` |

Regole:

- **Un programma è scritto in una sola lingua**, parole chiave e termini. Gli identificatori
  non compaiono mai nel testo di un programma.
- **Il ponte è il lessico**, non la traduzione: un file per lingua, `tools/lexicon/<codice>.json`,
  scritto a mano. Lega agli identificatori di queste tabelle le tre cose che una lingua mette di suo:
  parole chiave, forme delle frasi, flessioni. Aggiungere una lingua vuol dire aggiungere un file.
- **Questo file non contiene le parole di nessuna lingua.** Gli esempi nelle note sono in italiano, come
  il resto della documentazione. `concept.py lexicon` controlla che ogni lingua copra tutti gli
  identificatori e non ne inventi.
- **I termini di dominio non si traducono**, nemmeno nella forma canonica:
  `Concept "Prestito"`, non `Concept "Loan"`. Tradurli introdurrebbe una seconda lingua
  proprio dove l'ambiguità costa di più.
- È la stessa regola dei nomi di file e cartelle ([Architettura](02-architecture.md)):
  ciò che leggono gli strumenti è in inglese, ciò che leggono le persone è nella lingua di
  chi mantiene il progetto.

## 2. Notazione

- Classi in `PascalCase`, proprietà in `camelCase`, riferite come `Classe.proprietà`.
- Cardinalità: `1`, `0..1`, `1..*`, `0..*`.
- Tipo `→ Classe`: riferimento a un'istanza di un'altra classe; `testo`: testo libero o
  espressione in linguaggio controllato; `{a, b}`: scelta fra valori fissi; `{Classe}`: scelta
  fra i valori elencati nella tabella **Valore** della classe.
- Tabella **Valore**: gli identificatori di un insieme chiuso (in `camelCase`, inglese) con le
  loro parole nel lessico; uno strumento confronta sempre gli identificatori, mai le parole.
- *Astratta*: classe che non si dichiara direttamente, solo attraverso le sottoclassi.
- Colonna **Nel testo**: come la proprietà compare in un programma. `clausola` è un'etichetta con i due
  punti, `sezione` un titolo `##`, `etichetta variabile` un'etichetta con una parte libera (`Per ogni …:`):
  per queste ogni lingua ha la propria etichetta. Negli altri casi dice dove sta, o quale valore la introduce.
- `Vincoli:` dice quali regole valgono sulle istanze e quale codice di diagnostica le
  controlla.

Le classi che si dichiarano in un programma, `# <parola della lingua>: <nome>`:

| Classe che si dichiara | Note |
|---|---|
| `Program` | in `concept.md` |
| `Module` | |
| `Feature` | |
| `Task` | |
| `Concept` | |
| `Value` | |
| `Actor` | |
| `Action` | |
| `Reaction` | |
| `Procedure` | |
| `Query` | |
| `Message` | |
| `ExternalSystem` | |
| `ExposedService` | |
| `Screen` | |
| `Path` | |
| `GuaranteeBlock` | senza nome |
| `Layout` | fuori dal programma |
| `Window` | nei layout |
| `Style` | nei layout |
| `Profile` | fuori dal programma |

## 3. Progetto e programma

### Project — progetto Concept Code

La cartella che contiene il programma con i suoi layout e profili. Non ha parola chiave: lo
identifica `concept.md`.

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `program` | — | 1 | → Program | |
| `layouts` | cartella `layouts/` | 0..* | → Layout | |
| `profiles` | cartella `profiles/` | 0..* | → Profile | |
| `contracts` | cartella `contracts/` | 0..* | → ContractFile | |
| `releases` | progetti `<nome>-<specifica>/` | 0..* | → Release | inversa di `Release.project` |

### Program — programma, in `concept.md`

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `name` | intestazione | 1 | testo | |
| `description` | prosa sotto l'intestazione | 0..1 | descrizione | la sintesi, in una frase; non normativa |
| `version` | clausola | 1 | testo | |
| `languageVersion` | clausola | 1 | testo | |
| `language` | clausola | 1 | testo | sceglie il lessico |
| `intent` | sezione | 1 | descrizione | non normativo |
| `outOfScope` | clausola | 0..* | testo | normativo |
| `modules` | clausola | 1..* | → Module | ordinati |
| `knownLayouts` | clausola | 0..* | → Layout | solo indicazione di lettura |
| `knownProfiles` | clausola | 0..* | → Profile | solo indicazione di lettura |
| `conventions` | clausola | 0..* | → Convention | |
| `guarantees` | clausola | 0..* | → Guarantee | |

| Valore | Note |
|---|---|
| `readingSection` | la sezione che contiene `modules` |
| `rulesSection` | la sezione che contiene `conventions` |

Vincoli: ogni file `.concept.md` è citato (ERR13); le convenzioni obbligatorie ci sono (ERR12).

### Module — modulo

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `name` | intestazione | 1 | testo | |
| `file` | — | 1 | nome di file | in inglese |
| `uses` | clausola | 0..* | → Module | |
| `rules` | clausola | 0..* | → Rule | regole su più concetti, o su un valore, che non ha regole proprie |
| `examples` | sezione | 0..* | → Example | esempi delle regole |
| `declarations` | — | 0..* | → Declaration | le dichiarazioni del file |

Vincoli: le dipendenze non formano cicli (ERR14); un modulo vede solo i termini dei moduli
che usa.

### Feature — funzionalità

Che cosa fa il sistema (03 §11.4). Organizza la lettura: nessun valore sul comportamento.

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `queries` | clausola | 0..* | → Query | la stessa può stare in più Feature |
| `actions` | clausola | 0..* | → Action | in una sola Feature (ERR21) |
| `reactions` | clausola | 0..* | → Reaction | in una sola Feature (ERR21); quelle che nessuna azione provoca |
| `services` | clausola | 0..* | → ExposedService | in una sola Feature (ERR21) |

Vincoli: cita almeno un elemento (ERR20), e solo elementi dichiarati (ERR10). Se il programma ha
almeno una Feature, ogni azione, interrogazione, servizio esposto e reazione che nessuna azione
provoca sta in una (WRN12).

### Task — compito

Che cosa ottiene un attore (03 §11.4). Come Feature, nessun valore sul comportamento.

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `for` | clausola | 1 | → Actor | |
| `result` | clausola | 1 | testo | che cosa è vero quando ha finito |
| `queries` | clausola | 0..* | → Query | |
| `actions` | clausola | 0..* | → Action | |
| `reactions` | clausola | 0..* | → Reaction | fanno una parte del lavoro al posto dell'attore |

Vincoli: ha `for` e `result` e cita almeno un elemento (ERR20), e solo elementi dichiarati
(ERR10). Non cita schermate.

### Declaration — dichiarazione (astratta)

Ogni `# Tipo: Nome`. Sottoclassi: Concept, Value, Action, Reaction, Procedure, Query,
Actor, Screen, Path, ExposedService, Message, ExternalSystem, GuaranteeBlock, Feature, Task; nei
layout Layout, Window, Style; fuori dal programma Profile.

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `name` | intestazione, dopo la parola che dichiara la classe | 0..1 | → Term | assente solo in `# Garanzie`; in Feature e Task è un titolo, non un termine |
| `description` | prosa senza etichetta | 0..1 | descrizione | non normativa (WRN06 se sembra una regola) |
| `notes` | nota (`>`) | 0..* | descrizione | non normativa |

### Term — termine definito

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `text` | iniziale maiuscola | 1 | testo | anche più parole |
| `plural` | fra parentesi: `Attribute.plural` | 0..1 | testo | solo i plurali irregolari |
| `aliases` | `Attribute.aliases` | 0..* | testo | |
| `definedBy` | — | 1..* | → Declaration, Attribute, NamedCondition, State | al più una dichiarazione per tipo; con più tipi decide il contesto o il tipo premesso (`la Schermata Catalogo`), altrimenti ERR09 |

Vincoli: ogni termine usato è definito (ERR10); un termine per concetto (ERR02).

### Convention — convenzione

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `kind` | voce di `Program.conventions` | 1 | {Convention} | il testo prima di `:` |
| `value` | testo dopo `:` | 1 | testo | |

| Valore | Note |
|---|---|
| `timeZone` | obbligatoria sempre |
| `calendar` | obbligatoria se il programma usa durate in giorni |
| `currency` | obbligatoria se il programma usa importi |
| `amountRounding` | obbligatoria se il programma usa importi |
| `defaultTextLength` | obbligatoria sempre |
| `textComparison` | obbligatoria sempre |
| `unavailableActions` | obbligatoria se il programma ha schermate |
| `interfaceLanguages` | obbligatoria se i testi si mostrano in più lingue |
| `unsavedChanges` | obbligatoria se il programma ha schermate che modificano dati |
| `alwaysAvailableCommands` | facoltativa |

### Guarantee — garanzia

Voce di `Garanzie:` in `concept.md` o di un blocco `# Garanzie` (GuaranteeBlock) di un modulo.

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `statement` | voce dell'elenco | 1 | testo | normativo |

## 4. Dominio

### Concept — concetto

Cosa del dominio con identità.

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `attributes` | clausola | 0..* | → Attribute | anche le relazioni |
| `identifiedBy` | clausola | 0..* | → Attribute | identità per le persone |
| `specializes` | clausola | 0..1 | → Concept | con `Ha anche:` per gli attributi in più |
| `rules` | clausola | 0..* | → Rule | |
| `states` | clausola | 0..* | → State | |
| `initialState` | clausola | 0..1 | → State | richiesto se ci sono stati |
| `finalStates` | clausola | 0..* | → State | |
| `history` | clausola | 0..1 | → History | |
| `custodian` | clausola | 0..1 | → ExternalSystem | |
| `properties` | clausola | 0..* | → Property | |
| `examples` | sezione | 0..* | → Example | esempi delle regole |

Vincoli: ogni stato raggiungibile e niente uscite dagli stati finali (WRN03); qualche
azione crea il concetto o una sua specializzazione, salvo che sia custodito (WRN04).

### Value — valore

Dato composto senza identità.

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `attributes` | clausola | 1..* | → Attribute | |

### Attribute — attributo o relazione

Una voce di `Ha:`.

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `name` | il termine della voce | 1 | → Term | |
| `type` | fra parentesi, o il termine stesso | 1 | → ValueType, Concept, Value | se il nome è un concetto, il tipo si omette |
| `cardinality` | parole che aprono la voce, oppure `optional` | 1 | cardinalità | obbligatorio salvo `facoltativo` |
| `unique` | parola, con l'ambito se c'è | 0..1 | sì / → Attribute | ambito dell'unicità |
| `rejectionMessage` | `Precondition.otherwise` in fondo alla riga | 0..1 | testo | messaggio per un valore non valido (03 §4.1) |
| `assignedBySystem` | parola | 0..1 | sì/no | richiede una regola di assegnazione o un'attesa (WRN07) |
| `format` | parola, seguita da un testo | 0..1 | testo | |
| `partOf` | parola, seguita dal contenitore | 0..1 | sì/no | composizione: si elimina con il contenitore |

| Valore | Note |
|---|---|
| `atMostOne` | cardinalità 0..1 (senza articolo: 1, con l'articolo indeterminativo) |
| `oneOrMore` | 1..* |
| `zeroOrMore` | 0..* |
| `twoOrMore` | 2..* |
| `range` | N..M |
| `optional` | 1 → 0..1, 1..* → 0..* |
| `unique` | seguito dall'ambito, se c'è |
| `assignedBySystem` | |
| `format` | |
| `partOf` | |
| `aliases` | |
| `plural` | |

La relazione inversa è implicita ("i Prestiti della Copia").

### ValueType — tipo di valore

| Valore | Note |
|---|---|
| `text` | su una riga: con un a capo all'interno non è valido |
| `longText` | può andare a capo |
| `integer` | |
| `decimal` | |
| `amount` | richiede le convenzioni Valuta e Arrotondamento importi |
| `percentage` | |
| `quantity` | |
| `date` | |
| `time` | |
| `instant` | |
| `duration` | in giorni richiede la convenzione Calendario |
| `boolean` | |
| `document` | |
| `image` | |
| `choice` | |

Più i tipi standard di dominio (`indirizzo email`, `codice fiscale`, `IBAN`, …). Ognuno con
i propri limiti facoltativi (`di al più N caratteri`, `da N a M`, `con 2 decimali`, `di tipo
pdf`).

### State — stato

Un valore di scelta del ciclo di vita, scritto in minuscolo. Le transizioni non si
dichiarano: sono gli effetti `diventa` delle azioni.

| Valore | Note |
|---|---|
| `attribute` | l'attributo che tiene lo stato, quando nessun attributo elenca gli stati |

### History — storico

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `recorded` | dopo `Grammar.with` | 0..* | → Attribute | registrati per ogni versione |

Espressioni che introduce: `versions` (le versioni del Y), `currentVersion` (la versione
corrente), `versionAt` (la versione in vigore il …), `active` (attivo: non eliminato).

### Rule — regola (astratta)

| Sottoclasse | Proprietà |
|---|---|
| `Derivation` | `target` → Attribute; `expression` |
| `NamedCondition` | `term` → Term (l'aggettivo); `condition` |
| `Constraint` | `condition`; `rejectionMessage` (`, altrimenti "…"`, 0..1); `kind` {`invariant`, `change`}: sempre vero, oppure sul cambiamento di un valore |
| `Expectation` | `statement`; `decidedBy` → ExternalSystem (il custode) |

| Valore | Note |
|---|---|
| `copula` | Derivation, NamedCondition |
| `when` | NamedCondition |
| `constraint` | Constraint |
| `change` | Constraint di tipo `change` |
| `expectation` | Expectation |

Un vincolo vale per tutte le azioni, in qualunque modulo sia scritto. Un'attesa non rifiuta
nessuna azione.

### Property — proprietà

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `statement` | voce di `Concept.properties` | 1 | testo | si verifica, non si impone (WRN05) |

## 5. Comportamento

### Action — azione

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `who` | clausola | 1..* | → Actor, con condizione | fonte di verità dei permessi; `chiunque` |
| `requires` | clausola | 0..* | → Input | |
| `when` | clausola | 0..* | → Precondition | ordinate: vale il primo rifiuto |
| `effects` | clausola | 0..* | → Effect | atomici: tutti o nessuno; senza effetti serve `returns` (ERR19) |
| `returns` | clausola | 0..1 | testo con `{segnaposto}` | un elemento, un valore o un testo composto (`il testo "Ciao, {Nome}!"`) |
| `examples` | sezione | 0..* | → Example | WRN01 se mancano |

| Valore | Note |
|---|---|
| `anyone` | in `Chi:`: ogni attore |
| `performer` | dopo il nome di un attore: l'elemento che corrisponde a chi esegue |

### Input — ingresso

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `type` | voce di `requires` o `receives` | 1 | → Concept, Value, ValueType | `i dati di un Y` = gli attributi non assegnati di Y |
| `cardinality` | come negli attributi | 1 | cardinalità | |
| `alias` | parola, seguita dal nome | 0..1 | → Term | obbligatorio con due ingressi dello stesso tipo |
| `rejectionMessage` | `Precondition.otherwise` | 0..1 | testo | rifiuto per ingresso mancante o non valido (uno solo per i due casi); un testo vale senza spazi iniziali e finali, e vuoto è mancante |

| Valore | Note |
|---|---|
| `alias` | seguito dal nome dell'ingresso |
| `data` | tutti gli attributi non assegnati; anche in un effetto `Create`: `con i dati indicati` |

### Precondition — precondizione

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `condition` | voce di `Action.when` | 1 | testo | |
| `rejectionMessage` | `otherwise` | 0..1 | testo | WRN02 se manca |

| Valore | Note |
|---|---|
| `otherwise` | introduce il messaggio di rifiuto, anche nei vincoli e negli attributi |

### Effect — effetto (astratta)

| Sottoclasse | Che cosa accade |
|---|---|
| `Create` | nasce un elemento di un concetto, con i valori dei suoi attributi |
| `Delete` | un elemento smette di esistere |
| `Set` | un attributo prende un valore |
| `Increase` / `Decrease` | un valore numerico cresce o cala di una quantità |
| `Add` / `Remove` | un elemento entra in un insieme, o ne esce |
| `Send` | un messaggio parte verso un destinatario, attraverso un sistema esterno |
| `Record` | si conserva un fatto |
| `Request` | si chiede una capacità a un sistema esterno |
| `Expect` | esito atteso di una richiesta |


Le parole che riconoscono la sottoclasse; quelle che aprono la frase si cercano prima.

| Valore | Note |
|---|---|
| `request` | `Request`; il sistema sta dopo (`si chiede al …`) o prima (`the Mail is asked to …`); con `toArticle`, `ofArticle` e `with` (Grammar) |
| `expect` | `Expect` |
| `create` | `Create`; il concetto, con l'articolo indeterminativo, sta dopo (`si crea un Prestito con …`) o prima (`a Loan is created with …`) |
| `delete` | `Delete` |
| `send` | `Send` |
| `record` | `Record` |
| `add` | `Add` |
| `remove` | `Remove` |
| `set` | `Set`, seguito dal valore |
| `increase` | `Increase` |
| `decrease` | `Decrease` |

### Reaction — reazione

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `trigger` | clausola | 0..1 | → Event | |
| `schedule` | frase: `Grammar.every` | 0..1 | testo | una delle due |
| `forEach` | etichetta variabile | 0..1 | testo | |
| `effects` | clausola | 1..* | → Effect | oppure l'elenco dopo `forEach` |

| Valore | Note |
|---|---|
| `scheduleUnit` | dopo `every` (Grammar), o un numero |

`Event`: `{si crea un X, si elimina un X, lo Stato di un X diventa s, un attributo di un X
cambia, una condizione diventa vera}`.

### Procedure — procedimento

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `receives` | clausola | 0..* | → Input | |
| `returns` | clausola | 1 | → ValueType, Concept, Value | |
| `steps` | clausola | 1..* | testo | `Sia` introduce nomi locali; nessun effetto |

| Valore | Note |
|---|---|
| `let` | apre un passo che introduce un nome locale |

### Query — interrogazione

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `who` | clausola | 1..* | → Actor | |
| `receives` | clausola | 0..* | → Input | |
| `lists` | clausola | 1 | testo | |
| `orderedBy` | clausola | 1 | testo | ERR08 se manca |
| `forEach` | clausola | 0..* | testo, oppure → Query (`come <Interrogazione>`) | |

| Valore | Note |
|---|---|
| `unordered` | in `lists`, al posto di `orderedBy` |

## 6. Interazione

### Actor — attore

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `is` | clausola | 0..1 | → Concept | l'attore è un elemento di quel concetto; serve per usarlo come dato (ERR17) |
| `specializes` | clausola | 0..1 | → Actor | può e vede tutto ciò che può e vede l'attore esteso; eredita `is` |
| `sees` | clausola | 0..* | testo | visibilità dei dati |

### Screen — schermata

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `for` | clausola | 1..* | → Actor | |
| `about` | clausola | 0..1 | → Concept | |
| `initial` | clausola | 0..1 | sì/no | |
| `shows` | clausola | 1..* | testo con `{segnaposto}` | `il risultato di <Azione>`: ciò che ha restituito l'ultima esecuzione da qui (WRN11) |
| `allows` | clausola | 0..* | → Action, Query, Navigation | con `(solo un X)`; con una Confirmation |
| `remembers` | clausola | 0..* | testo | che cosa si conserva e fino a quando |

| Valore | Note |
|---|---|
| `navigate` | `Navigation`, seguito dalla schermata |
| `result` | in `shows`, seguito dall'azione o dall'interrogazione |
| `scope` | in `allows`, apre la parte che dice su che cosa: ciò che segue non è un comando |

`Navigation`: `andare a <Schermata>`. Vincoli: ogni attore ha una schermata iniziale e ogni
schermata è raggiungibile (WRN08), contando anche la convenzione Comandi sempre disponibili;
ogni azione di un attore con schermate è permessa in una di esse o in quella convenzione (WRN13).
L'aspetto non sta qui: sta nelle Window dei layout.

### Confirmation — conferma

Parte di una voce di `Permette:`.

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `text` | `withConfirmation` | 0..1 | testo con segnaposto | o `text` o `warnings` |
| `condition` | `if`, dopo il testo | 0..1 | condizione | senza, la conferma si chiede sempre |
| `warnings` | `withWarnings`, poi le voci | 0..* | → Warning | si chiede se almeno un avviso vale |
| `choices` | `withChoices` | 0..2 | testo | senza, conferma e rinuncia nella lingua dell'interfaccia |

| Valore | Note |
|---|---|
| `withConfirmation` | seguito dal testo tra virgolette |
| `withWarnings` | |
| `withChoices` | |
| `if` | condizione della conferma o di un avviso |

`Warning`: voce `"testo", se <condizione>`.

### Path — percorso

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `for` | clausola | 1..* | → Actor | |
| `steps` | clausola | 1..* | testo | |
| `canGoBack` | clausola | 0..1 | testo | |
| `onAbandon` | clausola | 0..1 | testo | |
| `onComplete` | clausola | 0..1 | → Effect | |

### ExposedService — servizio esposto

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `for` | clausola | 1..* | → Actor | |
| `receives` | clausola | 0..* | → Input | |
| `responds` | clausola | 1 | testo | |
| `contract` | clausola | 0..1 | → ContractFile | senza, la forma è libera |

### Message — messaggio

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `subject` | clausola | 0..1 | testo con `{segnaposto}` | |
| `text` | clausola | 1 | testo con `{segnaposto}` | |

### ContractFile — contratto allegato

Un file in `contracts/` (OpenAPI, WSDL, tracciato…): l'unica forma tecnica ammessa nel
programma, come standard da rispettare.

## 7. Sistemi esterni

### ExternalSystem — sistema esterno

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `capabilities` | clausola | 1..* | → Capability | |
| `onOutcome` | etichetta variabile | 0..* | esito → testo | che cosa accade con quell'esito |
| `onNoResponse` | clausola | 0..1 | testo | nessun esito |
| `contract` | clausola | 0..1 | → ContractFile | |
| `custodies` | — | 0..* | → Concept | inversa di `Concept.custodian` |

### Capability — capacità

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `name` | voce di `ExternalSystem.capabilities` | 1 | testo | |
| `inputs` | dopo `Grammar.with` | 0..* | testo | |
| `outcomes` | clausola | 0..* | testo | |

Il sistema concreto che offre le capacità lo dice il profilo (`Collegamenti:`).

## 8. Verifica

### Example — esempio

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `name` | titolo `###` nella sezione degli esempi | 1 | testo | unico nel modulo (ERR16) |
| `givenFrom` | `sameAs`, in `given` | 0..1 | → Example | dello stesso modulo; lo stato si eredita (ERR16) |
| `given` | clausola | 0..* | testo | mondo chiuso |
| `when` | clausola | 0..1 | testo | `esegue <Azione> con …` |
| `then` | clausola | 0..* | testo | anche `rifiutata con "…"`; assente con una tabella di casi |
| `table` | tabella Markdown | 0..1 | tabella | di calcolo (senza `Quando:`); di risultato (dopo `Allora:`: l'elenco atteso); o di casi: segnaposto `<Colonna>` in `Dato:`/`Quando:` e colonna `Allora` (ERR15) |

| Valore | Note |
|---|---|
| `sameAs` | `givenFrom` |
| `andAlso` | dopo `come in "<nome>"` |
| `executes` | in `Quando:` |
| `rejected` | in `Allora:`, seguito da `with` e dal messaggio |
| `returned` | in `Allora:`, seguito da ciò che l'azione restituisce (ERR19 se non restituisce niente) |
| `nothingSent` | in `Allora:`: nessun messaggio parte |

Le etichette tra virgolette (`un Socio "Mario Rossi"`) si confrontano con
`Concept.identifiedBy`.

## 9. Aspetto (layout)

Fuori dal programma, nel progetto: `layouts/<nome>/`.

### Layout

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `name` | intestazione | 1 | testo | il nome della cartella è in inglese |
| `program` | clausola | 1 | → Program, con versione | |
| `intent` | clausola | 0..1 | testo | |
| `devices` | clausola | 0..* | testo | |
| `style` | clausola | 1 | → Style | file `style.concept.md` |
| `windows` | clausola | 1..* | → Window | file `windows.concept.md` |
| `materials` | clausola | 0..* | → Material | |

### Window — finestra

Un tipo di finestra: dà l'impronta a tutte le schermate simili.

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `appliesTo` | clausola | 1..* | → Screen, o un criterio | vale la Window più specifica |
| `arrangement` | clausola | 1..* | → Region | |

| Valore | Note |
|---|---|
| `allScreens` | criterio di `appliesTo` |
| `screensWithAbout` | criterio di `appliesTo`, seguito dall'etichetta di `Screen.about` |

Vincoli: ogni schermata ricade in almeno una Window di ogni layout (WRN09); una Window non
aggiunge contenuto alle schermate.

### Region — regione della disposizione

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `kind` | parola | 1 | scelta | |
| `proportion` | parola | 0..1 | scelta | |
| `content` | voci annidate | 1..* | testo | con presentazione, ordine, importanza |
| `adaptation` | parola | 0..* | testo | |

| Valore | Note |
|---|---|
| `header` | `kind` |
| `mainArea` | `kind` |
| `sideColumn` | `kind` |
| `footer` | `kind` |
| `toolbar` | `kind` |
| `navigationBar` | `kind` |
| `half` | `proportion` |
| `oneThird` | `proportion` |
| `twoThirds` | `proportion` |
| `oneQuarter` | `proportion` |
| `fullWidth` | `proportion` |
| `narrowScreens` | `adaptation`, seguito dalle voci |
| `wideScreens` | `adaptation`, seguito dalle voci |

### Style — stile

| Proprietà | Nel testo | Card. | Tipo | Note |
|---|---|---|---|---|
| `colors` | clausola | 0..* | testo | ruolo: valore |
| `fonts` | clausola | 0..* | testo | |
| `shapes` | clausola | 0..1 | testo | |
| `density` | clausola | 0..1 | testo | |
| `icons` | clausola | 0..1 | testo | |
| `tone` | clausola | 0..1 | testo | |
| `accessibility` | clausola | 0..1 | testo | |

### Material — materiale

Un file in `materials/` (mockup, immagine, video) con una riga di descrizione. Di
riferimento, mai normativo.

## 10. Contesto e release

### Profile — profilo di realizzazione

Fuori dal programma: `profiles/<nome>.profile.concept.md`.

| Proprietà | Nel testo | Card. | Tipo |
|---|---|---|---|
| `program` | clausola | 1 | → Program, con versione |
| `users` | clausola | 0..* | testo |
| `data` | clausola | 0..1 | testo |
| `runsOn` | clausola | 0..1 | testo |
| `devices` | clausola | 0..* | testo |
| `availability` | clausola | 0..1 | testo |
| `responseTimes` | clausola | 0..1 | testo |
| `constraints` | clausola | 0..* | testo |
| `imposedTechnologies` | clausola | 0..* | testo |
| `bindings` | clausola | 0..* | → ExternalSystem: sistema concreto |
| `norms` | clausola | 0..* | testo |
| `priorities` | clausola | 0..1 | testo |
| `maintenanceTeam` | clausola | 0..1 | testo |

Nel profilo le stime ("circa") sono ammesse.

### Release

Un progetto a sé, `<nome>-<specifica>/`, con la cartella `.concept/`.

| Proprietà | Dove | Card. | Tipo | Note |
|---|---|---|---|---|
| `project` | `.concept/` | 1 | → Project | |
| `programVersion` | `.concept/` | 1 | testo | |
| `profile` | `.concept/` | 1 | → Profile, con versione | |
| `layout` | `.concept/` | 1 | → Layout, con versione | |
| `decisions` | `.concept/` | 0..* | → Decision | scelte architetturali e verticali |
| `componentMapping` | `.concept/` | 0..* | Window, Region → componente | l'unico posto delle librerie grafiche |
| `localDetails` | `.concept/` | 0..* | testo | dettagli grafici non promossi nel layout |
| `appearanceApproval` | `.concept/` | 0..1 | chi, quando, su quale versione | livello E4 |

### Decision — decisione della release

Una scelta tecnologica con la sua motivazione (in stile ADR), ricondotta a un punto del
profilo o del layout. Forma da definire.

## 11. Diagnostica

### Diagnostic — parole della diagnostica

Le parole di una lingua che il controllo deterministico cerca nel testo del programma (03
§12). Non sono parole chiave: non si scrivono, si evitano o si riconoscono.

| Valore | Note |
|---|---|
| `pronoun` | ERR01, solo i pronomi che non possono essere articoli |
| `vagueWord` | ERR07 |
| `rangeStart` | ERR03: `tra X e Y` |
| `rangeJoin` | ERR03 |
| `rangeBound` | ERR03 |
| `ruleVerb` | WRN06, in una descrizione |
| `dayUnit` | ERR12, convenzione `calendar` |
| `amountWord` | ERR12, convenzioni `currency` e `amountRounding` |

## 12. Grammatica

### Grammar — parole di raccordo

Le parole della lingua che le forme delle frasi usano attorno ai termini. Il parser le legge
da qui: nessuna è scritta nel codice degli strumenti.

Il lessico dice anche come la lingua si scrive (`writing`): `capitals`, che cosa vuol dire una maiuscola (`terms`: è un
termine; `nouns`: è un sostantivo, forse un termine; `none`: non ci sono maiuscole), e `spaces`, se gli spazi separano
le parole. Senza spazi vale anche la punteggiatura a larghezza intera.

I puntini in una parola dicono dove sta ciò che regge: `wird … erstellt` lo racchiude, `… ausführt` lo segue. In
`ofArticle` dicono che il proprietario precede il dato: `… 的`, come in `工具的名称`.

Nelle lingue con il verbo in fondo quasi tutte le forme seguono ciò che reggono: `貸出を作成する` (`… を作成する`),
`道具の状態を貸出中にする` (`を … にする`). Fra più effetti in una frase conta quello che la chiude. La copula racchiude
ciò che si dice del soggetto (`は … である`), e la condizione sta prima del termine: `貸出は、返却日が空のとき有効である`. Senza
articoli, una frase così definisce una condizione se il soggetto è un concetto; altrimenti dà il valore di un dato.

Nelle parole della diagnostica, `!` davanti a una parola più lunga dice che lì dentro quella cercata non conta: `他` è un
pronome, `!其他` no.

| Valore | Note |
|---|---|
| `indefiniteArticle` | cardinalità 1 negli attributi |
| `definiteArticle` | |
| `of` | introduce la capacità in un effetto `Request`: `di <capacità>`, senza articolo |
| `ofArticle` | |
| `toArticle` | |
| `and` | coordinazione di nomi |
| `with` | |
| `every` | anche le pianificazioni (`Ogni giorno …`) |
| `new` | |
| `as` | `Per ognuno: come <Interrogazione>` |
| `yes` | valore sì/no |
| `has` | possesso: `un Socio ha un Prestito` |
| `in` | lega due concetti: `una Fermata in un Viaggio`; con l'articolo, se la lingua li fonde |
| `same` | `la stessa Corsa` |
| `given` | il valore dato dall'attore, non quello conservato: `il Luogo indicato`, `the given Place` |
| `join` | fra dati dello stesso proprietario: `il Nome e il Cognome del Socio`, `dall'Inizio alla Fine` |
| `aside` | parole che possono stare fra un concetto e la sua condizione: `il Prestito non è ancora scaduto` |
| `period` | periodo fra due momenti o date, fine esclusa (03 §2.4) |
| `overlaps` | confronto fra periodi |
| `contains` | confronto fra periodi |
| `within` | un momento dentro un periodo |
| `inflectionEnding` | lettere, oppure sostituzioni (`ies>y`: vale la più lunga); si tolgono dalla fine di una parola per confrontarla: `Socio` e `Soci`, `Copia` e `Copie` hanno la stessa chiave |
| `stemDrop` | dopo, se la parola finisce così, si toglie l'ultima lettera: `Banca` e `Banche` |
| `pluralEnding` | plurali regolari (singolare>plurale): due nomi con la stessa chiave sono lo stesso termine solo se ogni parola è uguale, è il plurale regolare dell'altra o è un plurale dichiarato; altrimenti è ERR18 (`Saluta` e `Saluto`) |
| `adjectiveEnding` | dove i sostantivi sono maiuscoli, la declinazione delle parole minuscole (base>forma): `aktiv` e `aktiven`; dove non ci sono maiuscole vale per ogni parola: `有効` e `有効な`; altrove è vuoto |

## 13. Da definire

- `Parameter` (parametro modificabile, dubbio B14) e i dati iniziali.
- La serializzazione dell'ontologia e della forma canonica (dubbio H3): le tabelle di questo
  file sono già leggibili da uno strumento, ma uno schema formale (JSON Schema o simile)
  andrà derivato da qui.
