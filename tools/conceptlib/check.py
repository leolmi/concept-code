"""Controllo deterministico di un progetto Concept Code sul modello prodotto da `model.parse_project`.

Codici del linguaggio (docs/03-language.md §12) controllati qui:
- errori: ERR01 (pronomi non ambigui), ERR03 (intervalli numerici), ERR07, ERR08, ERR10,
  ERR11, ERR12, ERR13, ERR14, ERR15, ERR16, ERR17, ERR18, ERR19, ERR20, ERR21;
- avvisi: WRN01, WRN02, WRN03 (stati irraggiungibili), WRN04, WRN06, WRN07, WRN08, WRN09, WRN10,
  WRN11, WRN12, WRN13.

Restano all'interpretazione assistita: ERR02, ERR04, ERR05, ERR09, WRN05 e la parte di WRN03
sugli stati da cui non si esce.

Il controllo confronta identificatori e prende dal lessico le parole
che cerca nel testo e i messaggi (`messages`): qui non c'è nessuna parola della lingua del programma.

Codice dello strumento, come avviso:
- INT01: regola o effetto che non ha nessuna delle forme dell'ontologia (§4 Rule, §5 Effect):
  l'interpretazione non saprebbe tradurlo.

Codici dello strumento, per la formattazione (regole di ordinamento della skill di estrazione):
- FMT01: dichiarazioni fuori dall'ordine dei tipi (O-10);
- FMT02: clausole fuori ordine (O-20, O-20b, O-21, O-21b).
"""
import functools
import re

from . import facts
from .model import BL, CITES, F, NL, READING, parse_attribute, rejected_message, adapt, after, apart, know, term_key, texts_of, use_lexicon
from .lexicon import say

SEVERITY = {'ERR': 'error', 'WRN': 'warning', 'INT': 'warning', 'FMT': 'format'}

# Convenzioni obbligatorie sempre (03 §11.1); le altre dipendono dal programma (`_conventions`).
ALWAYS = ['timeZone', 'defaultTextLength', 'textComparison']

TYPE_ORDER = ['Module', 'Concept', 'Value', 'Actor', 'Action', 'Reaction', 'Procedure', 'Query', 'Message',
              'ExternalSystem', 'ExposedService', 'GuaranteeBlock', 'Screen', 'Path', 'Feature', 'Task']
CLAUSE_ORDER = {
    'Module': ['uses', 'rules'],
    'Concept': ['specializes', 'custodian', 'attributes', 'identifiedBy', 'states', 'initialState', 'finalStates',
                'history', 'rules', 'properties'],
    'Action': ['who', 'requires', 'when', 'effects', 'returns'],
    'Query': ['who', 'receives', 'lists', 'orderedBy', 'forEach'],
    'Feature': ['queries', 'actions', 'reactions', 'services'],
    'Task': ['for', 'result', 'queries', 'actions', 'reactions'],
}


