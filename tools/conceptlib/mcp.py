"""Il server MCP (`concept mcp`): dà a qualunque AI le stesse informazioni che una persona vede nella mappa.

Parla JSON-RPC, un messaggio per riga, su stdin e stdout: su stdout non va scritto altro. Legge i file del
progetto a ogni richiesta e non ne scrive nessuno. Solo libreria standard.
"""
import difflib
import json
import os
import re
import sys

from . import check, diff, index, lexicon, live, mappage, model

VERSIONS = ['2025-11-25', '2025-06-18', '2025-03-26', '2024-11-05']
LANGUAGE_DOC = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                            'docs', '03-language.md')
SKIP = {'node_modules', 'dist', 'build', '__pycache__'}
DEPTH = 3  # quanto si scende per trovare i progetti sotto la cartella di lavoro

INSTRUCTIONS = (
    'Concept Code describes software in a controlled natural language, in `concept.md` and `*.concept.md` files. '
    'The person often looks at the same program in Atlas, a map in the browser. When they say "this", "this error" or '
    '"what I am looking at" or "the issues I picked", call `current_selection` first. When they name a code (ERR07, WRN02...), use `check` '
    'to find where it occurs and `explain` for its meaning. Before changing an element call `impact`; after '
    'editing files call `check`. When they ask where something is, or to see it, call `show`: it moves their open Atlas there. '
    'These tools never write files.')


class Problem(Exception):
    """Un problema da riferire all'AI, che può rimediare."""


# ---------------------------------------------------------------- progetti

def projects_under(folder):
    out = []
    for path, dirs, files in os.walk(folder):
        if 'concept.md' in files:
            out.append(path)
            dirs[:] = []
        elif path != folder and os.path.relpath(path, folder).count(os.sep) + 1 >= DEPTH:
            dirs[:] = []
        else:
            dirs[:] = sorted(d for d in dirs if not d.startswith('.') and d not in SKIP)
    return out


def find_project(asked, base):
    """La cartella del progetto: quella chiesta, quella di lavoro o l'unica che contiene."""
    folder = os.path.abspath(os.path.join(base, asked)) if asked else os.path.abspath(base)
    if os.path.isfile(folder):
        folder = os.path.dirname(folder)
    if not os.path.isdir(folder):
        raise Problem('La cartella non esiste: %s' % folder)
    found = projects_under(folder)
    if len(found) == 1:
        return found[0]
    if not found:
        raise Problem('Nessun progetto Concept Code in %s: manca `concept.md`. Indica la cartella in `project`.' % folder)
    raise Problem('Ci sono più progetti: indicane uno in `project`.\n' + '\n'.join('- ' + p for p in found))


class Project:
    def __init__(self, root):
        self.root = root
        self.model = model.parse_project(root)
        self.lex = lexicon.load(self.model['language'])
        self.index = index.build(self.model, root, self.lex)
        self.elements = self.index['elements']
        self.words = {v['class']: k for k, v in self.lex['declarations'].items()}
        try:
            self.page = mappage.build(self.model, root, self.lex)
        except Exception:  # il programma può essere a metà di una modifica: il controllo funziona lo stesso
            self.page = None

    def issues(self):
        """Ciò che la mappa elenca in «Da rivedere»."""
        if self.page:
            return self.page['gaps']
        return [{'text': '%s: %s' % (f['code'], f['message']), 'why': f['why'], 'more': lexicon.say(self.lex, 'why', f['code'])[1],
                 'file': f['file'], 'line': f['line'], 'element': f['element']} for f in check.check(self.model, self.lex)]

    def label(self, i):
        e = self.elements.get(i)
        return '%s (%s, %s:%s)' % (e['name'], self.words.get(e['class'], e['class']), e['file'], e['line']) if e else i

    def find(self, name):
        """L'elemento con quell'identificatore, quel nome, o che definisce quel termine."""
        if name in self.elements:
            return name
        low = name.strip().lower()
        found = [i for i, e in self.elements.items() if e['name'].lower() == low]
        if not found:
            found = sorted({d['element'] for t, x in self.index['terms'].items() if t.lower() == low
                            for d in x['definedBy'] if d['element'] in self.elements})
        if len(found) == 1:
            return found[0]
        if found:
            raise Problem('«%s» può essere più elementi: ripeti la richiesta con uno di questi identificatori.\n%s'
                          % (name, '\n'.join('- `%s`: %s' % (i, self.label(i)) for i in found)))
        names = {e['name'].lower(): e['name'] for e in self.elements.values()}
        near = [names[n] for n in difflib.get_close_matches(low, names, 3, 0.5)]
        raise Problem('Nessun elemento si chiama «%s».%s' % (name, ' Forse: %s.' % ', '.join(near) if near else ''))

    def source(self, i):
        e = self.elements[i]
        lines = lexicon.read_text(os.path.join(self.root, *e['file'].split('/'))).split('\n')
        return '\n'.join('%d  %s' % (n, lines[n - 1]) for n in range(e['line'], min(e['endLine'], len(lines)) + 1)).rstrip()


