"""Livello semantico deterministico: dal risultato strutturale al modello dell'ontologia.

Ricava, senza interpretare le condizioni:
- i termini definiti (nomi delle dichiarazioni, attributi, capacità, condizioni nominate,
  alias e plurali dichiarati) e i riferimenti ai termini nel testo;
- gli attributi (tipo, cardinalità, facoltativo, unico, assegnato dal sistema, formato);
- il tipo di ogni regola e di ogni effetto dalla forma della frase, i messaggi di rifiuto;
- gli esempi (stato, azione eseguita, esito, tabella di casi, riuso dello stato);
- le voci di `Permette:` delle schermate, con le conferme;
- le informazioni del programma (`concept.md`).

Ciò che resta da interpretare (le condizioni, le espressioni) rimane testo: lo tradurrà in
forma canonica l'interpretazione assistita, in `concept.lock`.
"""
import os
import re

from . import lexicon as lexmod
from . import structure
from .lexicon import read_text

QUOTED = re.compile(r'"(?:[^"\\]|\\.)*"|«[^»]*»')
# Le parole di un testo. Dove non ci sono spazi, ogni carattere è una parola; restano intere le sequenze in lettere
# latine e in katakana, che si leggono come una parola sola.
WORD = re.compile(r'[^\W_]+')
SIGN = re.compile(r'[0-9A-Za-zÀ-ÖØ-öø-ÿ]+|[ァ-ヺー]+|[^\W_]')
# Clausole che non si controllano per i termini non definiti: impostazioni, o definizioni di termini.
TERM_RANK = ['Concept', 'Value', 'Actor', 'Action', 'Query', 'Procedure', 'Reaction', 'Message', 'ExternalSystem',
             'Capability', 'ExposedService', 'Screen', 'Path', 'Attribute', 'NamedCondition', 'Input', 'LocalName',
             'Module', 'Program', 'Layout', 'Window', 'Style', 'Profile']
# Organizzano la lettura (03 §11.4): nessun valore sul comportamento, e il nome è un titolo, non un termine.
READING = {'Feature', 'Task'}
# Le loro clausole che citano dichiarazioni per nome, con la classe citata.
CITES = {'queries': 'Query', 'actions': 'Action', 'reactions': 'Reaction', 'services': 'ExposedService'}
# Nomi propri: si citano solo come sono dichiarati, mai al plurale (l'Azione Saluta non è "Saluti").
PROPER_NAMES = {'Program', 'Module', 'Action', 'Query', 'Procedure', 'Reaction', 'Message', 'ExternalSystem',
                'ExposedService', 'Screen', 'Path', 'Layout', 'Window', 'Style', 'Profile'}
NOT_NORMATIVE = {'version', 'languageVersion', 'language', 'conventions', 'knownLayouts', 'knownProfiles', 'modules',
                 'capabilities'}
_CTX = {'examples': set(), 'intent': set(), 'values': {}, 'kinds': {}}


# Le forme delle frasi si compilano dal lessico: qui non c'è
# nessuna parola della lingua del programma, solo la struttura delle forme.
F = {'capitals': 'terms', 'spaces': True}
NL = r"(?![\wÀ-ÿ])"   # fine di parola
BL = r"(?<![\wÀ-ÿ])"  # inizio di parola
# Senza spazi, una parola può cominciare e finire ovunque, tranne che dentro una sequenza latina o in katakana.
EDGE = ''.join('(?:(?<![%s])|(?![%s]))' % (x, x) for x in ('0-9A-Za-zÀ-ÖØ-öø-ÿ', 'ァ-ヺー'))
UPPER, LOWER, LETTER = '[A-ZÀ-Ý]', '[a-zà-ÿ]', r'[^\W\d_]'
STR = r'"(?:[^"\\]|\\.)*"'
# Ciò che sta fra le due parti di una forma spezzata (`wird … erstellt`): mai dentro un testo tra virgolette.
GAP = r'(?:"(?:[^"\\]|\\.)*"|[^";])*?'
# In tedesco `E-Mail-Adresse` è un nome solo, e non parla del termine `E-Mail`.
APART = (r'(?<!\w-)', r'(?!-\w)')
PLACEHOLDER = re.compile(r'\{([^{}]+)\}')
CARDS = {'atMostOne': '0..1', 'oneOrMore': '1..*', 'zeroOrMore': '0..*', 'twoOrMore': '2..*'}
QUALIFIERS = ['optional', 'unique', 'assignedBySystem', 'format', 'partOf', 'aliases', 'plural']


def adapt(pattern):
    """Una regex scritta per una lingua con spazi e maiuscole, adattata alla lingua in uso (`writing` nel lessico)."""
    if not F['spaces']:
        pattern = pattern.replace(LOWER + '+', LETTER + '{1,2}').replace(NL, EDGE).replace(BL, EDGE).replace(r'\b', EDGE)
        pattern = re.sub(r'\\s(?!\*)\+?', lambda _: r'\s*', pattern)
    if F['capitals'] == 'none':
        pattern = pattern.replace(UPPER, LETTER).replace(LOWER, LETTER)
    return pattern


def _re(pattern, flags=0):
    return re.compile(adapt(pattern), flags)


def tokens(text):
    return F['word'].findall(text)


def apart(word, longer):
    """Dove gli spazi non separano le parole: la condizione, all'inizio di `word`, che lì non ci sia una delle parole più
    lunghe che la contengono (`工具` dentro `工具架`)."""
    out = ''
    for x in sorted(longer) if not F['spaces'] else ():
        for k in range(len(x) - len(word) + 1) if x != word else ():
            if x.startswith(word, k):
                out += '(?!%s%s)' % ('(?<=%s)' % re.escape(x[:k]) if k else '', re.escape(x[k:]))
    return out


def know(m):
    """I nomi del programma, stati compresi: dove non ci sono spazi, dicono dove finisce una parola."""
    F['known'] = {t['text'] for t in m['terms']} | {s for e in m['elements'] for s in e.get('states', [])}
    F['things'] = {e['name'] for e in m['elements'] if e.get('class') in ('Concept', 'Value') and e.get('name')}
    F['loose'], F['stems'], names = {}, {}, {t['text'] for t in m['terms']}
    # Uno stato che contiene un termine non parla di lui: `貸出` in `貸出中`.
    states = [] if F['spaces'] else sorted((x for x in F['known'] - names if any(n in x for n in names)), key=lambda x: (-len(x), x))
    F['states'] = re.compile('|'.join(map(re.escape, states))) if states else None


def named(name):
    """Regex di un nome così com'è scritto, non dentro una parola più lunga."""
    return adapt(BL) + apart(name, F['known']) + re.escape(name) + adapt(NL)


def head_of(text, hits):
    """Fra i nomi trovati, in ordine, `(inizio, fine, …)`: quello di cui si parla. È il primo (`the Loan of the
    Neighbor`); dove il proprietario precede, l'ultimo della sua catena (`邻居的借用记录`)."""
    k = 0
    while F['owned'] and k + 1 < len(hits) and F['owned'].fullmatch(text[hits[k][1]:hits[k + 1][0]]):
        k += 1
    return hits[k] if hits else None


def is_name(text):
    """Il testo comincia come un nome: con la maiuscola, dove le maiuscole ci sono."""
    return bool(text) and (F['capitals'] == 'none' or text[0].isupper())


def words(cls, ident):
    return _CTX['values'].get(cls, {}).get(ident, [])


def alt(ws):
    """Alternativa fra parole, senza distinguere maiuscole; dopo un apostrofo non serve lo spazio.

    Una forma può essere spezzata (`darf … nicht`). Quelle che seguono ciò che reggono (`… ausführt`) non stanno
    qui: le dà `after`."""
    parts = [(GAP + BL).join(re.escape(x) + ('' if x.endswith("'") else NL) for x in re.split(r'\s*…\s*', w))
             for w in sorted(set(ws), key=len, reverse=True) if not w.startswith('…')]
    return adapt('(?i:%s)' % '|'.join(parts)) if parts else '(?!)'


def after(ws):
    """Alternativa fra le parole che seguono ciò che reggono: `… ausführt`, il verbo in fondo alla frase."""
    return alt([w.lstrip('… ') for w in ws if w.startswith('…')])


def link(ws):
    """Alternativa fra le parole che cominciano le forme: di `は … である` il solo `は`."""
    return alt([w.partition('…')[0].strip() for w in ws if not w.startswith('…')])


def coordinated():
    """La parola che unisce due nomi, ma non dentro un nome del programma (`と` in `まとめ`)."""
    if F['spaces']:
        return F['and']
    return '(?:%s)' % '|'.join(apart(w, F['known']) + re.escape(w) for w in sorted(words('Grammar', 'and'), key=len, reverse=True))


