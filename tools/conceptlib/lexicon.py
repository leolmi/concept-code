"""Lessico: il ponte tra le parole di una lingua e gli identificatori dell'ontologia.

Ogni lingua è un file solo, `tools/lexicon/<codice>.json`, scritto a mano:
- `language`: il nome della lingua, come si scrive in `Lingua:`;
- `writing`: come si scrive. `capitals` dice che cosa vuol dire una maiuscola: `terms` (è un termine), `nouns` (è un
  sostantivo, come in tedesco: può essere un termine) o `none` (non ce ne sono); `spaces`, se gli spazi separano le parole;
- `declarations`: la parola che dichiara ogni classe (`# Azione: …`);
- `names`: il nome di ogni classe dentro una frase;
- `labels`: le etichette delle clausole (`Chi:`), delle sezioni (`## Esempi`) e quelle con una parte
  variabile (`Per ogni …:`);
- `words`: le parole degli insiemi chiusi, le forme delle frasi (`Effect`, `Rule`…), le parole di
  raccordo e le flessioni (`Grammar`), quelle della diagnostica (`Diagnostic`). I puntini dicono dove sta ciò che
  una parola regge, se non dopo: in mezzo (`wird … erstellt`) o prima (`… ausführt`, `… 的`, `… を作成する`). Nella diagnostica `!`
  premette una parola più lunga in cui quella cercata non conta (`!其他`, dove `他` non è un pronome);
- `messages`: ciò che gli strumenti dicono a chi scrive in quella lingua (`why`: il motivo di ogni segnalazione, al
  massimo `SHORT` caratteri, e che cosa fare; `check`; `map`, `page` e `live` per Atlas), con i segnaposto `{nome}`;
- `forms`: come si scrivono le frasi, per chi legge: gli strumenti non le usano.

L'ontologia (`docs/07-ontology.md`) dice quali identificatori esistono e non contiene parole di nessuna
lingua; `problems()` controlla che ogni lingua li copra tutti e non ne inventi, e che abbia gli stessi messaggi
dell'italiano, con gli stessi segnaposto. Per aggiungere una
lingua basta aggiungere il suo file.
"""
import functools
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
REPO = os.path.dirname(TOOLS)
ONTOLOGY = os.path.join(REPO, 'docs', '07-ontology.md')
LEXICON_DIR = os.path.join(TOOLS, 'lexicon')

SHORT = 60  # il motivo di una segnalazione si legge accanto a lei
MODEL = 'it'  # la lingua che dice quali messaggi servono
CAPITALS = ('terms', 'nouns', 'none')
UNNAMED = {'GuaranteeBlock'}  # si dichiarano senza un nome: `# Garanzie`


def read_text(path):
    # `utf-8-sig`: i file salvati con BOM (editor e PowerShell su Windows) si leggono uguali.
    with open(path, encoding='utf-8-sig') as f:
        return f.read()


def write_text(path, text):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


TICK = re.compile(r'`([^`]+)`')
CLASS_HEAD = re.compile(r'^### (\w+)(?: — (.*))?$')


def pattern_regex(label):
    """`Se <esito>:` -> regex che riconosce l'etichetta e cattura la parte variabile."""
    out, i = '^', 0
    for m in re.finditer(r'<[^>]+>|…', label):
        out += re.escape(label[i:m.start()]) + '(.+?)'
        i = m.end()
    return out + re.escape(label[i:]) + '$'


def label_kind(label):
    """La specie di un'etichetta, con i nomi che usa la colonna "Nel testo" dell'ontologia."""
    if label.startswith('## '):
        return 'sezione'
    return 'etichetta variabile' if re.search(r'<[^>]+>|…', label) else 'clausola'


def path_for(code):
    return os.path.join(LEXICON_DIR, code + '.json')


def source(code):
    """Il file di una lingua, com'è scritto."""
    return json.loads(read_text(path_for(code)))


def _languages():
    codes = sorted(f[:-5] for f in os.listdir(LEXICON_DIR) if f.endswith('.json'))
    return {source(c)['language']: c for c in codes}


# Nome della lingua come si scrive in `Lingua:` -> codice del suo file.
LANGUAGES = _languages()


def expand(src):
    """Il file di una lingua nella forma che usano parser e controllo: dalla parola all'identificatore."""
    classes = {}
    for cls, labels in src['labels'].items():
        entry = classes.setdefault(cls, {'clauses': [], 'subsections': [], 'patterns': []})
        for prop, label in labels.items():
            item, kind = {'label': label, 'property': prop}, label_kind(label)
            if kind == 'etichetta variabile':
                item['regex'] = pattern_regex(label)
            entry[{'clausola': 'clauses', 'sezione': 'subsections'}.get(kind, 'patterns')].append(item)
    return {'language': src['language'], 'writing': src['writing'],
            'declarations': {w: {'class': c, 'named': c not in UNNAMED} for c, w in src['declarations'].items()},
            'names': src['names'], 'classes': classes, 'values': src['words'], 'messages': src['messages']}