# ---------------------------------------------------------------- strumenti

def _place(x):
    return '%s:%s' % (x['file'], x['line']) if x.get('line') else x['file']


def _issue(p, g):
    who = ' [%s]' % p.elements[g['element']]['name'] if g.get('element') in p.elements else ''
    return '%s %s%s' % (_place(g), g['text'], who)


def _issues(p, found):
    """Le segnalazioni raggruppate per motivo, così il perché si scrive una volta sola."""
    groups = {}
    for g in found:
        groups.setdefault((g['why'], g['more']), []).append(g)
    return '\n\n'.join('\n'.join(['- ' + _issue(p, g) for g in gs] + ['  Perché: %s %s' % why])
                       for why, gs in groups.items())


def _list(title, items):
    return ['', title] + ['- ' + x for x in items] if items else []


def tool_check(p, code=None, file=None):
    found = p.issues()
    if code:
        found = [g for g in found if re.match(re.escape(code.strip()) + r'\b', g['text'], re.I)]
    if file:
        found = [g for g in found if g['file'] == file.replace('\\', '/')]
    if not found:
        return 'Nessuna segnalazione%s.' % (' con questi filtri' if code or file else '')
    errors = sum(g['text'].startswith('ERR') for g in found)
    return '%d segnalazioni, di cui %d errori.\n\n%s' % (len(found), errors, _issues(p, found))


def rules_of_language():
    """I codici come li definisce il linguaggio (03 §12)."""
    return dict(re.findall(r'^\| ((?:ERR|WRN)\d\d) \| (.+?) \|$', lexicon.read_text(LANGUAGE_DOC), re.M))


def explain(code):
    code, rules = code.strip().upper(), rules_of_language()
    WHY = {k: v for k, v in lexicon.load()['messages']['why'].items() if k.isupper()}  # le regole sono scritte in italiano
    if code not in rules and code not in WHY:
        raise Problem('Il codice «%s» non esiste. Codici: %s.' % (code, ', '.join(sorted(set(rules) | set(WHY)))))
    out = [code]
    if code in rules:
        out.append('Regola: ' + rules[code].replace('**', ''))
    if code in WHY:
        out += ['Perché: ' + WHY[code][0], 'Che cosa fare: ' + WHY[code][1]]
    else:
        out.append('Il controllo automatico non lo cerca: va verificato leggendo il programma.')
    return '\n'.join(out)


def tool_read(p, element=None):
    if not element:
        return index.as_markdown(p.index, p.lex)
    i = p.find(element)
    e = p.elements[i]
    out = ['%s — `%s`' % (p.label(i), i), '', p.source(i)]
    out += _list('Usa:', [p.label(u['element']) for u in e['uses']])
    out += _list('Usato da:', [p.label(u['element']) for u in e['usedBy']])
    mine = [g for g in p.issues() if g.get('element') == i]
    if mine:
        out += ['', 'Da rivedere:', _issues(p, mine)]
    return '\n'.join(out)


def tool_impact(p, element, rule=None):
    """Come «Se lo modifico» nella mappa: chi usa l'elemento, o una sola delle sue regole."""
    if not p.page:
        raise Problem('L\'impatto non si può calcolare adesso: correggi prima gli errori che dà `check`.')
    i = p.find(element)
    e = p.page['elements'][i]
    rules = e['rules']
    if rule:
        rules = [r for r in rules if rule.strip().lower() in (r['term'].lower(), str(r['line']))]
        if not rules:
            raise Problem('Nessun elemento dipende da una regola «%s» di %s. Regole: %s.'
                          % (rule, e['name'], ', '.join('%s (riga %d)' % (r['term'], r['line']) for r in e['rules']) or 'nessuna'))
    users = list(dict.fromkeys(([] if rule else e['usedBy']) + [u for r in rules for u in r['users']]))
    what = '%s, regola %s' % (p.label(i), rule) if rule else p.label(i)
    if not users:
        return 'Se cambia %s: nessun altro elemento da rivedere.' % what
    out = ['Se cambia %s, da rivedere %d:' % (what, len(users))] + ['- ' + p.label(u) for u in users]
    if not rule:
        out += _list('Per singola regola:', ['%s (riga %d): %s' % (r['term'], r['line'], ', '.join(
            p.elements[u]['name'] for u in r['users'])) for r in rules])
    return '\n'.join(out)