def _split_forms(ws, whole=False):
    """Le forme di una lista, una regex l'una: in quelle spezzate il gruppo 1 è ciò che sta in mezzo
    (con `whole`, anche gli spazi attorno)."""
    out = []
    for w in ws:
        a, gap, b = (x.strip() for x in w.partition('…'))
        if a and gap and b:
            out.append(_re(r'%s\s*(%s)\s*%s' % (alt([a]), GAP, BL + alt([b]))) if not F['spaces'] and not whole else
                       _re('%s(%s)%s' % (alt([a]), GAP, BL + alt([b]))))
    return out


def _pattern(w):
    """`da <N> a <M>` -> regex con un gruppo numerico per ogni segnaposto."""
    out, i = '', 0
    for m in re.finditer(r'<[^>]+>', w):
        out += re.escape(w[i:m.start()]) + r'(\d+)'
        i = m.end()
    return '(?i:' + out + re.escape(w[i:]) + ')'


def _label(lex, cls, prop):
    for c in lex['classes'].get(cls, {}).get('clauses', []):
        if c['property'] == prop:
            return c['label']
    return None


def use_lexicon(lex):
    """Prepara il parser per la lingua del lessico."""
    writing = lex.get('writing', {})
    F['capitals'], F['spaces'] = writing.get('capitals', 'terms'), writing.get('spaces', True)
    F['word'] = WORD if F['spaces'] else SIGN
    _CTX['examples'] = structure.examples_titles(lex)
    _CTX['values'] = lex.get('values', {})
    # Le parole che dichiarano un tipo (`Schermata`, `Servizio esposto`): premesse a un nome dicono quale si intende.
    _CTX['kinds'] = {tuple(w.lower() for w in tokens(k)): v['class']
                     for k, v in lex.get('declarations', {}).items() if v['named']}
    _CTX['intent'] = {s['label'][3:] for s in lex['classes'].get('Program', {}).get('subsections', [])
                      if s['property'] == 'intent'}
    g = lambda i: alt(words('Grammar', i))  # noqa: E731
    F.update({k: g(v) for k, v in (('indef', 'indefiniteArticle'), ('def', 'definiteArticle'), ('of', 'of'),
                                   ('ofArt', 'ofArticle'), ('to', 'toArticle'), ('and', 'and'), ('with', 'with'),
                                   ('every', 'every'), ('new', 'new'), ('as', 'as'), ('yes', 'yes'))})
    ends = words('Grammar', 'inflectionEnding')
    # `ies>y`: una desinenza da sostituire (vale la più lunga); le altre sono lettere da togliere.
    F['swaps'] = sorted((tuple(x.split('>', 1)) for x in ends if '>' in x), key=lambda p: -len(p[0]))
    F['endings'] = ''.join(x for x in ends if '>' not in x)
    F['loose'], F['stems'], F['known'] = {}, {}, set()  # termine -> regex, per `loose`; i nomi del programma, da `know`
    F['things'], F['states'] = set(), None  # i concetti e i valori; gli stati che contengono un termine
    F['stemDrop'] = tuple(words('Grammar', 'stemDrop'))
    F['plurals'] = [tuple(p.split('>', 1)) for p in words('Grammar', 'pluralEnding')]
    F['adjectives'] = [tuple(p.split('>', 1)) for p in words('Grammar', 'adjectiveEnding')]
    F['card'] = {w.lower(): ident for ident in CARDS for w in words('Attribute', ident)}
    F['range'] = [_pattern(w) for w in words('Attribute', 'range')]
    F['article'] = _re(r'^(?:(?P<card>%s)\s*|(?P<range>%s)\s*|(?P<one>%s)\s*)' % (
        alt(F['card']), '|'.join(F['range']) or '(?!)', F['indef']))
    F['quals'] = [(q, _re(r'%s|^.+?\s*%s' % (alt(words('Attribute', q)), after(words('Attribute', q))))) for q in QUALIFIERS]
    F['uniqueIn'] = _split_forms(words('Attribute', 'unique')) + [_re(r'^(.+?)\s*' + after(words('Attribute', 'unique')))]
    F['plural'] = _re(alt(words('Attribute', 'plural')) + r'\s*([^,)]+)')
    F['inputAlias'] = _re(BL + alt(words('Input', 'alias')) + r'\s+([A-ZÀ-Ý][^,.;]*)')
    F['rejection'] = _re(r',?\s*%s\s*(%s)\.?\s*$' % (alt(words('Precondition', 'otherwise')), STR), re.S)
    r = lambda i: alt(words('Rule', i))  # noqa: E731
    F['copula'] = r('copula')
    F['link'] = link(words('Rule', 'copula'))
    F['expectation'] = _re(r'^%s|%s\.?$' % (r('expectation'), after(words('Rule', 'expectation'))))
    F['constraint'] = _re(BL + r('constraint'))
    F['change'] = _re(BL + r('change'))
    F['named'] = _re(r'^%s\s*(?P<subject>.+?)\s+%s\s+(?P<term>.+?),?\s+%s\s+(?P<cond>.+)$' % (
        F['indef'], F['copula'], r('when')), re.S)
    F['derived'] = _re(r'^%s\s*(.+?)\s+%s\s*(?:(?:%s|%s|%s)\s*)*[A-ZÀ-Ý]\S*\s+%s' % (
        F['def'], F['ofArt'], F['indef'], F['every'], F['new'], F['copula']))
    # `借用记录的到期日期`: la parola che lega i due segue il proprietario, e il dato viene dopo.
    F['ofAfter'], F['owned'] = after(words('Grammar', 'ofArticle')), None
    if any(w.startswith('…') for w in words('Grammar', 'ofArticle')):
        F['owned'] = _re(r'(?:\s*"[^"]*")?\s*%s\s*(?:(?!%s)\w){0,6}\s*' % (F['ofAfter'], g('join')))
        F['derived'] = _re(r'^(?:%s\s*)?(?:%s\s*)?[^,;:"]+%s\s*([^,;:"]+?)\s*%s' % (F['def'], F['indef'], F['ofAfter'], F['link']))
        F['named'] = _re(r'^%s\s*(?P<subject>.+?)\s*%s\s*(?P<term>.+?)(?:%s)?,?\s*%s\s*(?P<cond>.+)$' % (
            F['indef'], F['copula'], F['ofAfter'], r('when')), re.S)
    if _held('Rule', 'when'):
        # `貸出は、返却日が空のとき有効である`: la condizione sta prima del termine, e la copula in fondo.
        F['named'] = _re(r'^(?:%s\s*)?(?P<subject>.+?)\s*%s\s*,?\s*(?P<cond>.+)%s\s*,?\s*(?P<term>[^,;:]+?)\s*%s\.?$' % (
            F['indef'], F['link'], after(words('Rule', 'when')),
            alt([w.partition('…')[2].strip() or w for w in words('Rule', 'copula')])), re.S)
    F['effects'] = [(ident[0].upper() + ident[1:], alt([w for w in ws if '…' not in w]), _split_forms(ws))
                    for ident, ws in _CTX['values'].get('Effect', {}).items()]
    # Le lingue con il verbo in fondo: `… を作成する` regge ciò che precede, e conta il verbo che chiude la frase.
    F['last'] = [(ident[0].upper() + ident[1:], [_re(after(ws))] + _split_forms(ws, whole=True))
                 for ident, ws in _CTX['values'].get('Effect', {}).items()]
    if not any(_held('Effect', ident) for ident in _CTX['values'].get('Effect', {})):
        F['last'] = []
    F['withAfter'] = after(words('Grammar', 'with'))
    F['outcomes'] = re.escape(_label(lex, 'Capability', 'outcomes') or 'outcomes:')
    F['anyone'] = _re('^' + alt(words('Action', 'anyone')))
    F['let'] = _re(r'^%s\s+(?:%s\s*)?([A-ZÀ-Ý]\S*(?: [a-zà-ÿ]+ [A-ZÀ-Ý]\S*)*)' % (
        alt(words('Procedure', 'let')), F['def']))
    if not F['spaces']:
        # Il nome finisce dove comincia ciò che se ne dice.
        F['let'] = _re(r'^%s\s*(?:%s\s*)?(\S+?)(?=\s*(?:%s|[,.]|$))' % (alt(words('Procedure', 'let')), F['def'], F['copula']))
    if any('…' in w for w in words('Procedure', 'let')):
        F['let'] = _re(r'^(?:%s\s*)?([^\s,"]+?)\s*%s\.?$' % (F['def'], alt(words('Procedure', 'let'))))  # `日数を … とする`
    unit = alt(words('Reaction', 'scheduleUnit'))
    F['schedule'] = _re(r'^(?:%s\s+(?:%s|\d+)|\d+\s*%s\s*%s)' % (F['every'], unit, unit, after(words('Grammar', 'every'))))
    F['navigate'] = _re(r'^%s\s+(.+?)(?:[,;.]|$)' % alt([w for w in words('Screen', 'navigate') if '…' not in w]))
    if _held('Screen', 'navigate'):
        F['navigate'] = _re(r'^(.+?)\s*%s(?:[,;.]|$)' % after(words('Screen', 'navigate')))
    F['navigateSplit'] = [re.compile('^' + rx.pattern) for rx in _split_forms(words('Screen', 'navigate'))]
    c = lambda i: alt(words('Confirmation', i))  # noqa: E731
    F['confirm'] = _re(r'%s\s*(?P<text>%s)(?:,?\s*%s\s+(?P<cond>[^;]+))?' % (c('withConfirmation'), STR, c('if')))
    F['warnings'] = _re(c('withWarnings'))
    F['warning'] = _re(r'^(?P<text>%s),?\s*(?:%s\s+(?P<cond>.+))?$' % (STR, c('if')))
    F['choices'] = _re(r'%s\s*("[^"]*")\s+%s\s+("[^"]*")' % (c('withChoices'), F['and']))
    given = after(words('Confirmation', 'if'))
    if _held('Confirmation', 'withConfirmation'):
        F['confirm'] = _re(r'(?:(?P<cond>[^,;"]+?)\s*%s\s*,?\s*)?(?P<text>%s)\s*%s' % (given, STR, after(words('Confirmation', 'withConfirmation'))))
    if _held('Confirmation', 'if'):
        F['warning'] = _re(r'^(?P<text>%s),?\s*(?:(?P<cond>.+?)\s*%s)?\.?$' % (STR, given))
    if _held('Confirmation', 'withChoices'):
        F['choices'] = _re(r'("[^"]*")\s*%s\s*("[^"]*")\s*%s' % (F['and'], after(words('Confirmation', 'withChoices'))))
    e = lambda i: alt(words('Example', i))  # noqa: E731
    F['givenFrom'] = _re(r'^%s\s*"((?:[^"\\]|\\.)*)"(,\s*%s)?\.?$' % (e('sameAs'), e('andAlso')))
    F['executes'] = _re(r'%s%s\s+(.+?)(?:\s+%s|\.$|$)' % (BL, e('executes'), F['with']))
    F['executed'] = _re(BL + after(words('Example', 'executes')))
    F['rejected'] = _re(r'^%s(?:\s+%s\s*(%s))?\.?$' % (e('rejected'), F['with'], STR))
    F['returned'] = _re(r'^%s\s+(.+?)\.?$' % e('returned'))
    F['asQuery'] = _re(r'^%s\s+(.+?)\.?$' % F['as'])
    if _held('Example', 'sameAs'):
        F['givenFrom'] = _re(r'^"((?:[^"\\]|\\.)*)"\s*%s(,\s*%s)?\.?$' % (after(words('Example', 'sameAs')), e('andAlso')))
    if _held('Example', 'rejected'):
        F['rejected'] = _re(r'^(?:(%s)\s*%s|%s)\.?$' % (STR, after(words('Example', 'rejected')), e('rejected')))
    if _held('Example', 'returned'):
        F['returned'] = _re(r'^(.+?)\s*%s\.?$' % after(words('Example', 'returned')))
    if _held('Grammar', 'as'):
        F['asQuery'] = _re(r'^(.+?)\s*%s\.?$' % after(words('Grammar', 'as')))


