"""Mappa di un programma Concept Code: una pagina HTML da esplorare con lo zoom, come uno schema elettrico.

Mette su un piano solo i dati di map.py: attori, ingressi (schermate, tempo, altri sistemi),
componenti (azioni, interrogazioni, reazioni, servizi) raccolti per funzionalità, informazioni con i loro dati
(dataflow.py) e uscite. Disposizione e percorsi li calcola la pagina (map.html). La pagina è un derivato:
stesso programma, stessa pagina. Con una revisione git (`since`) dice anche che cosa è cambiato da allora.
"""
import json
import os
import re

from . import check, dataflow, diff, map as conceptmap, model, settings
from .lexicon import LANGUAGES, read_text, say
from .model import BL, NL, after, alt, loose, named, rejected_message, adapt, words

TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'map.html')
SHARED = os.path.join(os.path.dirname(TEMPLATE), 'shared.js')  # ciò che Atlas e la home hanno in comune
PREFIX = {'Action': 'a:', 'Query': 'q:', 'Reaction': 'r:', 'ExposedService': 's:'}
# Le clausole che dicono che cosa entra; le altre stanno a destra, con ciò che esce.
LEFT = {'requires', 'preconditions', 'receives', 'trigger', 'attributes', 'shows', 'is', 'values'}
SKIP = {'for', 'who', 'about', 'uses', 'initial'}


def _clauses(e):
    out = []
    for prop, blocks in e.get('clauses', {}).items():
        if prop in SKIP:
            continue
        for c in blocks:
            items = ([c['text']] if c.get('text') else []) + [i['text'] for i in c.get('items', [])]
            if items:
                out.append({'head': c.get('label', ''), 'items': items, 'side': 0 if prop in LEFT else 1})
    return out


def _examples(m, d, nodes):
    """Gli esempi come strade: chi parte, quale componente prova e, caso per caso, il controllo che lo ferma.

    Un procedimento non è sullo schema: i suoi esempi (`Calcola multa`) non hanno una strada.
    """
    out = []
    actors = [a['name'] for a in d['actors']]
    executes, silent = adapt(r'\s%s\s' % alt(words('Example', 'executes'))), alt(words('Example', 'nothingSent'))
    way = words('Example', 'sameAs')[0]
    same = lambda name: name + way.lstrip('… ') if way.startswith('…') else '%s %s' % (way, name)  # noqa: E731
    for e in m['elements']:
        for ex in e.get('examples', []) if e['area'] == 'program' else []:
            part = next((p + ex['executes'] for p in ('a:', 'q:') if ex.get('executes') and p + ex['executes'] in nodes),
                        PREFIX.get(e['class'], '-') + e['name'])
            if part not in nodes:
                continue
            when, given = ex.get('when', ''), [g['text'] for g in ex.get('given', [])]
            if ex.get('givenFrom'):
                given.insert(0, same(ex['givenFrom']))
            runs = [{'label': '', 'given': given, 'when': when, 'then': [t['text'] for t in ex.get('then', [])]}]
            if ex.get('tableKind') == 'cases':
                head, runs = ex['table']['header'], []
                for row in ex['table']['rows']:
                    values = dict(zip(head[:-1], row))
                    fill = lambda t: re.sub(r'<([^>]+)>', lambda h: values.get(h.group(1), h.group()), t)  # noqa: E731,B023
                    runs.append({'label': ', '.join('%s %s' % v for v in values.items()), 'given': [fill(t) for t in given],
                                 'when': fill(when), 'then': [row[-1]]})
            elif 'table' in ex:
                runs[0]['table'] = [ex['table']['header']] + ex['table']['rows']
            stops = nodes[part].get('stops', [])
            for r in runs:
                said = next((x for x in map(rejected_message, r['then']) if x is not None), None)
                r['rejected'] = said
                # -1: rifiutata, ma il programma non dice con quale controllo (un ingresso non valido senza messaggio).
                r['stop'] = None if said is None else next((k for k, s in enumerate(stops) if s['message'] == said), -1)
                r['silent'] = bool(r['then']) and all(re.match(silent, t) for t in r['then'])
            who = re.split(executes, when, maxsplit=1)[0] if re.search(executes, when) else ''
            if not who and ex.get('executes'):
                # `ein Mitglied Werkzeug ausleihen … ausführt`: chi esegue sta prima del nome dell'azione.
                who = when[:max(when.find(ex['executes']), 0)]
            out.append({'name': ex['name'], 'part': part, 'file': e['file'], 'line': ex['line'], 'runs': runs,
                        'actor': next(('Actor:' + a for a in actors if re.search(named(a), who)), None)})
    return out


