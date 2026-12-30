"""I dati della mappa di un programma Concept Code: funzionalità, compiti, che cosa entra ed esce da ogni
componente, chi dipende da chi, che cosa è da rivedere. Tutto viene dal modello e dall'indice. La pagina la fa
mappage.py.
"""
import os
import re

from . import check, index
from .facts import facts_of, object_of, trigger_of
from .lexicon import read_text, say
from .model import (BL, F, READING, after, alt, classify_rule, condition_name, effect_parts, head_of, know, loose, named, parse_attribute,
                    rejection, adapt, stem_of, use_lexicon, without_names, words)

READING_CODES = {'ERR20', 'ERR21', 'WRN12'}  # segnalazioni del controllo su Funzionalità e Compiti


def _items(e, prop):
    for c in e.get('clauses', {}).get(prop, []):
        if c.get('text'):
            yield {'text': c['text'], 'line': c['line']}
        for it in c.get('items', []):
            yield {'text': it['text'], 'line': it['line']}


def _rejections(ex):
    """I messaggi di rifiuto che un esempio mostra."""
    out = [ex['rejected']] if ex.get('rejected') else []
    if ex.get('tableKind') == 'cases':
        for row in ex['table']['rows']:
            out += [m for m in map(check.rejected_message, row) if m]
    return [x for x in dict.fromkeys(out) if x is not True]


def _works(ex):
    """L'esempio mostra almeno un caso riuscito."""
    if ex.get('tableKind') == 'cases':
        return any(not any(map(check.rejected_message, row)) for row in ex['table']['rows'])
    return not ex.get('rejected')


def _screens(m, prog, queries, lex):
    out = {}
    said_of, said_after = BL + alt(words('Screen', 'result') + [lex['names']['Query']]), after(words('Screen', 'result'))
    for e in prog:
        if e['class'] != 'Screen':
            continue
        # Solo `il risultato dell'interrogazione X`: X da solo può essere una condizione con lo stesso nome.
        said = ' '.join(it['text'] for it in _items(e, 'shows'))
        shown = {q for q in queries if re.search(adapt(said_of + r'\s+') + named(q), said) or re.search(named(q) + adapt(r'\s+' + said_after), said)}
        out[e['name']] = {
            'id': e['id'], 'initial': bool(e.get('initial')),
            'who': [w['actor'] for w in e.get('who', []) if w.get('actor')],
            'goes': list(dict.fromkeys(a['target'] for a in e.get('allows', []) if a.get('kind') == 'Navigation')),
            'allows': [{'text': a['text'], 'line': a['line'], 'targets': a.get('targets', [])}
                       for a in e.get('allows', []) if a.get('kind') != 'Navigation'],
            'shows': sorted(shown)}
    # Ciò che è sempre disponibile vale come una voce di ogni schermata; per le azioni bastano quelle iniziali, le più vicine.
    who = {e['name']: {w.get('actor') for w in e.get('who', [])} for e in prog if e['class'] == 'Action'}
    commands = check.always_available(m, 'Action')
    for n, s in out.items():
        s['goes'] += sorted(x for x in check.always_available(m, 'Screen') if x in out and x != n and x not in s['goes'])
        for a in sorted(commands) if s['initial'] else ():
            if not s['who'] or who[a] & set(s['who']):
                s['allows'].append({'text': commands[a]['value'], 'line': commands[a]['line'], 'targets': [a]})
    return out


def _way(screens, actor, goal):
    """Il cammino più corto da una schermata iniziale dell'attore."""
    mine = {n for n, s in screens.items() if not actor or not s['who'] or actor in s['who']}
    queue = [[n] for n in screens if n in mine and screens[n]['initial']]
    seen = {p[0] for p in queue}
    while queue:
        path = queue.pop(0)
        if path[-1] == goal:
            return path
        for n in screens[path[-1]]['goes']:
            if n in mine and n not in seen:
                seen.add(n)
                queue.append(path + [n])
    return None


def _ways(screens, actor, name, query=False):
    out = []
    for n, s in screens.items():
        entry = next((a for a in s['allows'] if name in a['targets']), None)
        if entry or (query and name in s['shows']):
            way = _way(screens, actor, n)
            if way:
                out.append({'way': way, 'text': entry['text'] if entry else '',
                            'line': entry['line'] if entry else None})
    return sorted(out, key=lambda w: (len(w['way']), w['way']))