def _held(cls, ident):
    """La lingua mette questa parola dopo ciò che regge: `… を返す`."""
    return any(w.startswith('…') for w in words(cls, ident))


def value_of(cls, text):
    """Identificatore della tabella Valore di `cls` la cui parola apre `text` (la più lunga), o None."""
    low = (text or '').strip().lower()
    best, size = None, 0
    for ident, words in _CTX['values'].get(cls, {}).items():
        for w in words:
            stem = re.split(r'<|…', w)[0].strip().lower()
            if stem and len(stem) > size and re.match(re.escape(stem) + r'(?![a-zà-ÿ])', low):
                best, size = ident, len(stem)
    return best
DECL_ORDER = ['Program', 'Module', 'Concept', 'Value', 'Actor', 'Action', 'Reaction', 'Procedure', 'Query',
              'Message', 'ExternalSystem', 'ExposedService', 'Screen', 'Path', 'Feature', 'Task',
              'GuaranteeBlock', 'Layout', 'Window', 'Style', 'Profile']


# ---------------------------------------------------------------- termini


def word_key(w):
    """Chiave di confronto di una parola: minuscola, senza le desinenze del lessico (Socio/Soci, Copia/Copie)."""
    k = w.lower()
    end = next((p for p in F['swaps'] if k.endswith(p[0])), None)
    if end:
        k = k[:-len(end[0])] + end[1]
    k = k.rstrip(F['endings'])
    if k.endswith(F['stemDrop']):
        k = k[:-1]
    return k or w.lower()


def term_key(text):
    return tuple(word_key(w) for w in tokens(text))


def _same_word(a, b):
    """Stessa parola, o l'una plurale regolare dell'altra (desinenze `pluralEnding` del lessico)."""
    a, b = a.lower(), b.lower()
    if a == b:
        return True
    for sing, plur in F['plurals']:
        for x, y in ((a, b), (b, a)):
            if x.endswith(sing) and x[:len(x) - len(sing)] + plur == y:
                return True
    return False


def same_name(a, b):
    """Due nomi sono lo stesso termine se ogni parola è uguale o è il plurale regolare dell'altra."""
    wa, wb = tokens(a), tokens(b)
    return len(wa) == len(wb) and all(_same_word(x, y) for x, y in zip(wa, wb))


def strip_literals(text):
    """Toglie testi tra virgolette, codice e segnaposto, che non contengono riferimenti."""
    text = QUOTED.sub(lambda m: ' ' * len(m.group(0)), text)
    text = re.sub(r'`[^`]*`', lambda m: ' ' * len(m.group(0)), text)
    return re.sub(r'<[^>]*>', lambda m: ' ' * len(m.group(0)), text)


def without_names(elements):
    """Funzione che copre con spazi i nomi propri preceduti dal loro tipo: in `the message Due date notice` non si
    parla di `Due date`. Senza il tipo non si sa (`Prestiti scaduti` è un'interrogazione, ma anche una condizione)."""
    kinds, names = {}, {}
    for ws, cls in _CTX['kinds'].items():
        kinds.setdefault(cls, []).append((r'\s+' if F['spaces'] else r'\s*').join(map(re.escape, ws)))
    for e in elements:
        if e['class'] in PROPER_NAMES and e['name'] and e['class'] in kinds:
            names.setdefault(e['class'], set()).add(e['name'])
    found = [r'(?i:%s)\s+(?:%s)' % ('|'.join(kinds[c]), '|'.join(map(re.escape, sorted(ns, key=lambda n: (-len(n), n)))))
             for c, ns in sorted(names.items())]
    whole = _re('%s(?:%s)%s' % (BL, '|'.join(found) or '(?!)', NL))
    return lambda text: whole.sub(lambda m: ' ' * len(m.group()), text)