def _elements(d, nodes, features, tasks):
    """Tutti gli elementi del programma, con il posto della pagina in cui si vedono (`to`): un nodo, una
    funzionalità, un compito, l'inizio; oppure sé stessi, se sullo schema non ci sono (moduli, procedimenti, messaggi)."""
    place = {f['element']: f['id'] for f in features if f['parts']}
    place.update({t['element']: 'compito:%d' % k for k, t in enumerate(tasks)})
    out = {}
    for i, e in d['elements'].items():
        node = PREFIX[e['class']] + e['name'] if e['class'] in PREFIX else i
        to = '' if e['class'] == 'Program' else node if node in nodes else place.get(i, i)
        out[i] = {'name': e['name'], 'kind': e['kind'].lower(), 'module': e['module'], 'to': to,
                  'file': e['file'], 'line': e['line'], 'source': e['source'],
                  'usedBy': [u['id'] for u in e['usedBy']], 'rules': e['rules'], 'means': e['means']}
        if e['class'] == 'Action':
            # Un'azione che cambia può far scattare altro, o non farlo più.
            out[i]['usedBy'] += [r for r in d['actions'][e['name']]['reactions'] if r not in out[i]['usedBy']]
        if to == i and i not in nodes:
            out[i].update(uses=e['uses'], text=e['summary'])
    return out


def changes(m, root, lex, since):
    """Che cosa è cambiato dalla revisione git `since`, elemento per elemento, con le parole del programma."""
    tmp, old_root = diff.at(root, since)
    with tmp:
        if not os.path.isfile(os.path.join(old_root, 'concept.md')):
            raise RuntimeError(say(lex, 'diff', 'noProgram', x=since))
        found = diff.compare(model.parse_project(old_root), m, old_root, root, lex)['changes']
    kind_of, clause = diff.namer(lex)
    short = lambda p, k: [diff._short(x) for x in p.get(k, [])]  # noqa: E731
    return [{'kind': c['kind'], 'element': c['element'], 'name': c['name'], 'what': kind_of(c['class']).lower(),
             'file': c['file'], 'line': c['line'], 'was': c['from'].split(':', 1)[1] if 'from' in c else '',
             'movedFrom': c.get('movedFrom', ''), 'reading': c.get('normative') is False, 'impact': c.get('impact', []),
             'props': [{'label': clause(c['class'], p['property']).strip('# :：'), 'removed': short(p, 'removed'), 'added': short(p, 'added'),
                        'changed': [[diff._short(x['from']), diff._short(x['to'])] for x in p.get('changed', [])],
                        'reordered': bool(p.get('reordered'))} for p in c.get('properties', [])]} for c in found]


def _modules(d, order, nodes, features, wires):
    """I moduli sopra le funzionalità: di ognuno, le funzionalità, le informazioni e le schermate che raccoglie.

    Una funzionalità sta nel modulo che la dichiara, se il programma le dichiara in più moduli; altrimenti in quello
    che ha più suoi componenti. Una schermata sta con i componenti che avvia, o che mostra; a parità, prima chi viene
    prima nel programma."""
    of = lambda i: d['elements'].get(i, {}).get('module')  # noqa: E731
    element = {n: next(c + ':' + n[2:] for c, p in PREFIX.items() if n.startswith(p)) for n in nodes if nodes[n]['col'] == 'part'}
    rank = {n: k for k, n in enumerate(order)}
    most = lambda names: max(sorted(set(names), key=lambda n: rank[n]), key=names.count, default=None)  # noqa: E731
    known = lambda names: [n for n in names if n in rank]  # noqa: E731
    features = [f for f in features if f['parts']]
    split = d['declared'] and len({of(f['element']) for f in features if f['element']}) > 1
    place, out = {}, {n: {'name': n, 'element': 'Module:' + n, 'features': [], 'infos': [], 'screens': []} for n in order}

    def put(kind, i, module):
        if module in out:
            out[module][kind].append(i)

    for f in features:
        own = f['name'] if not d['declared'] else of(f['element']) if split else None
        home = own if own in rank else most(known([of(element[p]) for p in f['parts']])) if f['element'] else None
        place.update((p, home) for p in f['parts'])
        put('features', f['id'], home)
        for p in f['parts']:
            if home and of(element[p]) not in (home, None):
                nodes[p]['written'] = of(element[p])  # sta qui, ma è scritto in un altro modulo
    for i in d['concepts']:
        put('infos', i, of(i))
    for s in d['screens'].values():
        near = lambda kind, a, b: known([place.get(w[b]) for w in wires if w['kind'] == kind and w[a] == s['id']])  # noqa: E731,B023
        put('screens', s['id'], most(near('cmd', 'from', 'to') or near('show', 'to', 'from')
                                     or known([of(w['from']) for w in wires if w['kind'] == 'direct' and w['to'] == s['id']])))
    out = [x for x in out.values() if x['features'] or x['infos'] or x['screens']]
    return out if len(out) > 1 else []