def tool_diff(p, since='HEAD', until=None):
    for ref in (since, until):
        if ref is not None and (not ref or ref.startswith('-')):
            raise Problem('Revisione git non valida: «%s».' % ref)
    tmps = []
    try:
        sides = []
        for ref in (since, until):
            tmp, root = diff.at(p.root, ref)
            tmps.append(tmp)
            sides.append((model.parse_project(root), root))
        (old_m, old_root), (new_m, new_root) = sides
        return diff.as_markdown(diff.compare(old_m, new_m, old_root, new_root, p.lex), p.lex)
    except (RuntimeError, OSError) as e:
        raise Problem('Il confronto non è riuscito: %s' % e)
    finally:
        for t in tmps:
            if t:
                t.cleanup()


def _still(p, chosen):
    """Le segnalazioni scelte nella pagina, ritrovate nel programma com'è adesso; e quelle che non ci sono più."""
    left, now, gone = list(p.issues()), [], []
    for g in chosen:
        same = [x for x in left if x['text'] == g['text'] and x['file'] == g['file']]
        same = [x for x in same if x['line'] == g['line']] or same
        if same:
            now.append(same[0])
            left.remove(same[0])
        else:
            gone.append(g)
    return now, gone


def _chosen(p, title, now, gone):
    out = ['', title] + ([_issues(p, now)] if now else [])
    if gone:
        out += ['Già risolte, o cambiate dopo che la pagina è stata aperta:'] + ['- %s %s' % (_place(g), g['text']) for g in gone]
    return out


def _lit(project, base):
    """La mappa accesa di cui si parla."""
    lit = live.lit_maps()
    if project:
        root = find_project(project, base)
        lit = [x for x in lit if live.same(x['project'], root)]
    elif len(lit) > 1:
        under = [x for x in lit if live.same(os.path.commonpath([os.path.abspath(base), x['project']]), base)
                 ] if all(os.path.splitdrive(x['project'])[0].lower() == os.path.splitdrive(os.path.abspath(base))[0].lower()
                          for x in lit) else []
        lit = under or lit
    if not lit:
        raise Problem('Atlas non è acceso. La persona può accenderlo con `concept atlas <progetto> --open`; '
                      'intanto indica file e riga, o chiedi a che cosa si riferisce.')
    if len(lit) > 1:
        raise Problem('Atlas è acceso su più progetti: indica il progetto in `project`.\n' + '\n'.join('- ' + x['project'] for x in lit))
    return lit[0]