class Words:
    """Le parole della lingua del programma che il controllo cerca: dal lessico, mai scritte qui."""

    def __init__(self, lex):
        self.lex = lex
        diag = lex.get('values', {}).get('Diagnostic', {})
        self.pronoun = _any_word(diag.get('pronoun', []))
        self.vague = _any_word(diag.get('vagueWord', []))
        self.rule_verb = _any_word(diag.get('ruleVerb', []))
        self.day_unit = _any_word(diag.get('dayUnit', []))
        self.amount_word = _any_word(diag.get('amountWord', []))
        start = '|'.join(re.escape(w) for w in diag.get('rangeStart', [])) or '(?!)'
        join = '|'.join(re.escape(w) for w in diag.get('rangeJoin', [])) or '(?!)'
        bound = '|'.join(re.escape(w) for w in diag.get('rangeBound', [])) or '(?!)'
        self.range = re.compile(adapt(r'\b(?:%s)\s+(\S*\d\S*)\s+(?:%s)\s+([^\s(]*\d[^\s(]*)(?![^\s(]|\s*(?:%s))' % (start, join, bound)),
                                re.I)
        if any(w.startswith('…') for w in diag.get('rangeStart', [])):
            # `100から500の間`: la parola che dice l'intervallo sta in fondo.
            self.range = re.compile(r'(\d[^\s,;()]*?)\s*(?:%s)\s*(\d[^\s,;()]*?)\s*%s(?!\s*(?:%s))' % (
                join, after(diag['rangeStart']), bound), re.I)
        self.bounds = functools.reduce(lambda a, b: say(lex, 'check', 'or', a=a, b=b), diag.get('rangeBound', []) or [''])
        window = lex.get('values', {}).get('Window', {})
        self.all_screens = window.get('allScreens', [])
        self.screens_with_about = window.get('screensWithAbout', [])
        self.then = _label(lex, 'Example', 'then') or 'then'
        self.about = _label(lex, 'Screen', 'about')
        self.ordered_by = _label(lex, 'Query', 'orderedBy')
        self.names = lex.get('names', {})
        self.modules = _label(lex, 'Program', 'modules')
        self.uses = _label(lex, 'Module', 'uses')
        self.program = next((k for k, v in lex['declarations'].items() if v['class'] == 'Program'), 'Program')
        self.unordered = lex.get('values', {}).get('Query', {}).get('unordered', [])


def _class_name(self, cls):
    return self.names.get(cls, cls)


Words.name = _class_name


def _any_word(words):
    if not words:
        return None
    # `!其他`: una parola più lunga in cui quella cercata (`他`) non conta. Lo stesso vale dentro i nomi del programma.
    longer = F['known'] | {w[1:] for w in words if w.startswith('!')}
    found = '|'.join(apart(w, longer) + re.escape(w) for w in sorted(words, key=len, reverse=True) if not w.startswith('!'))
    return re.compile(adapt(BL) + '(%s)' % found + adapt(NL), re.I)


def _label(lex, cls, prop):
    for c in lex['classes'].get(cls, {}).get('clauses', []):
        if c['property'] == prop:
            return c['label'].rstrip(':')
    return None


def _convention_word(lex, ident):
    words = lex.get('values', {}).get('Convention', {}).get(ident, [])
    return words[0] if words else ident


class Report:
    def __init__(self, lex):
        self.items, self.lex = [], lex

    def say(self, key, **values):
        return say(self.lex, 'check', key, **values)

    def add(self, code, file, line, message, element=None):
        self.items.append({'code': code, 'severity': SEVERITY[code[:3]], 'file': file, 'line': line,
                           'message': message, 'why': say(self.lex, 'why', code)[0], 'element': element})

    def sorted(self):
        seen, out = set(), []
        for f in sorted(self.items, key=lambda x: (x['file'] or '', x['line'] or 0, x['code'], x['message'])):
            k = (f['code'], f['file'], f['line'], f['message'])
            if k not in seen:
                seen.add(k)
                out.append(f)
        return out


def check(m, lex):
    use_lexicon(lex)
    know(m)
    r = Report(lex)
    els = m['elements']
    prog = [e for e in els if e['area'] == 'program']
    defined = {}
    for t in m['terms']:
        for d in t['definedBy']:
            defined.setdefault(d['class'], set()).add(t['text'])
    w = Words(lex)
    # Funzionalità e Compiti non dicono niente sul comportamento: il testo di `Risultato:` è discorsivo (03 §11.4).
    behaviour = [e for e in prog if e['class'] not in READING]

    _text_rules(r, behaviour, w)
    _unresolved(r, prog)
    _clashes(r, m)
    _unknown(r, els)
    _queries(r, prog, w)
    _conventions(r, m, behaviour, w)
    _files(r, m, w)
    _modules(r, prog, defined, w)
    _examples(r, prog, w.then)
    _actions(r, prog)
    _actors_as_data(r, m, prog)
    _forms(r, prog)
    _states(r, prog)
    _creation(r, prog)
    _descriptions(r, prog, w)
    _assigned(r, prog)
    _screens(r, m, prog)
    _layouts(r, m, els, prog, w)
    _reading(r, m, prog, w)
    _ordering(r, prog, w)
    return r.sorted()


