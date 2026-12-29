"""PROTOTIPO: cartina di un programma Concept Code, da esplorare con lo zoom come uno schema elettrico.

Uso: python -I tools/prototypes/atlas.py <progetto> [--out <file>]      (predefinito: tmp/atlas-<cartella>.html)

Riusa i dati di `concept map` (conceptlib/map.py) e li mette su un piano solo: attori, ingressi
(schermate, tempo, altri sistemi), componenti (azioni, interrogazioni, reazioni, servizi) raccolti per
funzionalità, informazioni con i loro dati (dataflow.py) e uscite. Disposizione e percorsi li calcola la pagina (atlas.html).
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]

from conceptlib import lexicon, map as conceptmap, model  # noqa: E402
from conceptlib.lexicon import read_text, write_text  # noqa: E402
from conceptlib.model import rejected_message  # noqa: E402
import dataflow  # noqa: E402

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

    Un procedimento non è sulla cartina: i suoi esempi (`Calcola multa`) non hanno una strada.
    """
    out = []
    actors = [a['name'] for a in d['actors']]
    for e in m['elements']:
        for ex in e.get('examples', []) if e['area'] == 'program' else []:
            part = next((p + ex['executes'] for p in ('a:', 'q:') if ex.get('executes') and p + ex['executes'] in nodes),
                        PREFIX.get(e['class'], '-') + e['name'])
            if part not in nodes:
                continue
            when, given = ex.get('when', ''), [g['text'] for g in ex.get('given', [])]
            if ex.get('givenFrom'):
                given.insert(0, 'come in %s' % ex['givenFrom'])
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
                r['silent'] = bool(r['then']) and all(re.match(r'non si invia (?:nulla|niente)\b', t) for t in r['then'])
            who = when.split(' esegue ')[0] if ' esegue ' in when else ''
            out.append({'name': ex['name'], 'part': part, 'file': e['file'], 'line': ex['line'], 'runs': runs,
                        'actor': next(('Actor:' + a for a in actors if re.search(r'\b%s\b' % re.escape(a), who)), None)})
    return out


def build(root):
    m = model.parse_project(root)
    d = conceptmap.build(m, root, lexicon.load(m['language']))
    by_id = {e['id']: e for e in m['elements']}
    els = d['elements']
    nodes, wires = {}, {}

    def node(i, col, kind, name, element=None, **more):
        e = els.get(element or '', {})
        nodes[i] = dict({'id': i, 'col': col, 'kind': kind, 'name': name, 'text': e.get('summary', ''),
                         'file': e.get('file'), 'line': e.get('line'), 'source': e.get('source', []),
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
        features.append({'id': 'f:%d' % k, 'name': f['name'], 'text': f['result'], 'file': f['file'], 'line': f['line'],
                         'parts': mine})
    for i in d['concepts']:
        node(i, 'info', 'informazione', els[i]['name'], i)
    for i in d['external']:
        node(i, 'exit', 'sistema esterno', els[i]['name'], i)
    if any('t:' in f.get('cause', []) for f in d['flows'].values()):
        node('t:', 'entry', 'tempo', 'Orologio', text='Fa partire le reazioni a orario.')
    for s in d['services']:
        node('other:', 'entry', 'altri sistemi', 'Altri sistemi', text=s['for'])

    names = sorted(d['screens'], key=len, reverse=True)
    for n, s in d['screens'].items():
        e = by_id[s['id']]
        if s['initial']:
            for a in s['who'] or [a['name'] for a in d['actors']]:
                wire('Actor:' + a, s['id'], 'start', 'schermata iniziale', s['id'], s and els[s['id']]['line'])
        for a in e.get('allows', []):
            # `Scheda socio del Socio di ciascun Prestito`: vale il nome di schermata più lungo con cui comincia.
            goal = a.get('target') if a.get('kind') == 'Navigation' else None
            to = next((x for x in names if goal and re.match(re.escape(x) + r'\b', goal)), None)
            if to:
                wire(s['id'], d['screens'][to]['id'], 'nav', a['text'], s['id'], a['line'])
            if not goal:
                # Fanno partire qualcosa solo i nomi prima di `per ciascun…`, `del risultato di…`.
                said = re.split(r'\bper ciascun|\bdel risultato\b', a['text'])[0]
                for t in a.get('targets', []):
                    for p in ('a:', 'q:'):
                        if p + t in nodes and t in said:
                            wire(s['id'], p + t, 'cmd', a['text'], s['id'], a['line'])
        loose = [(conceptmap._loose(els[i]['name']), i) for i in d['concepts']]
        for it in conceptmap._items(e, 'shows'):
            res = re.search(r"\brisultato (?:di|dell'interrogazione|dell'azione)\s+(.+)", it['text'])
            if res:
                for p in ('a:', 'q:'):
                    hit = max((x for x in nodes if x.startswith(p) and res.group(1).startswith(x[2:])), key=len, default=None)
                    if hit:
                        wire(hit, s['id'], 'show', it['text'], s['id'], it['line'])
                        break
                continue
            text = re.sub(r'"[^"]*"', '""', it['text'])
            for rx, i in loose:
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
            wire('other:', i, 'cmd', 'richiesta', 'ExposedService:' + i[2:], els['ExposedService:' + i[2:]]['line'])
            wire(i, 'other:', 'show', 'risposta', 'ExposedService:' + i[2:], els['ExposedService:' + i[2:]]['line'])

    for n, a in d['actions'].items():
        # `phase`: prima gli ingressi, poi le precondizioni in ordine, infine i vincoli, dopo gli effetti.
        nodes['a:' + n]['stops'] = [dict({k: c[k] for k in ('text', 'message', 'file', 'line')}, phase=phase)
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

    tasks = [{'name': t['name'], 'actor': t['actor'], 'text': t['result'],
              'parts': ['a:' + x for x in t['actions']] + ['q:' + x for x in t['queries']] + ['r:' + x for x in t['reactions']]}
             for t in d['tasks']]
    return {'name': d['program']['name'], 'version': d['program']['version'], 'brief': d['brief'],
            'nodes': list(nodes.values()), 'wires': list(wires.values()), 'features': [f for f in features if f['parts']],
            'tasks': tasks, 'data': data, 'examples': _examples(m, d, nodes)}


def main(argv):
    out = None
    if '--out' in argv:
        k = argv.index('--out')
        out = argv[k + 1]
        del argv[k:k + 2]
    if len(argv) != 1:
        print(__doc__)
        return 2
    root = os.path.abspath(argv[0])
    out = os.path.abspath(out or os.path.join('tmp', 'atlas-%s.html' % os.path.basename(root)))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    data = build(root)
    try:
        data['root'] = os.path.relpath(root, os.path.dirname(out)).replace(os.sep, '/')
    except ValueError:
        data['root'] = None
    blob = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    title = str(data['name']).replace('&', '&amp;').replace('<', '&lt;')
    write_text(out, read_text(os.path.join(HERE, 'atlas.html')).replace('%TITLE%', title).replace('%DATA%', blob))
    print('scritto %s: %d nodi, %d dati, %d fili, %d esempi' % (
        out, len(data['nodes']), len(data['data']), len(data['wires']), len(data['examples'])))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