class Terms:
    def __init__(self):
        self.defs = {}  # chiave -> {'text', 'definedBy': [...]}
        self.maxlen = 1

    def define(self, text, cls, owner, file, line, **extra):
        text = text.strip().rstrip('.').strip()
        key = term_key(text)
        if not key:
            return
        entry = self.defs.setdefault(key, {'text': text, 'definedBy': [], 'rank': 99})
        # Più definizioni con la stessa chiave (Sala, Sale): il testo è quello della più importante.
        rank = TERM_RANK.index(cls) if cls in TERM_RANK else len(TERM_RANK)
        if rank < entry['rank']:
            entry['text'], entry['rank'] = text, rank
        d = {'class': cls, 'owner': owner, 'file': file, 'line': line}
        d.update(extra)
        if d not in entry['definedBy']:
            entry['definedBy'].append(d)
            entry.setdefault('names', []).append((text, d))
        self.maxlen = max(self.maxlen, len(key))

    def clashes(self):
        """Nomi diversi con la stessa chiave che non sono l'uno il plurale dell'altro (Saluta, Saluto)."""
        for entry in self.defs.values():
            names, out = entry.get('names', []), []
            plurals = entry.get('plurals', set())
            for i, (a, da) in enumerate(names):
                for b, db in names[i + 1:]:
                    if same_name(a, b) or a in plurals or b in plurals:
                        continue
                    out.append({'names': [a, b], 'at': [{k: d[k] for k in ('class', 'file', 'line')} for d in (da, db)]})
            if out:
                entry['clashes'] = out

    def declared(self, name, cls):
        """(termine, nome dichiarato) della dichiarazione di classe `cls` con quel nome, o None."""
        entry = self.defs.get(term_key(name), {})
        written = ' '.join(name.split()).lower()
        return next(((entry['text'], own) for own, d in entry.get('names', [])
                     if d['class'] == cls and own.lower() == written), None)

    def alias(self, alias, of_text):
        key = term_key(of_text)
        if key == term_key(alias) and key in self.defs:
            # Plurale irregolare con la stessa chiave (Uovo, Uova): non è un nome in conflitto.
            self.defs[key].setdefault('plurals', set()).add(alias.strip())
        if key in self.defs:
            self.defs.setdefault(term_key(alias), {'text': alias, 'definedBy': [], 'rank': 99, 'aliasOf': self.defs[key]['text']})
            self.maxlen = max(self.maxlen, len(term_key(alias)))

    def visible(self, key, scope):
        """Un termine locale (ingresso, nome di un procedimento) vale solo nel suo elemento."""
        entry = self.defs.get(key)
        if not entry:
            return False
        if not entry['definedBy']:
            return True
        return any(d.get('scope') in (None, scope) for d in entry['definedBy'])

    @staticmethod
    def _written(entry, text):
        """La forma scritta, se esclude qualche definizione: un nome proprio dichiarato in un'altra forma."""
        text = ' '.join(text.split())
        for name, d in entry.get('names', []):
            if d['class'] in PROPER_NAMES and name.lower() != text.lower():
                return text
        return None

    def _qualified(self, text, toks, i):
        """`Schermata Allenamenti`: un tipo premesso al nome di una sua dichiarazione -> (chiave, classe, parole
        del tipo, parole del nome), o None. I nomi propri valgono solo nella forma dichiarata."""
        for n in range(min(max(map(len, _CTX['kinds']), default=0), len(toks) - i - 1), 0, -1):
            cls = _CTX['kinds'].get(tuple(t[0].lower() for t in toks[i:i + n]))
            if not cls or not is_name(toks[i + n][0]):
                continue
            for size in range(min(self.maxlen, len(toks) - i - n), 0, -1):
                last = toks[i + n + size - 1]
                if not re.fullmatch(r'[^.,;:()"]*', text[toks[i][1]:last[1]]):
                    continue
                key = tuple(word_key(t[0]) for t in toks[i + n:i + n + size])
                name = ' '.join(t[0] for t in toks[i + n:i + n + size]).lower()
                for own, d in self.defs.get(key, {}).get('names', []):
                    if d['class'] == cls and (cls not in PROPER_NAMES or
                                              ' '.join(tokens(own)).lower() == name):
                        return key, cls, n, size
        return None

    @staticmethod
    def _joined(text, toks):
        """Senza spazi le parole sono caratteri: quelli di un termine sono di seguito, senza segni in mezzo.
        Dove i sostantivi si compongono con il trattino, un termine non è parte di un altro nome (`APART`)."""
        if F['capitals'] == 'nouns' and not re.match(APART[1], text[toks[-1][1] + len(toks[-1][0]):]):
            return False
        if F['capitals'] == 'nouns' and re.search(r'\w-$', text[:toks[0][1]]):
            return False
        return F['spaces'] or not any(text[a + len(w):b].strip() for (w, a), (_, b) in zip(toks, toks[1:]))

    def find(self, text, scope=None, written=False):
        """-> (riferimenti, non risolti): [(termine, posizione)], [(parola, posizione)]. Con `written` ogni
        riferimento ha anche la forma scritta, quando conta per scegliere fra le definizioni (`_written`), e la
        classe, se il testo la dice (`la Schermata Allenamenti`)."""
        clean = strip_literals(text)
        if F['states']:
            clean = F['states'].sub(lambda m: ' ' * len(m.group()), clean)
        toks = [(m.group(0), m.start()) for m in F['word'].finditer(clean)]
        refs, unresolved = [], []
        i = 0
        while i < len(toks):
            w, pos = toks[i]
            if not is_name(w):
                i += 1
                continue
            hit, cls = None, None
            qualified = self._qualified(text, toks, i)
            if qualified:
                key, cls, skip, size = qualified
                hit = (key, size)
                i += skip
            for size in range(0 if hit else min(self.maxlen, len(toks) - i), 0, -1):
                key = tuple(word_key(t[0]) for t in toks[i:i + size])
                if self.visible(key, scope) and self._joined(clean, toks[i:i + size]) and not (
                        # `发送消息收据`: il tipo e il nome (`消息收据`) valgono più di `发送消息`, che li taglia.
                        not F['spaces'] and any(sum(q[2:]) > i + size - k for k in range(i + 1, i + size)
                                                for q in [self._qualified(text, toks, k)] if q)):
                    hit = (key, size)
                    break
            if hit:
                entry = self.defs[hit[0]]
                if written:
                    end = toks[i + hit[1] - 1][1] + len(toks[i + hit[1] - 1][0])
                    refs.append((entry.get('aliasOf') or entry['text'], pos, self._written(entry, clean[toks[i][1]:end]), cls))
                else:
                    refs.append((entry.get('aliasOf') or entry['text'], pos))
                i += hit[1]
                continue
            before = clean[:pos].rstrip()
            initial = not before or before[-1] in '.:;!?(' or before.endswith('- ')
            # Solo dove la maiuscola è riservata ai termini una parola maiuscola è di sicuro un termine.
            if F['capitals'] == 'terms' and not initial and not w.isdigit() and not (len(w) > 1 and w.isupper()):
                unresolved.append((w, pos))
            i += 1
        return refs, unresolved


# ---------------------------------------------------------------- testo delle clausole


def item_texts(items, depth=0):
    for it in items:
        yield it, depth
        yield from item_texts(it['children'], depth + 1)


def clause_value(block):
    """Valore di una clausola: testo in linea e voci, con le righe."""
    v = {'line': block['line']}
    if block['inline']:
        v['text'] = block['inline']
    if block['items']:
        v['items'] = [_item(it) for it in block['items']]
    if 'variable' in block:
        v['variable'] = block['variable']
    return v


def _item(it):
    d = {'line': it['line'], 'text': it['text']}
    if it['children']:
        d['items'] = [_item(c) for c in it['children']]
    return d


def entries(value):
    """Voci di una clausola: le voci dell'elenco, oppure il testo in linea come voce unica."""
    if not value:
        return []
    if 'items' in value:
        return value['items']
    if 'text' in value:
        return [{'line': value['line'], 'text': value['text']}]
    return []


def split_names(text):
    """`Nome e Cognome.` / `Informazione, Soggetto.` -> ['Nome', 'Cognome']."""
    text = text.strip().rstrip('.')
    parts = re.split(adapt(r',\s*|\s+%s\s+(?=[A-ZÀ-Ý])' % coordinated()), text)
    return [p.strip() for p in parts if p.strip()]


# ---------------------------------------------------------------- forme delle frasi


def rejection(text):
    m = F['rejection'].search(text)
    if not m:
        return text.strip(), None
    msg = m.group(1)[1:-1].replace('\\"', '"')
    return text[:m.start()].strip(), msg


def parse_attribute(text):
    a = {'text': text}
    body, msg = rejection(text)
    if msg is not None:
        a['rejectionMessage'] = msg
    rest = body.strip().rstrip('.')
    m = F['article'].match(rest)
    card = '1'
    if m:
        if m.group('card'):
            card = CARDS[F['card'][m.group('card').lower()]]
        elif m.group('range'):
            card = '%s..%s' % tuple(x for x in m.groups()[2:] if x)[:2]
        rest = rest[m.end():]
    # Nome: fino alla prima parentesi o virgola fuori parentesi.
    depth, cut = 0, len(rest)
    for k, ch in enumerate(rest):
        if ch == '(':
            if depth == 0 and k < cut:
                cut = k
                break
            depth += 1
        elif ch == ',' and depth == 0:
            cut = k
            break
    a['name'] = rest[:cut].strip()
    tail = rest[cut:].strip()
    tm = re.match(r'^\(((?:[^()]|\([^()]*\))*)\)', tail)
    if tm:
        a['type'] = tm.group(1).strip()
        vt = value_of('ValueType', a['type'])
        if vt:
            a['valueType'] = vt
        tail = tail[tm.end():]
    quals = [q.strip() for q in re.split(r',\s*(?![^()]*\))', tail) if q.strip()]
    for q in quals:
        kind, qm = next(((k, rx.match(q)) for k, rx in F['quals'] if rx.match(q)), (None, None))
        val = q[qm.end():].strip() if qm else ''
        if kind == 'optional':
            card = {'1': '0..1', '1..*': '0..*'}.get(card, card)
            a['optional'] = True
        elif kind == 'unique':
            within = next((m.group(1).strip() for rx in F['uniqueIn'] for m in [rx.match(q)] if m), '')
            a['unique'] = within or val or True
        elif kind in ('assignedBySystem', 'partOf'):
            a[kind] = True
        elif kind == 'format':
            a['format'] = val
        elif kind == 'aliases':
            a['aliases'] = [x.strip() for x in val.split(',')]
        elif kind == 'plural':
            a['plural'] = val
        else:
            a.setdefault('qualifiers', []).append(q)
    if 'type' in a:
        pm = F['plural'].search(a['type'])
        if pm:
            a['plural'] = pm.group(1).strip()
    a['cardinality'] = card
    return a