def build(m, root, lex, since=None):
    d = conceptmap.build(m, root, lex)
    tell = lambda key: say(lex, 'map', key)  # noqa: E731
    by_id = {e['id']: e for e in m['elements']}
    els = d['elements']
    nodes, wires = {}, {}

    def node(i, col, kind, name, element=None, **more):
        e = els.get(element or '', {})
        nodes[i] = dict({'id': i, 'col': col, 'kind': kind, 'name': name, 'text': e.get('summary', ''),
                         'file': e.get('file'), 'line': e.get('line'),
                         'clauses': _clauses(by_id[element]) if element in by_id else [], 'who': []}, **more)

    def wire(a, b, kind, text='', element=None, line=None, how=''):
        if a not in nodes or b not in nodes:
            return
        w = wires.setdefault((a, b, kind), {'from': a, 'to': b, 'kind': kind, 'why': [], 'how': []})
        why = {'text': text, 'file': els.get(element or '', {}).get('file'), 'line': line}
        if text and why not in w['why']:
            w['why'].append(why)
        if how and how not in w['how']:
            w['how'].append(how)

    for a in d['actors']:
        node(a['id'], 'actor', 'attore', a['name'], a['id'])
    for n, s in d['screens'].items():
        node(s['id'], 'entry', 'schermata', n, s['id'], who=s['who'], initial=s['initial'])
    # I componenti, ognuno nella prima funzionalità che lo cita.
    kinds = (('actions', 'a:', 'azione'), ('queries', 'q:', 'interrogazione'), ('reactions', 'r:', 'reazione'),
             ('services', 's:', 'servizio'))
    features = []
    for k, f in enumerate(d['features']):
        mine = []
        for key, prefix, kind in kinds:
            for n in f[key]:
                if prefix + n not in nodes:
                    element = next(c + ':' + n for c, p in PREFIX.items() if p == prefix)
                    node(prefix + n, 'part', kind, n, element, feature=k, who=d['flows'][prefix + n]['who'])
                    mine.append(prefix + n)
        features.append({'id': 'f:%d' % k, 'element': f['id'], 'name': f['name'], 'text': f['result'], 'file': f['file'], 'line': f['line'],
                         'parts': mine})
    for i in d['concepts']:
        node(i, 'info', 'informazione', els[i]['name'], i)
    for i in d['external']:
        node(i, 'exit', 'sistema esterno', els[i]['name'], i)
    if any('t:' in f.get('cause', []) for f in d['flows'].values()):
        node('t:', 'entry', 'tempo', tell('clock'), text=tell('clockText'))
    for s in d['services']:
        node('other:', 'entry', 'altri sistemi', tell('others'), text=s['for'])

    # Comandi sempre disponibili: un filo solo, dall'attore alla schermata o da una sua schermata iniziale all'azione.
    program = next((e['id'] for e in m['elements'] if e['class'] == 'Program'), None)
    for n, c in sorted(check.always_available(m, 'Screen').items()):
        s = d['screens'].get(n)
        for a in s['who'] if s and not s['initial'] else ():
            wire('Actor:' + a, s['id'], 'start', c['value'], program, c['line'])
    for n, c in sorted(check.always_available(m, 'Action').items()):
        for s in d['screens'].values():
            if s['initial'] and any(n in x['targets'] and x['line'] == c['line'] and x['text'] == c['value'] for x in s['allows']):
                wire(s['id'], 'a:' + n, 'cmd', c['value'], program, c['line'])

    names = sorted(d['screens'], key=len, reverse=True)
    scope, result = adapt(BL + alt(words('Screen', 'scope'))), adapt(BL + alt(words('Screen', 'result')) + r'\s+(.+)')
    scope_after = adapt(after(words('Screen', 'scope')))  # `貸出ごとに返却`: qui stanno dopo
    result_after = adapt(r'^(.+?)\s*' + after(words('Screen', 'result')))  # `我的借用的结果`
    for n, s in d['screens'].items():
        e = by_id[s['id']]
        if s['initial']:
            for a in s['who'] or [a['name'] for a in d['actors']]:
                wire('Actor:' + a, s['id'], 'start', tell('initialScreen'), s['id'], s and els[s['id']]['line'])
        for a in e.get('allows', []):
            # `Scheda socio del Socio di ciascun Prestito`: vale il nome di schermata più lungo con cui comincia.
            goal = a.get('target') if a.get('kind') == 'Navigation' else None
            to = next((x for x in names if goal and re.match(adapt(re.escape(x) + NL), goal)), None)
            if to:
                wire(s['id'], d['screens'][to]['id'], 'nav', a['text'], s['id'], a['line'])
            if not goal:
                # Fanno partire qualcosa solo i nomi prima di `per ciascun…`, `del risultato di…`.
                said = re.split(scope_after, re.split(scope, a['text'])[0])[-1]
                for t in a.get('targets', []):
                    for p in ('a:', 'q:'):
                        if p + t in nodes and t in said:
                            wire(s['id'], p + t, 'cmd', a['text'], s['id'], a['line'])
        named = [(loose(els[i]['name']), i) for i in d['concepts']]
        for it in conceptmap._items(e, 'shows'):
            res, last = re.search(result, it['text']), re.search(result_after, it['text'])
            if res or last:
                for p in ('a:', 'q:'):
                    hit = max((x for x in nodes if x.startswith(p) and (res and res.group(1).startswith(x[2:])
                                                                        or last and last.group(1).endswith(x[2:]))), key=len, default=None)
                    if hit:
                        wire(hit, s['id'], 'show', it['text'], s['id'], it['line'])
                        break
                continue
            text = re.sub(r'"[^"]*"', '""', it['text'])
            for rx, i in named:
                if rx.search(text):
                    wire(i, s['id'], 'direct', it['text'], s['id'], it['line'])

    for i, f in d['flows'].items():
        for r in f['reads']:
            for w in r['why']:
                wire(r['id'], i, 'read', w['text'], w['element'], w['line'])
        for w in f['writes']:
            if w['auto'] and w['element'] != by_id.get(w['auto'], {}).get('id'):
                continue
            src = i if not w['auto'] else 'r:' + els[w['auto']]['name']
            if src != i:
                continue  # l'effetto è della reazione: il filo parte da lì
            text = next((x['text'] for x in by_id[w['element']].get('effects', []) if x['line'] == w['line']), '')
            to, kind = w['id'], 'write'
            if w['how'] in ('usa', 'avvisa'):
                # L'avviso torna all'attore: un nodo solo per chi usa il sistema e ne riceve i messaggi.
                kind = 'notify' if w['how'] == 'avvisa' else 'out'
                # `si invia al Socio, tramite Posta`: all'attore il messaggio arriva dal sistema esterno.
                through = [x['id'] for x in f['writes'] if x['how'] == 'usa' and x['line'] == w['line']
                           and x['element'] == w['element']] if kind == 'notify' else []
                for system in through:
                    wire(system, to, kind, text, w['element'], w['line'], w['how'])
                    via = wires[(system, to, kind)].setdefault('via', [])
                    if src not in via:
                        via.append(src)
                if through:
                    continue
            wire(src, to, kind, text, w['element'], w['line'], w['how'])
        for c in f.get('cause', []):
            wire(c, i, 'cmd' if c == 't:' else 'cause', by_id['Reaction:' + i[2:]].get('schedule') or
                 next((x['text'] for x in conceptmap._items(by_id['Reaction:' + i[2:]], 'trigger')), ''),
                 'Reaction:' + i[2:], els['Reaction:' + i[2:]]['line'])
        if i.startswith('s:'):
            wire('other:', i, 'cmd', tell('request'), 'ExposedService:' + i[2:], els['ExposedService:' + i[2:]]['line'])
            wire(i, 'other:', 'show', tell('response'), 'ExposedService:' + i[2:], els['ExposedService:' + i[2:]]['line'])

    for n, a in d['actions'].items():
        # `phase`: prima gli ingressi, poi le precondizioni in ordine, infine i vincoli, dopo gli effetti.
        nodes['a:' + n]['stops'] = [dict({k: c[k] for k in ('text', 'message', 'file', 'line', 'means')}, phase=phase)
                                    for phase, key in enumerate(('inputs', 'checks', 'inherited')) for c in a[key] if c['message']]
    data, uses = dataflow.build(m, d)
    whole = {}
    for u in uses:
        c, part = u['data'].split('#')[0], u['part']
        kind = 'write' if u['role'] in ('crea', 'cambia') else 'direct' if part.startswith('Screen:') else 'read'
        a, b = (part, c) if kind == 'write' else (c, part)
        if part not in nodes:
            continue
        whole.setdefault((a, b, kind), []).append(u)
        w = wires.setdefault((a, b, kind, u['data']), {'from': a, 'to': b, 'kind': kind, 'data': u['data'], 'why': [], 'how': [],
                                                       'src': []})
        w['src'] += [x for x in u['from'] if x not in w['src']]
        if u['role'] not in w['how']:
            w['how'].append(u['role'])
        why = {'text': u['text'], 'file': u['file'], 'line': u['line'], 'role': u['role']}
        if why not in w['why']:
            w['why'].append(why)
    # Dove si sa quale dato, il filo del concetto intero non serve più; resta per ciò che si elimina.
    for k in whole:
        if k in wires:
            wires[k]['how'] = [h for h in wires[k]['how'] if h == 'elimina']
            if not wires[k]['how']:
                del wires[k]

    modules = _modules(d, [x['name'] for x in d['program']['modules'] or [] if 'Module:' + x['name'] in els], nodes, features,
                       list(wires.values()))
    tasks = [{'name': t['name'], 'element': t['id'], 'actor': t['actor'], 'text': t['result'],
              'parts': ['a:' + x for x in t['actions']] + ['q:' + x for x in t['queries']] + ['r:' + x for x in t['reactions']]}
             for t in d['tasks']]
    return {'lang': LANGUAGES[lex['language']], 'settingsWords': lex['messages']['settings'], 'words': lex['messages']['page'], 'name': d['program']['name'], 'version': d['program']['version'], 'brief': d['brief'],
            'intent': d['program']['intent'] or '', 'outOfScope': d['program']['outOfScope'] or [],
            'profiles': d['program']['knownProfiles'] or [], 'declared': d['declared'], 'gaps': d['gaps'],
            'elements': _elements(d, nodes, features, tasks),
            'nodes': list(nodes.values()), 'wires': list(wires.values()), 'features': [f for f in features if f['parts']],
            'modules': modules, 'tasks': tasks, 'data': data, 'examples': _examples(m, d, nodes),
            'since': since, 'changes': changes(m, root, lex, since) if since is not None else None}