def _text_rules(r, prog, w):
    for e in prog:
        if e['class'] == 'Program':
            continue
        for text, line, prop in texts_of(e):
            clean = re.sub(r'"(?:[^"\\]|\\.)*"', '""', text)
            for m in w.pronoun.finditer(clean) if w.pronoun else ():
                r.add('ERR01', e['file'], line, r.say('pronoun', word=m.group(1)), e['id'])
            for m in w.vague.finditer(clean) if w.vague else ():
                r.add('ERR07', e['file'], line, r.say('vague', word=m.group(1)), e['id'])
            for m in w.range.finditer(clean):
                r.add('ERR03', e['file'], line, r.say('range', text=m.group(0).rstrip('.,;'), bounds=w.bounds),
                      e['id'])


def _unresolved(r, prog):
    for e in prog:
        for u in e.get('unresolved', []):
            r.add('ERR10', e['file'], u['line'], r.say('undefined', word=u['word']), e['id'])


def _unknown(r, els):
    for e in els:
        if e['class'] is None:
            r.add('ERR11', e['file'], e['line'], r.say('unknownDeclaration', text=e.get('unknownHeading')), e['id'])
        for u in e.get('unknownClauses', []):
            r.add('ERR11', e['file'], u['line'], r.say('unknownClause', cls=e['class'], label=u['label']),
                  e['id'])
        for ex in e.get('examples', []):
            for u in ex.get('unknownClauses', []):
                r.add('ERR11', e['file'], u['line'], r.say('unknownInExample', label=u['label']), e['id'])


def _queries(r, prog, w):
    for e in prog:
        if e['class'] != 'Query' or 'orderedBy' in e:
            continue
        lists = ' '.join(v.get('text', '') for v in e['clauses'].get('lists', []))
        if any(p in lists for p in w.unordered):
            continue
        r.add('ERR08', e['file'], e['line'], r.say('unordered', label=w.ordered_by), e['id'])


def _uses(prog, value_type, word):
    for e in prog:
        for a in e.get('attributes', []):
            if a.get('valueType') == value_type:
                return True
        if word:
            for text, _, _ in texts_of(e):
                if word.search(text):
                    return True
    return False


def _conventions(r, m, prog, w):
    p = m['program']
    if not p:
        return
    have = {c['kind'] for c in p['conventions'] if c['kind']}
    for c in p['conventions']:
        if not c['kind']:
            r.add('ERR11', p['file'], c['line'], r.say('unknownConvention', label=c['label']), 'Program:' + p['name'])
    need = list(ALWAYS)
    if _uses(prog, 'duration', w.day_unit):
        need.append('calendar')
    if _uses(prog, 'amount', w.amount_word) or any('€' in t for e in prog for t, _, _ in texts_of(e)):
        need += ['currency', 'amountRounding']
    screens = [e for e in prog if e['class'] == 'Screen']
    if screens:
        need.append('unavailableActions')
        actions = {e['name']: e for e in prog if e['class'] == 'Action'}
        modifies = any(any(actions[t].get('effects') and any(x['kind'] in ('Create', 'Set', 'Request') for x in actions[t]['effects'])
                           for t in a.get('targets', []) if t in actions)
                       for s in screens for a in s.get('allows', []))
        if modifies:
            need.append('unsavedChanges')
    for n in need:
        if n not in have:
            r.add('ERR12', p['file'], p['line'], r.say('noConvention', label=_convention_word(w.lex, n), kind=n),
                  'Program:' + p['name'])