def build(m, root, lex):
    use_lexicon(lex)
    know(m)
    tell = lambda key, **values: say(lex, 'map', key, **values)  # noqa: E731
    why = lambda code: say(lex, 'why', code)  # noqa: E731
    root = os.path.abspath(root)
    ix = index.build(m, root, lex)
    prog = [e for e in m['elements'] if e['area'] == 'program']
    unnamed = without_names(m['elements'])
    by_id = {e['id']: e for e in m['elements']}
    of = lambda cls: [e for e in prog if e['class'] == cls]  # noqa: E731
    actions = {e['name']: e for e in of('Action')}
    queries = {e['name']: e for e in of('Query')}
    actors = [e['name'] for e in of('Actor')]
    screens = _screens(m, prog, set(queries), lex)
    gaps = []

    def gap(kind, text, why, file, line, element=None):
        gaps.append({'kind': kind, 'text': text, 'why': why[0], 'more': why[1], 'file': file, 'line': line, 'element': element})

    # Esempi: quali azioni eseguono e quali rifiuti mostrano, in qualunque elemento stiano.
    examples, shown = {}, {}
    for e in prog:
        for ex in e.get('examples', []):
            if not ex.get('executes'):
                continue
            msgs = _rejections(ex)
            item = {'name': ex['name'], 'element': e['id'], 'file': e['file'], 'line': ex['line'], 'rejects': msgs,
                    'works': _works(ex)}
            examples.setdefault(ex['executes'], []).append(item)
            for msg in msgs:
                shown.setdefault((ex['executes'], msg), []).append(item)

    # Regole che rifiutano, dichiarate fuori dalle azioni (concetti e moduli).
    rules = {}
    for e in prog:
        if e['class'] in ('Action', 'Screen'):
            continue
        for prop in ('attributes', 'rules'):
            for it in _items(e, prop):
                body, msg = rejection(it['text'])
                if msg is not None:
                    rules.setdefault(msg, []).append({'text': body, 'message': msg, 'line': it['line'],
                                                      'change': classify_rule(it['text']).get('constraintKind') == 'change',
                                                      'file': e['file'], 'element': e['id']})

    reactions = []
    for e in of('Reaction'):
        trig = next(_items(e, 'trigger'), None)
        reactions.append({'id': e['id'], 'name': e['name'], 'trigger': trig['text'] if trig else '', 'fact': trigger_of(e),
                          'schedule': e.get('schedule', ''),
                          'effects': [{'text': x['text'], 'line': x['line']} for x in e.get('effects', [])],
                          'facts': facts_of(e)})

    def consequences(facts):
        out, todo, seen = [], set(facts), set()
        while True:
            new = [r for r in reactions if r['fact'] in todo and r['id'] not in seen]
            if not new:
                return out
            for r in new:
                seen.add(r['id'])
                out.append(r['id'])
                todo |= r['facts']

    # Condizioni con un nome (`aperta`) e valori derivati (`Disponibilità`), definiti dalle regole.
    conditions = []
    for e in prog:
        for x in e.get('rules', []):
            if x.get('kind') == 'NamedCondition':
                term = condition_name(x['term'])
                conditions.append({'term': term, 'text': x['text'], 'file': e['file'], 'line': x['line'],
                                   'element': e['id'], 'words': [loose(w) for w in (x['subject'], term)], 'stem': stem_of(term)})
    for t in m['terms']:
        for d in t['definedBy']:
            src = next((it for it in _items(by_id.get(d['owner'], {}), 'rules') if it['line'] == d['line']), None)
            if d.get('derived') and src:
                conditions.append({'term': t['text'], 'text': src['text'], 'file': d['file'], 'line': d['line'],
                                   'element': d['owner'], 'words': [loose(t['text'])], 'stem': stem_of(t['text'])})

    by_stem, heard = {}, {}
    for k, c in enumerate(conditions):
        by_stem.setdefault(c.pop('stem'), []).append((k, c))

    def told(text):
        """Le condizioni con un nome che il testo cita. Lo stesso testo si chiede molte volte."""
        if text not in heard:
            said = unnamed(text)
            some = sorted((x for r, cs in by_stem.items() if r in said for x in cs), key=lambda x: x[0])
            heard[text] = [c for _, c in some if all(w.search(said) for w in c['words'])]
        return heard[text]

    def meanings(texts):
        """Le definizioni che servono a capire quei testi, comprese quelle citate dalle definizioni."""
        out, todo = [], list(texts)
        while todo:
            for c in told(todo.pop(0)):
                if c not in out:
                    out.append(c)
                    todo.append(c['text'])
        return [{k: v for k, v in c.items() if k != 'words'} for c in out]

    acts = {}
    for name, e in actions.items():
        inputs = []
        for it in _items(e, 'requires'):
            a = parse_attribute(it['text'])
            inputs.append({'text': rejection(it['text'])[0], 'line': it['line'], 'message': a.get('rejectionMessage')})
        checks = [{'text': p['condition'], 'line': p['line'], 'message': p.get('rejectionMessage')}
                  for p in e.get('preconditions', []) if 'condition' in p]
        # Un ingresso con messaggio compare una volta sola, fra gli ingressi.
        lines = {i['line'] for i in inputs}
        checks = [c for c in checks if c['line'] not in lines]
        own = {c['message'] for c in inputs + checks}
        for c in inputs + checks:
            c['file'], c['element'] = e['file'], e['id']
            c['examples'] = shown.get((name, c['message']), []) if c['message'] else []
        inherited = []
        for (who, msg), exs in shown.items():
            if who == name and msg not in own:
                found = rules.get(msg, [])
                if len(found) > 1:
                    # Lo stesso messaggio per chi modifica e per chi elimina: conta che cosa fa l'azione.
                    sets = any(x.get('kind') == 'Set' for x in e.get('effects', []))
                    found = [r for r in found if r['change'] == sets] or found
                inherited += [dict(r, examples=exs) for r in found]
        for c in inputs + checks + inherited:
            c['means'] = [x for x in meanings([c['text']]) if (x['file'], x['line']) != (c['file'], c['line'])]
        said = [c['text'] for c in checks + inherited] + [x['text'] for x in e.get('effects', [])]
        acts[name] = {
            'id': e['id'], 'inputs': inputs, 'checks': checks, 'inherited': inherited,
            'effects': [{'text': x['text'], 'line': x['line']} for x in e.get('effects', [])],
            'returns': [x['text'] for x in _items(e, 'returns')],
            'reactions': consequences(facts_of(e)), 'examples': examples.get(name, []),
            'conditions': meanings(said),
            'who': [w['actor'] for w in e.get('who', []) if w.get('actor')]}

    # Il grafo: che cosa entra in ogni azione e interrogazione (le informazioni che servono) e che cosa ne esce.
    nouns = [(loose(e['name']), [e['id']]) for e in of('Concept')]
    for e in of('Value'):
        # Un valore non si conserva da sé: chi usa una Corsa usa l'Allenamento di cui è fatta.
        made = [u['element'] for u in ix['elements'][e['id']]['uses']
                if 'attributes' in u['in'] and u['element'].startswith('Concept:')]
        nouns.append((loose(e['name']), made))
    outside = [(loose(e['name']), [e['id']]) for e in of('ExternalSystem')]

    cites = {}  # testo -> elementi, per `mentions`: lo stesso testo si chiede molte volte

    def mentions(text, among=nouns):
        # I sistemi esterni si cercano proprio per nome.
        if (text, among is nouns) not in cites:
            said = re.sub(r'"[^"]*"', '""', unnamed(text) if among is nouns else text)
            hits = [(h.start(), i) for rx, ids in among for h in [rx.search(said)] if h for i in ids]
            cites[text, among is nouns] = list(dict.fromkeys(i for _, i in sorted(hits)))
        return list(cites[text, among is nouns])

    def chief(text):
        """Il concetto di cui il testo parla: `the Neighbor of the Loan`, `借用记录的邻居`."""
        text = re.sub(r'"[^"]*"', lambda q: '"%s"' % (' ' * (len(q.group()) - 2)), unnamed(text))
        hits = sorted(((h.start(), h.end(), ids) for rx, ids in nouns if ids for h in [rx.search(text)] if h), key=lambda h: h[0])
        return head_of(text, hits)[2][:1] if hits else []

    messages = of('Message')

    def message_data(e):
        """I dati che i messaggi inviati mostrano: `{Titolo del Libro della Copia}`."""
        for x in e.get('effects', []):
            for msg in messages if x.get('kind') == 'Send' else []:
                if re.search(named(msg['name']), x['text']):
                    for p in ('subject', 'text'):
                        for it in _items(msg, p):
                            for part in re.findall(r'\{([^}]*)\}', it['text']):
                                yield {'text': part, 'line': it['line'], 'element': msg['id']}

    def reads(needed, effects, written, own):
        out = {}

        def add(ids, src, via=None):
            for i in ids:
                why = {'text': src['text'], 'line': src['line'], 'element': src['element'], 'via': via}
                if why not in out.setdefault(i, []):
                    out[i].append(why)
        for src in needed + effects:
            direct = mentions(src['text'])
            if src in effects:
                direct = [i for i in direct if i not in written]
            if not src.get('input'):
                direct = [i for i in direct if i not in own]
            add(direct, src)
            for c in meanings([src['text']]):
                add([i for i in mentions(c['text']) if i not in own], src, c['term'])
        return [{'id': i, 'why': out[i]} for i in ix['elements'] if i in out]

    HOW = {'Create': 'crea', 'Delete': 'elimina', 'Set': 'cambia'}

    def writes(e, auto=None):
        out = []
        for x in e.get('effects', []):
            ids = []
            if x.get('kind') in ('Create', 'Delete'):
                ids = ['Concept:%s' % object_of(e, x, 'effects')]
            elif x.get('kind') == 'Set':
                ids = chief(effect_parts(x['text'])[0])
            out += [{'id': i, 'how': HOW[x['kind']], 'auto': auto, 'line': x['line'], 'element': e['id']}
                    for i in ids if i in by_id]
            out += [{'id': i, 'how': 'usa', 'auto': auto, 'line': x['line'], 'element': e['id']}
                    for i in mentions(x['text'], outside)]
            if x.get('kind') == 'Send':
                # `si invia al Socio del Prestito`: il destinatario è il primo concetto dopo il verbo, se è un attore.
                to = chief(effect_parts(x['text'])[1]) or chief(x['text'])
                out += [{'id': 'Actor:' + a, 'how': 'avvisa', 'auto': auto, 'line': x['line'], 'element': e['id']}
                        for a, same in identity.items() if same & set(to)]
        return out

    identity = {e['name']: {i for it in _items(e, 'is') for i in mentions(it['text'])} for e in of('Actor')}
    flows = {}
    for name, e in actions.items():
        a = acts[name]
        out = writes(e) + [w for i in a['reactions'] for w in writes(by_id[i], i)]
        own = set().union(*[identity.get(w, set()) for w in a['who']]) if a['who'] else set()
        needed = [dict(c, input=True) for c in a['inputs']] + a['checks'] + a['inherited'] + list(message_data(e))
        effects = [dict(x, element=e['id']) for x in a['effects']]
        flows['a:' + name] = {'reads': reads(needed, effects, {w['id'] for w in out}, own), 'writes': out, 'who': a['who']}
    for name, e in queries.items():
        who = [w['actor'] for w in e.get('who', []) if w.get('actor')]
        own = set().union(*[identity.get(w, set()) for w in who]) if who else set()
        said = [dict(it, element=e['id']) for p in ('receives', 'lists', 'orderedBy', 'forEach') for it in _items(e, p)]
        flows['q:' + name] = {'reads': reads(said, [], set(), own), 'writes': [], 'who': who}

    for r in reactions:
        e = by_id[r['id']]
        out = writes(e, r['id'])
        needed = [dict(it, element=e['id']) for it in _items(e, 'trigger')] + list(message_data(e))
        if e.get('forEachOf'):
            needed.append({'text': e['forEachOf'], 'line': e['clauses']['forEach'][0]['line'], 'element': e['id']})
        effects = [dict(x, element=e['id']) for x in r['effects']]
        # Che cosa la fa scattare: le azioni e le reazioni che producono quel fatto, oppure il tempo.
        cause = ['a:' + n for n, x in actions.items() if r['fact'] and r['fact'] in facts_of(x)]
        cause += ['r:' + x['name'] for x in reactions if r['fact'] and r['fact'] in x['facts'] and x is not r]
        if r['schedule']:
            cause.append('t:')
        flows['r:' + r['name']] = {'reads': reads(needed, effects, {w['id'] for w in out}, set()), 'writes': out,
                                   'who': [], 'cause': cause}

    services = {e['name']: e for e in of('ExposedService')}
    for name, e in services.items():
        said = [dict(it, element=e['id']) for p in ('receives', 'responds') for it in _items(e, p)]
        flows['s:' + name] = {'reads': reads(said, [], set(), set()), 'writes': [],
                              'who': [w['actor'] for w in e.get('who', []) if w.get('actor') in actors]}

    known = {'queries': queries, 'actions': actions, 'reactions': {e['name']: e for e in of('Reaction')}, 'services': services}

    def reading(e, result):
        """Una Funzionalità o un Compito, con i soli nomi che esistono: gli altri li segnala il controllo."""
        return dict({k: [x['name'] for x in e.get(k, []) if x['name'] in known[k]] for k in known},
                    id=e['id'], name=e['name'], file=e['file'], line=e['line'], result=' '.join((result or '').split()),
                    actor=next((w['actor'] for w in e.get('who', []) if w.get('actor')), ''))

    def group(name, result, **cited):
        """Un gruppo che il programma non dichiara."""
        return dict({k: cited.get(k, []) for k in known}, id=None, name=name, file=None, line=None, result=result, actor='')

    features = [reading(e, e.get('description')) for e in of('Feature')]
    tasks = [reading(e, e.get('result')) for e in of('Task')]
    declared = bool(features)
    lost = {k: [n for n in known[k] if not any(n in t[k] for t in tasks)] for k in ('actions', 'queries')}
    for a in actors:
        mine = [n for n in lost['actions'] if a in acts[n]['who']]
        mine_q = [n for n in lost['queries'] if a in flows['q:' + n]['who']]
        if mine or mine_q:
            tasks.append(dict(group(tell('otherActions' if of('Task') else 'allActions'), tell('noTask'),
                                    actions=mine, queries=mine_q), actor=a, loose=True))
    concepts = [e['id'] for e in of('Concept')]

    def host(t):
        """Una funzionalità contiene le reazioni che cita e quelle che ne conseguono."""
        cited = t['reactions']
        made = [facts_of(actions[n]) for n in t['actions']] + [facts_of(known['reactions'][n]) for n in cited]
        ids = consequences(set().union(*made))
        t['reactions'] = [n for n, e in known['reactions'].items() if e['id'] in ids or n in cited]

    if declared:
        for t in features:
            host(t)
        rest = {k: [n for n in known[k] if not any(n in t[k] for t in features)] for k in known}
        if any(rest.values()):
            features.append(dict(group(tell('noFeature'), tell('noFeatureText'), **rest), loose=True))
    else:
        # Un programma che non ne dichiara: al loro posto i moduli.
        for mod in (m['program'] or {}).get('modules', []):
            t = group(mod['name'], mod.get('summary', ''), **{k: [n for n, e in known[k].items() if e['module'] == mod['name']]
                                                              for k in known if k != 'reactions'})
            host(t)
            features.append(t)
        for t in features:
            # Una reazione che nessuna azione fa scattare sta nel modulo che la dichiara.
            t['reactions'] += [n for n, e in known['reactions'].items() if e['module'] == t['name']
                               and not any(n in x['reactions'] for x in features)]
        features[:] = [t for t in features if any(t[k] for k in known)]
    touched = {n: {u['element'] for u in ix['elements'][e['id']]['uses'] if 'effects' in u['in']} for n, e in actions.items()}
    findings = check.check(m, lex)
    nowhere = {f['element'] for f in findings if f['code'] == 'WRN13'}
    for t in features + tasks:
        t['steps'] = [{'action': n, 'ways': _ways(screens, t['actor'], n)} for n in t['actions']]
        t['reads'] = [{'query': n, 'id': queries[n]['id'], 'ways': _ways(screens, t['actor'], n, True),
                       'text': ix['elements'][queries[n]['id']]['summary']
                       or ' '.join(x['text'] for x in _items(queries[n], 'lists'))} for n in t['queries']]
        t['concepts'] = [c for c in concepts if any(c in touched[n] for n in t['actions'])]
        t['actors'] = [a for a in actors if any(a in acts[n]['who'] for n in t['actions'])
                       or any(a == w.get('actor') for n in t['queries'] for w in queries[n].get('who', []))]
        for s in t['steps'] if t in tasks else []:
            if not s['ways'] and actions[s['action']]['id'] not in nowhere:
                e = actions[s['action']]
                gap('schermata', tell('unreachable', action=s['action'], actor=t['actor']),
                    why('unreachable'), e['file'], e['line'], e['id'])
    for name, a in acts.items():
        for c in a['inputs'] + a['checks']:
            if c['message'] and not c['examples']:
                gap('esempio', tell('notShown', action=name, text=c['message']), why('WRN10'),
                    c['file'], c['line'], a['id'])
    for f in findings:
        if f['code'] != 'WRN10':  # già fra i rifiuti senza esempio
            about = (f.get('element') or '').split(':', 1)[0] in READING or f['code'] in READING_CODES
            gap('compito' if about else 'controllo', '%s: %s' % (f['code'], f['message']), why(f['code']),
                f['file'], f['line'], f.get('element'))

    # Chi dipende da una condizione o da una regola: l'indice segue i termini con la maiuscola, non `aperta`.
    leans, means = {}, {}
    for e in prog:
        if e['class'] in READING:
            continue
        texts = [it['text'] for p in e.get('clauses', {}) for it in _items(e, p)]
        means[e['id']] = [c for c in meanings(texts) if c['element'] != e['id']]
        for c in means[e['id']]:
            leans.setdefault(c['element'], {}).setdefault((c['line'], c['term']), []).append(e['id'])
    for a in acts.values():
        for r in a['inherited']:
            leans.setdefault(r['element'], {}).setdefault((r['line'], tell('quote', text=r['message'])), []).append(a['id'])

    kinds = {v['class']: k for k, v in lex.get('declarations', {}).items()}
    texts = {f: read_text(os.path.join(root, f)).split('\n') for f in sorted({e['file'] for e in ix['elements'].values()})}
    elements = {}
    for i, e in ix['elements'].items():
        elements[i] = {
            'kind': kinds.get(e['class'], e['class']), 'class': e['class'], 'name': e['name'], 'file': e['file'],
            'line': e['line'], 'module': e['module'], 'summary': ' '.join((by_id[i].get('description') or '').split()),
            'source': texts[e['file']][e['line'] - 1:e['endLine']],
            'uses': [u['element'] for u in e['uses'] if u['in'] != ['example']],
            'usedBy': [{'id': u['element'], 'lines': u['lines']} for u in e['usedBy'] if u['in'] != ['example']
                       and ix['elements'][u['element']]['class'] not in READING],
            'rules': [{'line': k[0], 'term': k[1], 'users': v} for k, v in sorted(leans.get(i, {}).items())],
            'means': means.get(i, []),
            'tried': [u['element'] for u in e['usedBy'] if u['in'] == ['example']]}
    p = m['program'] or {}
    return {
        'program': {k: p.get(k) for k in ('name', 'version', 'intent', 'outOfScope', 'modules', 'knownProfiles', 'line')},
        'actors': [{'name': e['name'], 'id': e['id'], 'text': elements[e['id']]['summary']} for e in of('Actor')],
        'brief': ' '.join(next((e.get('description') or '' for e in of('Program')), '').split()), 'features': features, 'tasks': tasks, 'declared': declared, 'actions': acts, 'flows': flows, 'screens': screens,
        'reactions': [{k: v for k, v in r.items() if k not in ('fact', 'facts')} for r in reactions],
        'services': [{'id': e['id'], 'name': n, 'for': ' '.join(x['text'] for x in _items(e, 'for')).rstrip('.')}
                     for n, e in services.items()],
        'concepts': concepts, 'external': [e['id'] for e in of('ExternalSystem')],
        'elements': elements, 'gaps': gaps}