def show(p, element=None, rule=None, example=None, file=None, line=None, view=None):
    """Porta la pagina aperta a un elemento, a un termine, a un esempio o a una riga."""
    if view and view not in live.LOOKS:
        raise Problem('`view` può essere: %s.' % ', '.join(live.LOOKS))
    i = p.find(element) if element else None
    if example:
        if not p.page:
            raise Problem('Gli esempi non si possono mostrare adesso: correggi prima gli errori che dà `check`.')
        low = example.strip().lower()
        mine = [x for x in p.page['examples'] if not i or p.page['elements'][i]['to'] == x['part']]
        found = [x for x in mine if x['name'].lower() == low]
        if len(found) != 1:
            raise Problem('%s\n%s' % ('Più esempi si chiamano «%s»: indica anche `element`.' % example if found else
                                      'Nessun esempio si chiama «%s». Esempi:' % example,
                                      '\n'.join('- %s (%s)' % (x['name'], _place(x)) for x in found or mine)))
        file, line, what = found[0]['file'], found[0]['line'], 'esempio «%s»' % found[0]['name']
    elif i:
        e, what = p.elements[i], p.label(i)
        file, line = e['file'], e['line']
        rules = p.page['elements'][i]['rules'] if rule and p.page else []
        if rule:
            r = next((r for r in rules if rule.strip().lower() in (r['term'].lower(), str(r['line']))), None)
            if not r:
                raise Problem('Nessuna regola «%s» in %s. Regole: %s.' % (rule, what, ', '.join('%s (riga %d)' % (r['term'], r['line']) for r in rules) or 'nessuna'))
            line, what = r['line'], '«%s» in %s' % (r['term'], what)
        elif element != i and e['name'].lower() != element.strip().lower():  # un termine: la riga che lo definisce
            file, line = next((d['file'], d['line']) for t, x in p.index['terms'].items() if t.lower() == element.strip().lower()
                              for d in x['definedBy'] if d['element'] == i)
            what = '«%s» in %s' % (element, what)
    elif file and line:
        file, what = file.replace('\\', '/'), 'la riga'
        if not line.isdecimal() or not int(line) or file not in {f for f, _ in model.find_files(p.root)}:
            raise Problem('Non è una riga del programma: %s:%s.' % (file, line))
        line = int(line)
    else:
        raise Problem('Che cosa mostro? Indica `element`, `example`, oppure `file` e `line`.')
    url, moved = live.show(p.root, file, line, view)
    if not moved:
        raise Problem('Atlas è acceso, ma nessuna pagina ha risposto: la persona può riaprirla da %s' % live.spot(url, file, line)
                      if url else 'Atlas non è acceso. La persona può aprirlo lì con `concept atlas --at %s:%d`.' % (os.path.join(p.root, *file.split('/')), line))
    return 'Atlas ora mostra %s, %s:%d.' % (what, file, line)


def selection(project, base):
    lit = _lit(project, base)
    s, root = lit['seen'], lit['project']
    out = ['Progetto: %s' % root]
    if not s:
        return '\n'.join(out + ['Atlas è acceso, ma nessuna pagina è aperta nel browser.'])
    p = Project(root)
    many = s.get('issues') or []
    if many:
        now, gone = _still(p, many)
        out += _chosen(p, 'Segnalazioni scelte per te, da lavorare insieme (%d):' % len(many), now, gone)
    if s.get('issue') and s['issue'] not in many:
        out += _chosen(p, 'Ultima segnalazione cliccata:', *_still(p, [s['issue']]))
    if s.get('title'):
        out += ['', 'Nel pannello di Atlas: %s' % s['title']]
    if s.get('file'):
        out.append('Riga: %s' % _place(s))
    i = (s.get('issue') or {}).get('element') or s.get('element')
    if many and not s.get('issue') and s.get('key') in ('', 'rivedi'):
        return '\n'.join(out)
    if i in p.elements:
        out += ['', 'Elemento:', tool_read(p, i)]
    elif i:
        out += ['', 'L\'elemento `%s` non c\'è più nel programma: la pagina va ricaricata.' % i]
    elif not s.get('issue') and not s.get('key'):
        out += ['', 'Guarda la pagina iniziale: non ha scelto nessun elemento.']
    return '\n'.join(out)


# ---------------------------------------------------------------- descrizione degli strumenti

PROJECT = {'project': {'type': 'string', 'description': 'Folder that contains concept.md. Omit it to use the working folder.'}}


def _tool(name, title, description, run, required=(), **props):
    return {'run': run, 'spec': {
        'name': name, 'title': title, 'description': description,
        'inputSchema': {'type': 'object', 'properties': dict({k: {'type': 'string', 'description': v} for k, v in props.items()},
                                                              **(PROJECT if name != 'explain' else {})),
                        'required': list(required), 'additionalProperties': False},
        'annotations': {'title': title, 'readOnlyHint': True, 'openWorldHint': False}}}