def _files(r, m, w):
    p = m['program']
    if not p:
        r.add('ERR13', 'concept.md', None, r.say('noProgram', word=w.program))
        return
    cited = {x['file'] for x in p['modules'] if x.get('file')}
    files = {f['file'] for f in m['files'] if f['area'] == 'program' and f['file'] != 'concept.md'}
    for f in sorted(files - cited):
        r.add('ERR13', f, 1, r.say('fileNotCited', label=w.modules))
    for x in p['modules']:
        if not x.get('file'):
            r.add('ERR13', p['file'], x['line'], r.say('moduleNoFile', name=x['name']))
        elif x['file'] not in files:
            r.add('ERR13', p['file'], x['line'], r.say('moduleFileMissing', file=x['file'], name=x['name']))


def _modules(r, prog, defined, w):
    mods = {e['name']: e for e in prog if e['class'] == 'Module'}
    keys = {term_key(n): n for n in mods}
    graph = {}
    for name, e in mods.items():
        graph[name] = []
        for u in e.get('uses', []):
            target = keys.get(term_key(u))
            if target is None:
                r.add('ERR10', e['file'], e['clauses']['uses'][0]['line'], r.say('undefinedModule', label=w.uses, name=u), e['id'])
            else:
                graph[name].append(target)
    # Cicli: visita in profondità, ogni ciclo una volta (dal nome minore).
    reported = set()

    def visit(n, path):
        for nx in graph.get(n, []):
            if nx in path:
                cyc = path[path.index(nx):] + [nx]
                key = frozenset(cyc)
                if key not in reported:
                    reported.add(key)
                    e = mods[cyc[0]]
                    r.add('ERR14', e['file'], e['line'], r.say('cycle', path=' → '.join(cyc)), e['id'])
            else:
                visit(nx, path + [nx])
    for n in sorted(graph):
        visit(n, [n])


def _examples(r, prog, then_label):
    by_module = {}
    for e in prog:
        for ex in e.get('examples', []):
            by_module.setdefault(e['module'], []).append((e, ex))
    for mod, exs in by_module.items():
        names = {}
        for e, ex in exs:
            names.setdefault(ex['name'], []).append((e, ex))
        for n, lst in names.items():
            for e, ex in lst[1:]:
                r.add('ERR16', e['file'], ex['line'], r.say('sameExample', name=n), e['id'])
        for e, ex in exs:
            if 'givenFrom' in ex:
                seen, cur = [ex['name']], ex
                while cur and 'givenFrom' in cur:
                    target = names.get(cur['givenFrom'])
                    if not target:
                        r.add('ERR16', e['file'], ex['line'], r.say('exampleNotFound', name=cur['givenFrom']),
                              e['id'])
                        break
                    if cur['givenFrom'] in seen:
                        r.add('ERR16', e['file'], ex['line'], r.say('exampleCycle', path=' → '.join(seen + [cur['givenFrom']])),
                              e['id'])
                        break
                    seen.append(cur['givenFrom'])
                    cur = target[0][1]
            if ex.get('tableKind') == 'cases':
                header = ex['table']['header']
                cols = set(header) - {then_label}
                used = set(ex['placeholders'])
                for row in ex['table']['rows']:
                    if then_label in header and len(row) > header.index(then_label):
                        used |= set(re.findall(r'<([^>]+)>', row[header.index(then_label)]))
                if then_label not in header:
                    r.add('ERR15', e['file'], ex['table']['line'], r.say('noThenColumn', label=then_label), e['id'])
                for p in sorted(set(ex['placeholders']) - cols):
                    r.add('ERR15', e['file'], ex['line'], r.say('noColumn', name=p), e['id'])
                for c in sorted(cols - used):
                    r.add('ERR15', e['file'], ex['table']['line'], r.say('unusedColumn', name=c), e['id'])
                for row in ex['table']['rows']:
                    if len(row) != len(header):
                        r.add('ERR15', e['file'], ex['table']['line'], r.say('cells', have=len(row), want=len(header)), e['id'])