def classify_rule(text):
    body, msg = rejection(text)
    r = {'text': text}
    if msg is not None:
        r['rejectionMessage'] = msg
    low = body.lower()
    m = named_condition(body)
    if F['expectation'].match(body):
        r['kind'] = 'Expectation'
    elif m:
        r['kind'] = 'NamedCondition'
        r['subject'] = m.group('subject').strip()
        r['term'] = m.group('term').strip()
        r['condition'] = m.group('cond').strip()
    elif F['constraint'].search(low):
        r['kind'] = 'Constraint'
        r['constraintKind'] = 'change' if F['change'].search(low) else 'invariant'
    elif body.endswith(':'):
        r['kind'] = 'Constraint'
        r['constraintKind'] = 'conditional'
    elif re.search(adapt(r'\s%s\s' % F['copula']), body):
        r['kind'] = 'Derivation'
    else:
        r['kind'] = None
    return r


def named_condition(body):
    """`un Prestito è scaduto quando …`. Dove non ci sono articoli, è una condizione se il soggetto è un concetto
    (`貸出は … のとき有効である`), altrimenti è il valore di un dato."""
    m = F['named'].match(body)
    if m and _held('Rule', 'when') and m.group('subject') not in F['things'] and not re.match(F['indef'], body):
        return None
    return m


def condition_name(term):
    """`senza passaggio in una Corsa`: il nome della condizione è `senza passaggio`."""
    return re.split(r'\s+\w+\s+%s' % F['indef'], term)[0]


def loose(term):
    """Regex di un termine in ogni sua flessione, con le desinenze del lessico: `aperta`, `aperte`; `Figlio`, `Figli`."""
    if term not in F['loose']:
        before, end = APART if F['capitals'] == 'nouns' else (apart(term, F['known']), '')
        F['loose'][term] = re.compile(before + adapt(r'\b' + r'\s+'.join(map(_inflected, term.split())) + r'\b') + end)
    return F['loose'][term]


def stem_of(term):
    """Un pezzo di testo che c'è in ogni flessione del termine. Cercarlo costa molto meno della regex di `loose`: dove
    manca, il termine non c'è. È vuoto se le forme non hanno un inizio in comune (`Orden`, `Órdenes`)."""
    if term not in F['stems']:
        F['stems'][term] = max((os.path.commonprefix(_forms(w)) for w in term.split()), key=len, default='')
    return F['stems'][term]


def _inflected(w):
    return '(?:%s)' % '|'.join(_forms(w, True))


def _forms(w, pattern=False):
    """Le forme di una parola; con `pattern` come pezzi di regex, altrimenti come testo e senza le desinenze libere."""
    ends = F['endings']
    # Dove i sostantivi sono maiuscoli, una parola minuscola si declina come un aggettivo: `aktiv`, `aktiven`.
    adjective = {w[:len(w) - len(s)] + p for s, p in F['adjectives'] if w.endswith(s)} if w.islower() or F['capitals'] == 'none' else ()
    stem = w[:-1] if ends and w[-1] in ends else w
    forms = {w[:len(w) - len(s)] + p for s, p in F['plurals'] if w.endswith(s)}
    # Dal plurale al singolare solo se è davvero lo stesso termine: `Status` non è il plurale di `Statu`.
    forms |= {x for s, p in F['plurals'] if w.endswith(p) for x in [w[:len(w) - len(p)] + s] if word_key(x) == word_key(w)}
    forms.update(adjective)
    whole = re.escape(stem) + ('[%s]?' % re.escape(ends) if ends else '')
    more = sorted((x for x in forms if not re.fullmatch(whole, x)), key=lambda x: (-len(x), x))
    return [re.escape(x) for x in more] + [whole] if pattern else more + [stem]


def _effect_marker(text):
    """La sottoclasse dell'effetto, con il testo prima e dopo la parola che la dice: prima le parole che aprono la
    frase, poi quelle al suo interno. Di una forma spezzata (`wird … erstellt`) ciò che sta in mezzo viene dopo."""
    found, bare = [], QUOTED.sub(lambda q: ' ' * len(q.group()), text)  # un verbo tra virgolette non è l'effetto
    if F['known'] and not F['spaces']:
        # Nemmeno uno dentro un nome (`记录` in `借用记录`), se fuori dai nomi ce n'è un altro.
        names = re.compile('|'.join(map(re.escape, sorted(F['known'], key=lambda x: (-len(x), x)))))
        outside = names.sub(lambda n: ' ' * len(n.group()), bare)
        if any(re.search(adapt(BL + form), outside) for _, form, _ in F['effects']) or any(
                rx.search(outside) for _, forms in F['last'] for rx in forms):
            bare = outside
    if F['last']:
        return _last_marker(text, bare)
    for kind, form, split in F['effects']:
        m = re.match(form, text)
        if m:
            return kind, '', text[m.end():]
        found += [(m, kind, '') for m in [re.search(adapt(BL + form), bare)] if m]
        found += [(m, kind, text[m.start(1):m.end(1)]) for rx in split for m in [re.search(adapt(BL) + rx.pattern, bare)] if m]
    if not found:
        return None, text, ''
    m, kind, middle = found[0]
    if not F['spaces'] or any(split for _, _, split in F['effects']):
        # Conta la forma che si chiude prima: in `wird auf X gesetzt, wenn … erstellt wird` è `gesetzt`.
        m, kind, middle = min(found, key=lambda x: x[0].end())
    return kind, text[:m.start()], middle.rstrip() + text[m.end():]


def _last_marker(text, bare):
    """`_effect_marker` dove il verbo sta in fondo: vale quello che chiude la frase, e ciò che regge gli sta davanti.
    Di una forma spezzata (`道具の状態を貸出中にする`) il valore è ciò che sta in mezzo, dall'ultimo `を`."""
    found = []
    for kind, forms in F['last']:
        for rx in forms:
            m = rx.search(bare)
            while m:
                found.append((m.end(), bool(rx.groups), m.start(), kind, m))
                m = rx.search(bare, m.start() + 1)
    if not found:
        return None, text, ''
    end, split, start, kind, m = max(found, key=lambda x: x[:3])
    tail = '' if re.fullmatch(r'\w*\W*', text[end:]) else text[end:]  # `… 作成されたとき`
    return (kind, text[:start], text[m.start(1):m.end(1)].strip() + tail) if split else (kind, '', text[:start] + tail)


def _created_last(text):
    """`隣人を会員、開始日を今日として貸出`: il concetto creato sta in fondo, i valori prima. Li restituisce al contrario,
    come nelle altre lingue: `貸出, 隣人を会員、開始日を今日として`."""
    m = re.match(r'(?s)^(.*%s)\s*,?\s*(.*)$' % F['withAfter'], text)
    values, made = m.groups() if m else ('', text)
    made = made.strip()
    name = max((n for n in F['known'] if made.endswith(n)), key=len, default=re.split(r'[,;:]\s*', made)[-1])
    return made[:len(made) - len(name)], name + (', ' + values.strip() if values else '')


def _created(before, rest):
    """Che cosa c'è prima di un effetto `Create`, e il concetto creato con ciò che lo segue (None se non si riconosce)."""
    if F['last']:
        return _created_last(before + rest)
    cm = re.match(r'\s*%s\s*(.+)$' % F['indef'], rest)
    if cm:
        return before, cm.group(1).strip().rstrip('.')
    # `a Loan is created with …`: il concetto sta prima della parola che dice l'effetto.
    cm = re.search(r'(?:^|[,:;]\s*)%s\s*([^,:;]+?)\s*$' % F['indef'], before)
    if cm:
        return before[:cm.start()], (cm.group(1) + rest).strip().rstrip('.')
    return before, None


def effect_parts(text):
    """Il testo di un effetto prima e dopo la parola che dice quale è; per `Create`, dopo c'è il concetto creato."""
    kind, before, rest = _effect_marker(text)
    if kind == 'Create':
        before, subject = _created(before, rest)
        return before, subject or rest
    return before, rest


def classify_effect(text, terms):
    e = {'text': text, 'kind': None}
    kind, before, rest = _effect_marker(text)
    if kind:
        if True:
            e['kind'] = kind
            if kind == 'Create':
                subject = _created(before, rest)[1]
                if subject:
                    e['subject'] = subject
            elif kind == 'Set':
                e['value'] = rest.strip().rstrip('.')
            elif kind == 'Request':
                rest = re.sub(r'^\s*%s\s*' % F['to'], '', rest)
                refs, _ = terms.find(rest)
                if re.match(adapt(r'\s*%s\s+[A-ZÀ-Ý]' % F['of']), rest):
                    # `the Mail is asked to Send …`: dopo c'è già la capacità, il sistema sta prima.
                    refs = terms.find(before)[0][-1:] or refs
                elif F['last'] and before:
                    # `メールサービスにメッセージ送信を依頼する`: il sistema sta prima, la capacità in mezzo.
                    refs, e['capability'] = terms.find(before)[0][-1:], rest.strip().rstrip('.')
                if refs:
                    e['system'] = refs[0][0]
                cm = re.search(adapt(r'%s%s\s+([A-ZÀ-Ý].*?)(?:\s+%s|$)' % (BL, F['of'], F['with'])), rest)
                if cm:
                    e['capability'] = cm.group(1).strip().rstrip(' .,')
    return e