TOOLS = {t['spec']['name']: t for t in [
    _tool('check', 'Controlla', 'Every issue in the program (errors, warnings, format), each with file:line, the reason and how to fix it. '
          'The same list the person sees in Atlas as "Da rivedere".', tool_check,
          code='Only this code, e.g. ERR07', file='Only this file, e.g. orders.concept.md'),
    _tool('explain', 'Spiega un codice', 'What a diagnostic code means: the rule, why it matters, what to do.', None,
          required=['code'], code='The code, e.g. ERR07'),
    _tool('read', 'Leggi', 'One element of the program: its text with line numbers, what it uses, what uses it, its issues. '
          'Without `element`, the index of the whole program.', tool_read,
          element='Name (Prestito), identifier (Concept:Prestito) or a term it defines'),
    _tool('impact', 'Impatto', 'What must be reviewed if an element, or just one of its rules, changes. Call it before editing.', tool_impact,
          required=['element'], element='Name, identifier or a term it defines', rule='Only this rule: its term or its line number'),
    _tool('diff', 'Confronta', 'What changed in the program between two git revisions, by element and clause.', tool_diff,
          since='Older git revision (default HEAD)', until='Newer git revision (default: the files as they are now)'),
    _tool('current_selection', 'Che cosa sto guardando', 'What the person has selected in Atlas (`concept atlas --open`): the '
          'element, and the issues they picked for you to work on, one or many. Call it when they say "this" or "these issues".', None),
    _tool('show', 'Mostra in Atlas', 'Move the Atlas page the person has open to an element, an example or a line, to show them where '
          'something is or how it works. An example shows its road and the check that stops it.', None,
          element='Name, identifier or a term it defines', rule='Only this rule of `element`: its term or its line number', example='Name of an example', file='File, e.g. orders.concept.md (with `line`)',
          line='Line number in `file`', view='What stays visible around it: all, path, up (where it comes from), down (what it affects), '
          'near. Omit it to keep the view the person chose'),
]}


def call(name, args, base):
    if name == 'explain':
        return explain(args['code'])
    if name == 'current_selection':
        return selection(args.get('project'), base)
    args = dict(args)
    if name == 'show':
        return show(Project(_lit(args.pop('project', None), base)['project']), **args)
    return TOOLS[name]['run'](Project(find_project(args.pop('project', None), base)), **args)


# ---------------------------------------------------------------- protocollo

def _invalid(spec, args):
    if not isinstance(args, dict):
        return 'gli argomenti devono essere un oggetto'
    known = spec['inputSchema']['properties']
    for k, v in args.items():
        if k not in known:
            return 'argomento sconosciuto: %s' % k
        if not isinstance(v, str):
            return '%s deve essere un testo' % k
    return next(('manca %s' % k for k in spec['inputSchema']['required'] if not args.get(k)), None)


def answer(msg, base):
    """La risposta a un messaggio, o `None` se non ne vuole (notifiche e risposte)."""
    if not isinstance(msg, dict):
        return {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32600, 'message': 'Richiesta non valida'}}
    if 'id' not in msg or 'method' not in msg:
        return None
    done = lambda r: {'jsonrpc': '2.0', 'id': msg['id'], 'result': r}  # noqa: E731
    fail = lambda c, t: {'jsonrpc': '2.0', 'id': msg['id'], 'error': {'code': c, 'message': t}}  # noqa: E731
    method, params = msg['method'], msg.get('params') or {}
    if not isinstance(params, dict):
        return fail(-32602, 'Parametri non validi')
    if method == 'initialize':
        asked = params.get('protocolVersion')
        return done({'protocolVersion': asked if asked in VERSIONS else VERSIONS[0], 'capabilities': {'tools': {}},
                     'serverInfo': {'name': 'concept', 'title': 'Concept Code', 'version': '0.1.0'}, 'instructions': INSTRUCTIONS})
    if method == 'ping':
        return done({})
    if method == 'tools/list':
        return done({'tools': [t['spec'] for t in TOOLS.values()]})
    if method != 'tools/call':
        return fail(-32601, 'Metodo sconosciuto: %s' % method)
    name, args = params.get('name'), params.get('arguments') or {}
    if name not in TOOLS:
        return fail(-32602, 'Strumento sconosciuto: %s' % name)
    bad = _invalid(TOOLS[name]['spec'], args)
    try:
        text, error = (bad, True) if bad else (call(name, args, base), False)
    except Problem as e:
        text, error = str(e), True
    except Exception as e:  # un difetto dello strumento non deve chiudere il server
        text, error = 'Errore dello strumento: %s: %s' % (type(e).__name__, e), True
    return done({'content': [{'type': 'text', 'text': text}], 'isError': error})


def serve(base, source=None, sink=None):
    source, sink = source or sys.stdin.buffer, sink or sys.stdout.buffer
    for line in source:
        if not line.strip():
            continue
        try:
            reply = answer(json.loads(line.decode('utf-8')), base)
        except ValueError:
            reply = {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'JSON non valido'}}
        if reply is not None:
            sink.write(json.dumps(reply, ensure_ascii=False).encode('utf-8') + b'\n')
            sink.flush()