def _actions(r, prog):
    for e in prog:
        if e['class'] != 'Action':
            continue
        returns = bool(e['clauses'].get('returns'))
        if not e['clauses'].get('effects') and not returns:
            r.add('ERR19', e['file'], e['line'], r.say('noEffect'), e['id'])
        for ex in e.get('examples', []):
            if 'returned' in ex and not returns:
                r.add('ERR19', e['file'], ex['line'], r.say('noReturn'),
                      e['id'])
        if not e.get('examples'):
            r.add('WRN01', e['file'], e['line'], r.say('noExamples'), e['id'])
        shown = {ex.get('rejected') for ex in e.get('examples', [])}
        for ex in e.get('examples', []):
            if ex.get('tableKind') == 'cases':
                shown |= {rejected_message(cell) for row in ex['table']['rows'] for cell in row}
        for t, ln, prop in texts_of(e):
            msg = parse_attribute(t).get('rejectionMessage') if prop == 'requires' else None
            if msg and e.get('examples') and msg not in shown:
                r.add('WRN10', e['file'], ln, r.say('notShown', text=_short(msg)), e['id'])
        for p in e.get('preconditions', []):
            if 'rejectionMessage' not in p:
                r.add('WRN02', e['file'], p['line'], r.say('preconditionSilent'), e['id'])
            elif e.get('examples') and p['rejectionMessage'] not in shown:
                r.add('WRN10', e['file'], p['line'], r.say('notShown', text=_short(p['rejectionMessage'])),
                      e['id'])
    for e in prog:
        for rule in e.get('rules', []):
            if rule.get('kind') != 'Constraint' or rule.get('constraintKind') == 'conditional':
                continue
            if 'rejectionMessage' not in rule:
                r.add('WRN02', e['file'], rule['line'], r.say('constraintSilent'), e['id'])


def _ancestors(name, actors):
    out, seen = [], set()
    while name in actors and name not in seen:
        seen.add(name)
        out.append(actors[name])
        name = actors[name].get('specializes')
    return out


def _clashes(r, m):
    """ERR18: due nomi diversi che il confronto dei termini non distingue (Saluta, Saluto)."""
    for t in m['terms']:
        for c in t.get('clashes', []):
            a, b = c['names']
            for at, other in zip(c['at'], (b, a)):
                r.add('ERR18', at['file'], at['line'],
                      r.say('tooSimilar', name=other))


def _actors_as_data(r, m, prog):
    """ERR17: un attributo o un ingresso nomina un attore che non corrisponde a nessun concetto."""
    actors = {e['name']: e for e in prog if e['class'] == 'Actor'}
    classes = {}
    for t in m['terms']:
        classes[t['text']] = {d['class'] for d in t['definedBy'] if d['class'] not in ('Attribute', 'Input')}
    for e in prog:
        entries = [(a['name'], a['line']) for a in e.get('attributes', [])]
        entries += [(parse_attribute(t)['name'], ln) for t, ln, prop in texts_of(e) if prop in ('requires', 'receives')]
        for name, line in entries:
            if name not in actors or classes.get(name, set()) & {'Concept', 'Value'}:
                continue
            if not any(a.get('is') for a in _ancestors(name, actors)):
                r.add('ERR17', e['file'], line, r.say('actorAsData', name=name), e['id'])


def _forms(r, prog):
    for e in prog:
        for x in e.get('effects', []):
            if x['kind'] is None:
                r.add('INT01', e['file'], x['line'], r.say('effectForm', text=_short(x['text'])), e['id'])
        for rule in e.get('rules', []):
            for x in [rule] + rule.get('items', []):
                if x['kind'] is None:
                    r.add('INT01', e['file'], x['line'], r.say('ruleForm', text=_short(x['text'])), e['id'])


def _short(text, n=60):
    return text if len(text) <= n else text[:n - 1].rstrip() + '…'


def _effect_texts(prog):
    for e in prog:
        for x in e.get('effects', []):
            yield e, x