def parse_capabilities(item):
    """`Inserire, Modificare, Eliminare l'informazione.  Esiti: eseguito, rifiutato.`"""
    text = item['text']
    outcomes = []
    om = re.search(adapt(BL + F['outcomes'] + r'\s*(.+)$'), text)
    if om:
        outcomes = [o.strip() for o in re.split(r',\s*(?![^()]*\))', om.group(1).rstrip('.')) if o.strip()]
        text = text[:om.start()].strip()
    first = re.split(r'\.(?:\s|$)', text, maxsplit=1)[0]
    inputs = None
    cm = re.search(adapt(r'\s+%s\s+' % F['with']), first)
    if cm:
        inputs = first[cm.end():]
        first = first[:cm.start()]
    cm = re.match(r'^(.+?)\s*%s\s*,?\s*(.+)$' % F['withAfter'], first)  # `宛先を使ってメッセージ送信`
    if cm:
        inputs, first = cm.groups()
    first = re.split(adapt(r',\s+(?![A-ZÀ-Ý]\w+[,\s])'), first, maxsplit=1)[0].rstrip(' ,')
    # `Inserire, Modificare l'informazione`: dove finisce il verbo lo dice lo spazio.
    vm = F['spaces'] and re.match(adapt(r'^((?:[A-ZÀ-Ý]\w+,\s*)+[A-ZÀ-Ý]\w+)\s+(.+)$'), first)
    if vm:
        names = [v.strip() + ' ' + vm.group(2).strip() for v in vm.group(1).split(',')]
    else:
        names = [first.strip()]
    out = []
    for n in names:
        c = {'name': n, 'line': item['line'], 'text': item['text']}
        if inputs:
            c['inputs'] = inputs.strip()
        if outcomes:
            c['outcomes'] = outcomes
        out.append(c)
    return out


def parse_allows(item, terms):
    text = item['text']
    a = {'line': item['line'], 'text': text}
    nm = next((m for rx in F['navigateSplit'] for m in [rx.match(text)] if m), None) or F['navigate'].match(text)
    if nm:
        a['kind'] = 'Navigation'
        a['target'] = nm.group(1).strip()
        kind = next((k for k, c in _CTX['kinds'].items() if c == 'Screen'), None)
        if kind:
            # `andare alla Schermata Allenamenti`: la destinazione è Allenamenti.
            said = r'\s+'.join('(?i:%s)' % re.escape(w) for w in kind)
            if _held('Screen', 'navigate') and not terms.declared(a['target'], 'Screen'):
                a['target'] = re.sub(adapt(r'\s*%s$' % said), '', a['target'])  # `返却窓口画面へ移動する`
            a['target'] = re.sub(adapt(r'^%s\s+(?=[A-ZÀ-Ý])' % said), '', a['target'])
    refs, _ = terms.find(text)
    if refs and 'kind' not in a:
        a['targets'] = [r[0] for r in refs]
    conf = {}
    cm = F['confirm'].search(text)
    if cm:
        conf['text'] = cm.group('text')[1:-1]
        if cm.group('cond'):
            conf['condition'] = cm.group('cond').strip().rstrip('.')
    if F['warnings'].search(text):
        conf['warnings'] = []
        for ch in item.get('items', []):
            wm = F['warning'].match(ch['text'])
            if wm:
                w = {'text': wm.group('text')[1:-1], 'line': ch['line']}
                if wm.group('cond'):
                    w['condition'] = wm.group('cond').strip().rstrip('.')
                conf['warnings'].append(w)
    sm = F['choices'].search(text)
    if sm:
        conf['choices'] = [sm.group(1)[1:-1], sm.group(2)[1:-1]]
    if conf:
        a['confirmation'] = conf
    return a


def rejected_message(text):
    """Il messaggio di `rifiutata con "…"`, True senza messaggio, None se il testo non è un rifiuto."""
    rm = F['rejected'].match(text.strip())
    if not rm:
        return None
    return rm.group(1)[1:-1].replace('\\"', '"') if rm.group(1) else True


def _executed(text, terms):
    """L'azione che un esempio esegue: dopo la parola che lo dice, o prima se il verbo sta in fondo."""
    em = F['executes'].search(text)
    if em:
        return next((r[0] for r in terms.find(em.group(1))[0]), None)
    em = F['executed'].search(strip_literals(text))
    for term, _, written, cls in terms.find(text[:em.start()], written=True)[0] if em else ():
        names = [n for n, d in terms.defs.get(term_key(term), {}).get('names', []) if d['class'] in ('Action', 'Query')]
        if any(cls in (None, 'Action', 'Query') and (not written or n.lower() == written.lower()) for n in names):
            return term
    return None


def parse_example(sub, terms):
    ex = {'name': sub['title'], 'line': sub['line']}
    for b in sub['blocks']:
        if b['kind'] == 'clause':
            v = clause_value(b)
            prop = b['property'] or ('?' + b['label'])
            if prop == 'given':
                txt = v.get('text', '')
                gm = F['givenFrom'].match(txt)
                if gm:
                    ex['givenFrom'] = gm.group(1)
                    v.pop('text', None)
                ex['given'] = entries(v)
            elif prop == 'when':
                ex['when'] = v.get('text', '')
                done = _executed(ex['when'], terms)
                if done:
                    ex['executes'] = done
            elif prop == 'then':
                ex['then'] = entries(v)
                for t in ex['then']:
                    rej = rejected_message(t['text'])
                    if rej is not None:
                        ex['rejected'] = rej
                    tm = F['returned'].match(t['text'].strip())
                    if tm:
                        ex['returned'] = tm.group(1)
            else:
                ex.setdefault('unknownClauses', []).append({'label': b['label'], 'line': b['line']})
        elif b['kind'] == 'table':
            ex['table'] = {'line': b['line'], 'header': b['header'], 'rows': [r['cells'] for r in b['rows']]}
        elif b['kind'] == 'prose':
            ex.setdefault('description', []).append(b['text'])
    if 'table' in ex:
        ex['tableKind'] = 'result' if 'then' in ex else ('cases' if 'when' in ex else 'calculation')
        ex['placeholders'] = sorted(set(re.findall(r'<([^>]+)>', ' '.join(
            [g['text'] for g in ex.get('given', [])] + [ex.get('when', '')]))))
    return ex


# ---------------------------------------------------------------- progetto


def project_of(path):
    """La cartella del progetto: la più vicina, risalendo, che contiene `concept.md`."""
    d = os.path.dirname(os.path.abspath(path))
    while not os.path.isfile(os.path.join(d, 'concept.md')):
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent
    return d


def find_files(root):
    """File del progetto: `concept.md`, i `.concept.md` della radice, dei layout e dei profili."""
    out = []
    for name in sorted(os.listdir(root)):
        p = os.path.join(root, name)
        if os.path.isfile(p) and (name == 'concept.md' or name.endswith('.concept.md')):
            out.append((name, 'program'))
    for area, kind in (('layouts', 'layout'), ('profiles', 'profile')):
        base = os.path.join(root, area)
        if not os.path.isdir(base):
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = sorted(d for d in dirnames if not d.startswith('.') and d != 'materials')
            for f in sorted(filenames):
                if f.endswith('.concept.md'):
                    rel = os.path.relpath(os.path.join(dirpath, f), root).replace(os.sep, '/')
                    out.append((rel, kind))
    return out


def read_language(root):
    """La lingua del programma: l'etichetta di `Program.language` in uno dei lessici disponibili."""
    p = os.path.join(root, 'concept.md')
    if os.path.isfile(p):
        raw = read_text(p)
        for language in lexmod.LANGUAGES:
            lex = lexmod.load(language)
            label = _label(lex, 'Program', 'language')
            m = label and re.search(r'(?m)^%s\s*(\S+)' % re.escape(label), structure.plain(raw, lex))
            if m:
                return m.group(1).rstrip('.')
    return 'italiano'


def voice(root):
    """Il lessico con cui parlare di un progetto: la lingua del programma, o l'inglese se non si sa."""
    try:
        if root and os.path.isfile(os.path.join(root, 'concept.md')):
            return lexmod.load(read_language(root))
    except (OSError, ValueError):  # il programma dichiara una lingua che non c'è
        pass
    return lexmod.common()


def decl_id(cls, name):
    return '%s:%s' % (cls or '?', name or '')