def safe(data):
    """I dati di una pagina, da mettere in un `<script type="application/json">`."""
    blob = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    return blob.replace('<', '\\u003c').replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')


def fill(template, values):
    """Riempie i segnaposto `%nome%`; quelli in maiuscolo sono già pronti, gli altri testo. Un passaggio solo: un valore può
    contenere un segnaposto."""
    esc = lambda s: s.replace('&', '&amp;').replace('<', '&lt;').replace('"', '&quot;')  # noqa: E731
    return re.sub(r'%([A-Za-z]+)%', lambda h: values[h.group(1)] if h.group(1).isupper() else esc(values[h.group(1)]), template)


def as_html(data, live=False):
    """`live`: la pagina la dà `concept atlas --open`, che sa aprire i file (live.py); vale lo stato dei file (`stamp`)."""
    blob = safe(dict(data, live=bool(live), stamp=live or None, settings=settings.for_page({'messages': {'settings': data['settingsWords']}}, live)))
    words, name = data['words'], str(data['name'] or data['words']['unnamed'])
    fixed = dict(words, DATA=blob, SHARED=read_text(SHARED), settings=data['settingsWords']['title'], lang=data['lang'], name=name, title=words['title'].format(name=name))
    return fill(read_text(TEMPLATE), fixed)