def _states(r, prog):
    reached = {x['value'].lower() for _, x in _effect_texts(prog) if x['kind'] == 'Set' and x.get('value')}
    for e in prog:
        if e['class'] != 'Concept' or not e.get('states') or e.get('custodian'):
            continue
        for s in e['states']:
            if s == e.get('initialState'):
                continue
            if s.lower() not in reached:
                r.add('WRN03', e['file'], e['clauses']['states'][0]['line'],
                      r.say('stateUnreachable', name=s), e['id'])


def _creation(r, prog):
    created = set()
    for _, x in _effect_texts(prog):
        if x['kind'] == 'Create' and x.get('subject'):
            created.add(term_key(x['subject']))
    concepts = {e['name']: e for e in prog if e['class'] == 'Concept'}

    def exists(e):
        k = term_key(e['name'])
        return bool(e.get('custodian')) or any(c[:len(k)] == k for c in created)

    # chi crea una specializzazione crea anche un elemento del concetto generale, a ogni livello
    existing = set()
    for e in concepts.values():
        name = e['name'] if exists(e) else None
        while name in concepts and name not in existing:
            existing.add(name)
            name = concepts[name].get('specializes')
    for e in prog:
        if e['class'] == 'Concept' and e['name'] not in existing:
            r.add('WRN04', e['file'], e['line'], r.say('neverCreated', name=e['name']), e['id'])


def _descriptions(r, prog, w):
    for e in prog:
        d = e.get('description') or ''
        m = w.rule_verb.search(d) if w.rule_verb else None
        if m and e['class'] not in ('Program', 'Module'):
            r.add('WRN06', e['file'], e['line'], r.say('ruleInDescription', word=m.group(1)), e['id'])


def _assigned(r, prog):
    effect_refs = {ref['term'] for e in prog for ref in e.get('refs', []) if ref['in'] in ('effects', 'forEach')}
    module_refs = {ref['term'] for e in prog if e['class'] == 'Module' for ref in e.get('refs', []) if ref['in'] == 'rules'}
    for e in prog:
        if e['class'] not in ('Concept', 'Value'):
            continue
        rule_refs = module_refs | {ref['term'] for ref in e.get('refs', []) if ref['in'] == 'rules'}
        for a in e.get('attributes', []):
            if a.get('assignedBySystem') and a['name'] not in rule_refs | effect_refs:
                what = 'assignedNoExpectation' if e.get('custodian') else 'assignedNoRule'
                r.add('WRN07', e['file'], a['line'], r.say(what, name=a['name']), e['id'])


def _declared(m, cls):
    """Termine -> nomi delle dichiarazioni di classe `cls`. Il termine può avere un'altra forma: con il Concetto
    Allenamento e la Schermata Allenamenti il termine è `Allenamento`."""
    out = {}
    for t in m['terms']:
        for d in t['definedBy']:
            if d['class'] == cls:
                out.setdefault(t['text'], set()).add(d['owner'].split(':', 1)[1])
    return out


def _cited(refs, declared, cls):
    """I nomi delle dichiarazioni di classe `cls` (nomi propri) che i riferimenti citano nella forma dichiarata."""
    out = set()
    for ref in refs:
        if ref.get('class', cls) != cls:
            continue
        written = ref.get('as')
        out |= {n for n in declared.get(ref['term'], ()) if not written or n.lower() == written.lower()}
    return out


def always_available(m, cls):
    """Le schermate o le azioni (`cls`) citate nella convenzione Comandi sempre disponibili (03 §11.1), con la voce
    che le cita: {nome: convenzione}."""
    program = next((e for e in m['elements'] if e['class'] == 'Program'), None)
    if not program or not m['program']:
        return {}
    declared, out = _declared(m, cls), {}
    for c in m['program']['conventions']:
        if c['kind'] == 'alwaysAvailableCommands':
            for n in _cited([ref for ref in program.get('refs', []) if ref['line'] == c['line']], declared, cls):
                out.setdefault(n, c)
    return out