@functools.lru_cache(maxsize=None)
def _load(code):
    return expand(source(code))


def load(language='italiano'):
    code = LANGUAGES.get(language.strip().lower())
    if not code:
        raise ValueError('lingua senza lessico: %s (ci sono: %s)' % (language, ', '.join(LANGUAGES)))
    return _load(code)


def say(lex, part, key, **values):
    """Un messaggio nella lingua del lessico, con i segnaposto riempiti."""
    text = lex['messages'][part][key]
    return text.format(**values) if values else text


# ---------------------------------------------------------------- lingue e ontologia


def _messages(x, path='messages'):
    """Ogni messaggio con i suoi segnaposto: `messages.check.vague` -> {'word'}."""
    if isinstance(x, str):
        return {path: set(re.findall(r'\{(\w+)\}', x))}
    out = {}
    for k, v in x.items() if isinstance(x, dict) else enumerate(x):
        out.update(_messages(v, '%s.%s' % (path, k)))
    return out


def ontology(path=ONTOLOGY):
    """Gli identificatori che una lingua deve coprire: dichiarazioni, etichette (con la specie), parole."""
    out = {'declarations': set(), 'labels': {}, 'words': {}}
    current, header = None, None
    for line in read_text(path).split('\n'):
        m = CLASS_HEAD.match(line)
        if m or line.startswith('## '):
            current, header = m.group(1) if m else None, None
            continue
        if not line.startswith('|'):
            header = None
            continue
        cells = [c.strip() for c in line.strip()[1:-1].split('|')]
        if header is None:
            header = cells
            continue
        ident = TICK.findall(cells[0])
        if not ident:
            continue
        if header[0] == 'Classe che si dichiara':
            out['declarations'].add(ident[0])
        elif header[0] == 'Valore':
            out['words'].setdefault(current, set()).add(ident[0])
        elif header[0] == 'Proprietà' and 'Nel testo' in header:
            kind = cells[header.index('Nel testo')]
            if kind in ('clausola', 'sezione', 'etichetta variabile'):
                out['labels'].setdefault(current, {})[ident[0]] = kind
    return out


def problems(code, path=ONTOLOGY):
    """Che cosa manca, avanza o si confonde nel file di una lingua, rispetto all'ontologia."""
    src, onto, out = source(code), ontology(path), []

    def same(where, have, want):
        out.extend('%s: manca `%s`' % (where, x) for x in sorted(set(want) - set(have)))
        out.extend('%s: `%s` non è nell\'ontologia' % (where, x) for x in sorted(set(have) - set(want)))
    writing = src.get('writing', {})
    if set(writing) != {'capitals', 'spaces'} or writing['capitals'] not in CAPITALS or not isinstance(writing['spaces'], bool):
        out.append('writing: servono `capitals` (%s) e `spaces` (true o false)' % ', '.join(CAPITALS))
    same('declarations', src['declarations'], onto['declarations'])
    out += ['names: manca `%s`' % c for c in sorted(onto['declarations'] - set(src['names']))]
    for part in ('labels', 'words'):
        same(part, src[part], onto[part])
        for cls in sorted(set(src[part]) & set(onto[part])):
            same('%s.%s' % (part, cls), src[part][cls], onto[part][cls])
    for cls, labels in src['labels'].items():
        said = {}
        for prop, label in labels.items():
            want = onto['labels'].get(cls, {}).get(prop)
            if want and label_kind(label) != want:
                out.append('labels.%s.%s: `%s` non è una %s' % (cls, prop, label, want))
            if label in said:
                out.append('labels.%s: `%s` vale sia per `%s` sia per `%s`' % (cls, label, said[label], prop))
            said[label] = prop
    if len(set(src['declarations'].values())) < len(src['declarations']):
        out.append('declarations: la stessa parola dichiara due classi')
    have, want = _messages(src['messages']), _messages(source(MODEL)['messages'])
    out += ['manca `%s`' % k for k in sorted(set(want) - set(have))] + ['`%s` non serve' % k for k in sorted(set(have) - set(want))]
    out += ['%s: i segnaposto sono %s' % (k, ', '.join(sorted(want[k])) or 'nessuno') for k in sorted(set(have) & set(want))
            if have[k] != want[k]]
    out += ['messages.why.%s: più di %d caratteri' % (k, SHORT) for k, v in src['messages']['why'].items() if len(v[0]) > SHORT]
    return out