def parse_project(root, lex=None):
    root = os.path.abspath(root)
    language = read_language(root)
    lex = lex or lexmod.load(language)
    use_lexicon(lex)
    files = []
    decls = []
    for rel, area in find_files(root):
        parsed = structure.parse_file(os.path.join(root, rel), rel, lex)
        files.append({'file': rel, 'area': area, 'preamble': len(parsed['preamble'])})
        module = None
        layout = rel.split('/')[1] if area == 'layout' else None
        for d in parsed['declarations']:
            if d['class'] == 'Module':
                module = d['name']
            d['area'] = area
            d['module'] = module if area == 'program' else None
            if layout:
                d['layout'] = layout
            decls.append(d)
    terms = Terms()
    elements = [_element(d) for d in decls]
    know({'terms': [], 'elements': elements})
    _define_terms(elements, terms)
    terms.clashes()
    know({'terms': list(terms.defs.values()), 'elements': [dict(e, states=_states(e)) for e in elements]})
    for el, d in zip(elements, decls):
        _semantics(el, d, terms)
    _collect_refs(elements, terms)
    know({'terms': list(terms.defs.values()), 'elements': elements})
    program = next((e for e in elements if e['class'] == 'Program'), None)
    return {
        'project': os.path.basename(root),
        'language': language,
        'lexicon': lexmod.LANGUAGES.get(language.lower(), '?'),
        'files': files,
        'program': _program(program) if program else None,
        'elements': elements,
        'terms': [{'text': v['text'], **({'aliasOf': v['aliasOf']} if 'aliasOf' in v else {}),
                   'definedBy': v['definedBy'], **({'clashes': v['clashes']} if 'clashes' in v else {})}
                  for k, v in sorted(terms.defs.items(), key=lambda kv: kv[1]['text'].lower())],
    }


def _element(d):
    """Dichiarazione -> elemento del modello, con le clausole per proprietà."""
    plural = None
    if d['name']:
        pm = re.search(r'\s*\(%s\s*([^)]+)\)\s*$' % alt(words('Attribute', 'plural')), d['name'])
        if pm:
            plural = pm.group(1).strip()
            d['name'] = d['name'][:pm.start()].strip()
    el = {'id': decl_id(d['class'], d['name']), 'class': d['class'], 'name': d['name'],
          'file': d['file'], 'line': d['line'], 'area': d['area'], 'module': d['module']}
    if plural:
        el['plural'] = plural
    if d.get('layout'):
        el['layout'] = d['layout']
    if d['class'] is None:
        el['unknownHeading'] = d.get('unknownHeading')
    desc, notes, props, unknown, extra = [], [], {}, [], []
    seen_clause = False

    def take(blocks, section=None):
        nonlocal seen_clause
        for b in blocks:
            if b['kind'] == 'clause':
                seen_clause = True
                if b['property']:
                    v = clause_value(b)
                    if b.get('label'):
                        v['label'] = b['label']
                    if section:
                        v['section'] = section
                    props.setdefault(b['property'], []).append(v)
                else:
                    unknown.append({'label': b['label'], 'line': b['line']})
            elif b['kind'] == 'note':
                notes.append({'line': b['line'], 'text': b['text']})
            elif b['kind'] == 'prose':
                if section:
                    extra.append({'section': section, 'line': b['line'], 'text': b['text']})
                elif not seen_clause:
                    desc.append(b['text'])
                else:
                    extra.append({'line': b['line'], 'text': b['text']})
            elif b['kind'] == 'list':
                extra.append({'line': b['line'], 'items': [_item(i) for i in b['items']]})
            elif b['kind'] == 'table':
                extra.append({'line': b['line'], 'table': {'header': b['header'], 'rows': [r['cells'] for r in b['rows']]}})
    take(d['blocks'])
    el['_sections'] = d['sections']
    for s in d['sections']:
        take(s['blocks'], s['title'])
    if desc:
        el['description'] = '\n\n'.join(desc)
    if notes:
        el['notes'] = notes
    if unknown:
        el['unknownClauses'] = unknown
    if extra:
        el['other'] = extra
    el['clauses'] = props
    return el


def _one(el, prop):
    v = el['clauses'].get(prop)
    return v[0] if v else None


def _all_entries(el, prop):
    out = []
    for v in el['clauses'].get(prop, []):
        out.extend(entries(v))
    return out


def _states(el):
    return [s.strip() for s in (_one(el, 'states') or {}).get('text', '').rstrip('.').split(',') if s.strip()]


def _actors(text, terms):
    """`un Bibliotecario, un Socio`: una voce per attore. Senza articoli, una voce comincia dove c'è il nome di un attore."""
    if words('Grammar', 'indefiniteArticle') and not _held('Rule', 'when'):
        return re.split(adapt(r',\s+(?=%s)' % F['indef']), text)
    out = []
    for part in re.split(r',\s*', text):
        ref = next(iter(terms.find(part)[0]), None)
        actor = ref and ref[1] == 0 and any(d['class'] == 'Actor' for d in terms.defs[term_key(ref[0])]['definedBy'])
        if out and not actor:
            out[-1] += ', ' + part
        else:
            out.append(part)
    return out


def _define_terms(elements, terms):
    for el in elements:
        if el['name'] and el['class'] not in READING | {None, 'GuaranteeBlock'}:
            terms.define(el['name'], el['class'], el['id'], el['file'], el['line'])
            if el.get('plural'):
                terms.alias(el['plural'], el['name'])
        for prop in ('attributes',):
            for it in _all_entries(el, prop):
                a = parse_attribute(it['text'])
                if a['name']:
                    terms.define(a['name'], 'Attribute', el['id'], el['file'], it['line'])
                    if a.get('plural'):
                        terms.alias(a['plural'], a['name'])
                    for al in a.get('aliases', []):
                        terms.alias(al, a['name'])
        if el['class'] == 'ExternalSystem':
            for it in _all_entries(el, 'capabilities'):
                for c in parse_capabilities(it):
                    terms.define(c['name'], 'Capability', el['id'], el['file'], c['line'])
        if el['class'] in ('Concept', 'Module'):
            for it in _all_entries(el, 'rules'):
                m = named_condition(rejection(it['text'])[0])
                term = re.sub(r'^(?:%s|%s)\s*' % (F['def'], F['indef']), '', m.group('term')) if m else ''
                # Senza maiuscole, è un nome se ha l'articolo: `un Socio è un Socio studente quando …`.
                if term[:1].isupper() if F['capitals'] != 'none' else m and term != m.group('term'):
                    terms.define(term, 'NamedCondition', el['id'], el['file'], it['line'])
                dm = F['derived'].match(rejection(it['text'])[0])
                if dm and classify_rule(it['text'])['kind'] == 'Derivation':
                    terms.define(dm.group(1), 'Attribute', el['id'], el['file'], it['line'], derived=True)
        if el['class'] == 'Procedure':
            for it in _all_entries(el, 'steps'):
                lm = F['let'].match(it['text'])
                if lm:
                    terms.define(lm.group(1), 'LocalName', el['id'], el['file'], it['line'], scope=el['id'])
        for it in _all_entries(el, 'requires') + _all_entries(el, 'receives'):
            a = parse_attribute(it['text'])
            if is_name(a['name']) and a.get('type'):
                # `una Password (testo)`: un ingresso con un tipo introduce un nome nell'azione.
                terms.define(a['name'], 'Input', el['id'], el['file'], it['line'], scope=el['id'])
            am = F['inputAlias'].search(it['text'])
            if am and not dict(F['quals'])['aliases'].match(it['text'], am.start()):
                terms.define(am.group(1), 'Input', el['id'], el['file'], it['line'], scope=el['id'])


def _cited(el, prop, terms):
    """I nomi elencati in una clausola di READING, nella forma dichiarata se la dichiarazione c'è."""
    out = []
    for it in _all_entries(el, prop):
        for part in re.split(r',\s*', it['text'].strip().rstrip('.')):
            # `A e B` sono due nomi, salvo che esista una dichiarazione che si chiama così.
            for name in [part] if terms.declared(part, CITES[prop]) else split_names(part):
                hit = terms.declared(name, CITES[prop])
                out.append({'name': hit[1] if hit else name, 'line': it['line']})
    return out