def _screens(r, m, prog):
    screens = {e['name']: e for e in prog if e['class'] == 'Screen'}
    if not screens:
        return
    screen_terms, action_terms = _declared(m, 'Screen'), _declared(m, 'Action')
    allows = {}
    for n, s in screens.items():
        allowed = _cited([ref for ref in s.get('refs', []) if ref['in'] == 'allows'], action_terms, 'Action')
        allows[n] = allowed
        for ref in s.get('refs', []):
            if ref['in'] != 'shows':
                continue
            for name in sorted(_cited([ref], action_terms, 'Action') - allowed):
                r.add('WRN11', s['file'], ref['line'], r.say('resultNotAllowed', name=name),
                      s['id'])
    always, everywhere = set(always_available(m, 'Screen')), set(always_available(m, 'Action'))
    edges = {}
    for n, s in screens.items():
        targets = _cited([ref for ref in s.get('refs', []) if ref['in'] == 'allows'], screen_terms, 'Screen')
        edges[n] = targets | always
    actors = [e for e in prog if e['class'] == 'Actor']
    for a in actors:
        names = {x['name'] for x in _ancestors(a['name'], {y['name']: y for y in actors})} | {'*'}
        mine = [n for n, s in screens.items() if any(w.get('actor') in names for w in s.get('who', []))]
        if not mine:
            continue
        # Un'azione permessa solo in una schermata irraggiungibile la segnala già WRN08.
        permitted = everywhere.union(*(allows[n] for n in mine))
        for e in prog:
            if e['class'] == 'Action' and e['name'] not in permitted and any(w.get('actor') == a['name'] for w in e.get('who', [])):
                r.add('WRN13', e['file'], e['line'], r.say('actionNowhere', name=a['name']), e['id'])
        starts = [n for n in mine if screens[n].get('initial')]
        if not starts:
            r.add('WRN08', a['file'], a['line'], r.say('noInitialScreen', name=a['name']), a['id'])
            continue
        seen, todo = set(starts), list(starts)
        while todo:
            for nx in edges.get(todo.pop(), ()):
                if nx not in seen:
                    seen.add(nx)
                    todo.append(nx)
        for n in mine:
            if n not in seen:
                s = screens[n]
                r.add('WRN08', s['file'], s['line'], r.say('screenUnreachable', name=a['name']), s['id'])


def _layouts(r, m, els, prog, w):
    screen_terms = _declared(m, 'Screen')
    screens = {e['name']: e for e in prog if e['class'] == 'Screen'}
    layouts = sorted({e['layout'] for e in els if e.get('layout')})
    for lay in layouts:
        windows = [e for e in els if e.get('layout') == lay and e['class'] == 'Window']
        covered = set()
        for win in windows:
            text = ' '.join(v.get('text', '') for v in win['clauses'].get('appliesTo', []))
            low = text.lower()
            if any(x.lower() in low for x in w.all_screens):
                covered |= set(screens)
            if w.about and w.about in text and any(x.lower() in low for x in w.screens_with_about):
                covered |= {n for n, s in screens.items() if s.get('about')}
            covered |= _cited([ref for ref in win.get('refs', []) if ref['in'] == 'appliesTo'], screen_terms, 'Screen')
        for n, s in sorted(screens.items()):
            if n not in covered:
                r.add('WRN09', s['file'], s['line'], r.say('noWindow', name=lay), s['id'])


def _reading(r, m, prog, w):
    """Funzionalità e Compiti: nomi che non esistono (ERR10), dichiarazioni incomplete (ERR20), elementi in più
    Funzionalità (ERR21) o in nessuna (WRN12)."""
    known = {cls: {e['name']: e for e in prog if e['class'] == cls} for cls in CITES.values()}
    actors = _declared(m, 'Actor')
    homes = {}
    for e in prog:
        if e['class'] not in READING:
            continue
        label = lambda prop: _label(w.lex, e['class'], prop) or prop  # noqa: E731
        for prop, cls in CITES.items():
            for x in e.get(prop, []):
                if x['name'] not in known[cls]:
                    r.add('ERR10', e['file'], x['line'], r.say(
                        'undefinedService' if cls == 'ExposedService' else 'undefinedName', cls=w.name(cls), label=label(prop),
                        name=x['name']), e['id'])
                elif e['class'] == 'Feature':
                    homes.setdefault((cls, x['name']), []).append((e, x['line']))
        if not any(e.get(prop) for prop in CITES):
            r.add('ERR20', e['file'], e['line'], r.say('citesNothing', cls=w.name(e['class'])), e['id'])
        if e['class'] != 'Task':
            continue
        for prop in ('for', 'result'):
            if not e['clauses'].get(prop):
                r.add('ERR20', e['file'], e['line'], r.say('taskWithout', label=label(prop)), e['id'])
        for x in e.get('who', []):
            if x.get('actor') not in actors:
                r.add('ERR10', e['file'], x['line'], r.say('undefinedActor', label=label('for'), name=x['text'].rstrip('.')), e['id'])
        if len(e.get('who', [])) > 1:
            r.add('ERR20', e['file'], e['who'][1]['line'], r.say('manyActors'), e['id'])
    for (cls, name), at in homes.items():
        for e, line in at[1:] if cls != 'Query' else ():
            if e is not at[0][0]:
                r.add('ERR21', e['file'], line, r.say('twoFeatures', name=name, other=at[0][0]['name']), e['id'])
    if not any(e['class'] == 'Feature' for e in prog):
        return
    reactions = list(known['Reaction'].values())
    sources = list(known['Action'].values()) + [x for x in reactions if ('Reaction', x['name']) in homes]
    provoked = facts.provoked(reactions, set().union(*[facts.facts_of(x) for x in sources]))
    for cls, els in known.items():
        for name, e in els.items():
            if (cls, name) in homes or e['id'] in provoked:
                continue
            if cls == 'Reaction' and not e.get('schedule') and not facts.trigger_of(e):
                continue  # la forma non dice che cosa la provoca: potrebbe essere un'azione
            r.add('WRN12', e['file'], e['line'], r.say('noFeature', cls=w.name(cls)), e['id'])


def _ordering(r, prog, w):
    by_file = {}
    for e in prog:
        by_file.setdefault(e['file'], []).append(e)
    for f, lst in by_file.items():
        top, last = -1, None
        for e in lst:
            if e['class'] not in TYPE_ORDER:
                continue
            k = TYPE_ORDER.index(e['class'])
            if k < top:
                r.add('FMT01', f, e['line'], r.say('typeOrder', a=e['name'], ka=w.name(e['class']), b=last['name'],
                                                    kb=w.name(last['class'])), e['id'])
            else:
                top, last = k, e
    for e in prog:
        order = CLAUSE_ORDER.get(e['class'])
        if not order:
            continue
        seq = sorted((v['line'], p) for p, vals in e['clauses'].items() if p in order for v in vals)
        idx = [order.index(p) for _, p in seq]
        if idx != sorted(idx):
            r.add('FMT02', e['file'], e['line'], r.say('clauseOrder', list=', '.join(p for _, p in seq)), e['id'])


def as_text(findings, lex):
    lines = []
    for f in findings:
        where = '%s:%s' % (f['file'], f['line']) if f['line'] else f['file']
        lines.append('%s %s %s' % (where, f['code'], f['message']))
    if findings:
        lines += ['', say(lex, 'check', 'why')] + ['%s %s' % (c, say(lex, 'why', c)[0]) for c in sorted({f['code'] for f in findings})] + ['']
    counts = {}
    for f in findings:
        counts[f['severity']] = counts.get(f['severity'], 0) + 1
    lines.append(say(lex, 'check', 'totals', errors=counts.get('error', 0), warnings=counts.get('warning', 0),
                     format=counts.get('format', 0)))
    return '\n'.join(lines) + '\n'