def _semantics(el, d, terms):
    c = el['clauses']
    cls = el['class']
    if cls in ('Concept', 'Value'):
        el['attributes'] = [dict(parse_attribute(it['text']), line=it['line']) for it in _all_entries(el, 'attributes')]
        for a in el['attributes']:
            a.pop('text', None)
        if 'identifiedBy' in c:
            el['identifiedBy'] = split_names(_one(el, 'identifiedBy').get('text', ''))
        if 'states' in c:
            el['states'] = _states(el)
        for prop in ('initialState',):
            if prop in c:
                el[prop] = _one(el, prop).get('text', '').rstrip('.').strip()
        if 'finalStates' in c:
            el['finalStates'] = [s.strip() for s in _one(el, 'finalStates').get('text', '').rstrip('.').split(',')]
        if 'custodian' in c:
            refs, _ = terms.find(_one(el, 'custodian').get('text', ''))
            el['custodian'] = refs[0][0] if refs else _one(el, 'custodian').get('text')
        if 'specializes' in c:
            refs, _ = terms.find(_one(el, 'specializes').get('text', ''))
            el['specializes'] = refs[0][0] if refs else None
    if cls in ('Concept', 'Value', 'Module'):
        rules = []
        for it in _all_entries(el, 'rules'):
            r = classify_rule(it['text'])
            r['line'] = it['line']
            if it.get('items'):
                r['items'] = []
                for ch in it['items']:
                    rc = classify_rule(ch['text'])
                    rc['line'] = ch['line']
                    r['items'].append(rc)
            rules.append(r)
        if rules:
            el['rules'] = rules
    if cls in READING:
        for prop in CITES:
            if prop in c:
                el[prop] = _cited(el, prop, terms)
        if 'result' in c:
            el['result'] = ' '.join(it['text'] for it in _all_entries(el, 'result'))
    if cls in ('Action', 'Query', 'Screen', 'Path', 'ExposedService', 'Task'):
        prop = 'who' if cls in ('Action', 'Query') else 'for'
        who = []
        for it in _all_entries(el, prop):
            for text in _actors(it['text'], terms):
                refs, _ = terms.find(text)
                w = {'text': text, 'line': it['line']}
                if refs:
                    w['actor'] = refs[0][0]
                elif F['anyone'].match(text.strip()):
                    w['actor'] = '*'
                cm = re.search(adapt(r'%s%s\s+%s\s*(.+)$' % (BL, F['with'], F['def'])), text.rstrip('.'))
                if cm:
                    w['condition'] = cm.group(0)
                who.append(w)
        el['who'] = who
    if cls == 'Action':
        el['preconditions'] = []
        for it in _all_entries(el, 'when'):
            cond, msg = rejection(it['text'])
            p = {'condition': cond, 'line': it['line']}
            if msg is not None:
                p['rejectionMessage'] = msg
            el['preconditions'].append(p)
    if cls in ('Action', 'Reaction'):
        effects = []
        src = _all_entries(el, 'effects') or _all_entries(el, 'forEach')
        for it in src:
            e = classify_effect(it['text'], terms)
            e['line'] = it['line']
            effects.append(e)
        el['effects'] = effects
    if cls == 'Reaction':
        for o in el.get('other', []) + [{'text': el.get('description', '')}]:
            t = o.get('text', '')
            if F['schedule'].match(t):
                el['schedule'] = t.rstrip('.')
        fe = _one(el, 'forEach')
        if fe and fe.get('variable'):
            el['forEachOf'] = fe['variable']
        if 'when' in c:
            el['trigger'] = _one(el, 'when').get('text')
    if cls == 'Query':
        ob = _one(el, 'orderedBy')
        if ob:
            el['orderedBy'] = ob.get('text') or [i['text'] for i in ob.get('items', [])]
        fe = _one(el, 'forEach')
        if fe:
            fm = F['asQuery'].match(fe.get('text', ''))
            el['forEach'] = {'as': fm.group(1)} if fm else [i['text'] for i in entries(fe)]
    if cls == 'Screen':
        el['allows'] = [parse_allows(it, terms) for it in _all_entries(el, 'allows')]
        ini = _one(el, 'initial')
        el['initial'] = bool(ini and re.match(F['yes'], ini.get('text', '')))
        ab = _one(el, 'about')
        if ab:
            refs, _ = terms.find(ab.get('text', ''))
            el['about'] = refs[0][0] if refs else None
    if cls == 'ExternalSystem':
        caps = []
        for it in _all_entries(el, 'capabilities'):
            caps.extend(parse_capabilities(it))
        el['capabilities'] = [{k: v for k, v in cap.items() if k != 'text'} for cap in caps]
        el['outcomes'] = [{'outcome': v.get('variable'), 'line': v['line'], 'text': v.get('text', '')}
                          for v in c.get('onOutcome', [])]
    if cls == 'Module':
        u = _one(el, 'uses')
        if u:
            el['uses'] = split_names(u.get('text', ''))
    if cls == 'Actor':
        if 'is' in c:
            refs, _ = terms.find(_one(el, 'is').get('text', ''))
            el['is'] = refs[0][0] if refs else None
        if 'specializes' in c:
            refs, _ = terms.find(_one(el, 'specializes').get('text', ''))
            el['specializes'] = refs[0][0] if refs else None
    if cls == 'GuaranteeBlock':
        el['guarantees'] = [it for o in el.get('other', []) for it in o.get('items', [])]
    # Esempi
    examples = []
    for s in el.pop('_sections'):
        for sub in s['subsections']:
            if sub.get('level') == 3 and s['title'] in _CTX['examples']:
                examples.append(parse_example(sub, terms))
    if examples:
        el['examples'] = examples


def texts_of(el):
    """Testi normativi di un elemento, con la riga: per i riferimenti ai termini."""
    out = []
    for prop, vals in el['clauses'].items():
        for v in vals:
            if 'text' in v:
                out.append((v['text'], v['line'], prop))
            for it, _ in item_texts([{'text': i['text'], 'line': i['line'], 'children': _kids(i)} for i in v.get('items', [])]):
                out.append((it['text'], it['line'], prop))
    for ex in el.get('examples', []):
        for g in ex.get('given', []):
            out.append((g['text'], g['line'], 'example'))
        if ex.get('when'):
            out.append((ex['when'], ex['line'], 'example'))
        for t in ex.get('then', []):
            out.append((t['text'], t['line'], 'example'))
    return out


def _kids(i):
    return [{'text': c['text'], 'line': c['line'], 'children': _kids(c)} for c in i.get('items', [])]


def _ref(term, line, prop, written, cls=None):
    r = {'term': term, 'line': line, 'in': prop}
    if written:
        r['as'] = written
    if cls:
        r['class'] = cls
    return r


def _collect_refs(elements, terms):
    for el in elements:
        refs, unresolved = [], []
        cited = CITES if el['class'] in READING else {}
        for prop in cited:
            for x in el.get(prop, []):
                hit = terms.declared(x['name'], CITES[prop])
                if hit:
                    refs.append(_ref(hit[0], x['line'], prop, None, CITES[prop]))
        for text, line, prop in texts_of(el):
            if prop in cited:
                continue  # nomi di dichiarazioni, non frasi: quelli che non esistono li segnala il controllo
            r, u = terms.find(text, el['id'], written=True)
            refs.extend(_ref(t, line, prop, w, c) for t, _, w, c in r)
            if el['area'] == 'program' and prop not in NOT_NORMATIVE:
                unresolved.extend({'word': w, 'line': line, 'in': prop} for w, _ in u)
            # Segnaposto nei testi ("Ciao, {Nome}!"): ognuno nomina termini visibili lì.
            for pm in PLACEHOLDER.finditer(text):
                pr, pu = terms.find(pm.group(1), el['id'], written=True)
                refs.extend(_ref(t, line, prop, w, c) for t, _, w, c in pr)
                if el['area'] == 'program' and (pu or not pr):
                    unresolved.append({'word': pm.group(0), 'line': line, 'in': prop})
        for text, line, prop in [(el.get('description', ''), el['line'], 'description')] + \
                [(n['text'], n['line'], 'note') for n in el.get('notes', [])]:
            r, _ = terms.find(text, el['id'], written=True)
            refs.extend(dict(_ref(t, line, prop, w, c), normative=False) for t, _, w, c in r)
        el['refs'] = refs
        if unresolved:
            el['unresolved'] = unresolved


def _program(el):
    p = {'name': el['name'], 'file': el['file'], 'line': el['line']}
    for prop in ('version', 'languageVersion', 'language'):
        v = _one(el, prop)
        if v:
            p[prop] = v.get('text', '').rstrip('.')
    intent = [o['text'] for o in el.get('other', []) if o.get('section') and o.get('text')
              and _is_intent(o['section'])]
    p['intent'] = '\n\n'.join(intent)
    p['outOfScope'] = [i['text'] for i in _all_entries(el, 'outOfScope')]
    mods = []
    for it in _all_entries(el, 'modules'):
        mm = re.match(r'^(.+?)\s*\(`?([^)`]+?)`?\)\s*[:—–-]?\s*(.*)$', it['text'])
        if mm:
            mods.append({'name': mm.group(1).strip(), 'file': mm.group(2).strip(), 'summary': mm.group(3).strip(),
                         'line': it['line']})
        else:
            mods.append({'name': it['text'], 'file': None, 'line': it['line']})
    p['modules'] = mods
    p['knownLayouts'] = [i['text'] for i in _all_entries(el, 'knownLayouts')]
    p['knownProfiles'] = [i['text'] for i in _all_entries(el, 'knownProfiles')]
    conv = []
    for it in _all_entries(el, 'conventions'):
        k, _, v = it['text'].partition(':')
        conv.append({'kind': value_of('Convention', k), 'label': k.strip(), 'value': v.strip(), 'line': it['line']})
    p['conventions'] = conv
    p['guarantees'] = [i['text'] for i in _all_entries(el, 'guarantees')]
    return p


def _is_intent(section):
    return section in _CTX['intent']


use_lexicon(lexmod.load('italiano'))
