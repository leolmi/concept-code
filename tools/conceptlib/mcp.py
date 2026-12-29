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
from .lexicon import say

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


def voice(base):
    """La lingua in cui rispondere prima di aprire un progetto: quella dell'unico programma sotto `base`, o l'inglese."""
    found = projects_under(base)
    return model.voice(found[0] if len(found) == 1 else None)


def find_project(asked, base):
    """La cartella del progetto: quella chiesta, quella di lavoro o l'unica che contiene."""
    folder = os.path.abspath(os.path.join(base, asked)) if asked else os.path.abspath(base)
    if os.path.isfile(folder):
        folder = os.path.dirname(folder)
    if not os.path.isdir(folder):
        raise Problem(say(voice(base), 'mcp', 'noFolder', x=folder))
    found = projects_under(folder)
    if len(found) == 1:
        return found[0]
    lex = voice(base)
    if not found:
        raise Problem(say(lex, 'mcp', 'noProject', x=folder))
    raise Problem(say(lex, 'mcp', 'moreProjects') + '\n' + '\n'.join('- ' + p for p in found))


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

    def tell(self, key, **values):
        return say(self.lex, 'mcp', key, **values)

    def rules(self, rules):
        return ', '.join(self.tell('ruleLine', x=r['term'], n=r['line']) for r in rules) or self.tell('none')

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
            raise Problem(self.tell('ambiguous', x=name) + '\n' + '\n'.join('- `%s`: %s' % (i, self.label(i)) for i in found))
        names = {e['name'].lower(): e['name'] for e in self.elements.values()}
        near = [names[n] for n in difflib.get_close_matches(low, names, 3, 0.5)]
        raise Problem(self.tell('notFound', x=name) + (' ' + self.tell('maybe', x=', '.join(near)) if near else ''))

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
    return '\n\n'.join('\n'.join(['- ' + _issue(p, g) for g in gs] + ['  ' + say(p.lex, 'page', 'why', x='%s %s' % why)])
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
        return p.tell('noneFiltered' if code or file else 'noIssues')
    errors = sum(g['text'].startswith('ERR') for g in found)
    return p.tell('count', n=len(found), errors=errors) + '\n\n' + _issues(p, found)


def rules_of_language():
    """I codici come li definisce il linguaggio (03 §12)."""
    return dict(re.findall(r'^\| ((?:ERR|WRN)\d\d) \| (.+?) \|$', lexicon.read_text(LANGUAGE_DOC), re.M))


def explain(code, lex):
    code, rules = code.strip().upper(), rules_of_language()  # le regole sono scritte in italiano
    WHY = {k: v for k, v in lex['messages']['why'].items() if k.isupper()}
    if code not in rules and code not in WHY:
        raise Problem(say(lex, 'mcp', 'noCode', x=code, codes=', '.join(sorted(set(rules) | set(WHY)))))
    out = [code]
    if code in rules:
        out.append(say(lex, 'mcp', 'ruleText', x=rules[code].replace('**', '')))
    if code in WHY:
        out += [say(lex, 'page', 'why', x=WHY[code][0]), say(lex, 'page', 'fix', x=WHY[code][1])]
    else:
        out.append(say(lex, 'mcp', 'notChecked'))
    return '\n'.join(out)


def tool_read(p, element=None):
    if not element:
        return index.as_markdown(p.index, p.lex)
    i = p.find(element)
    e = p.elements[i]
    out = ['%s — `%s`' % (p.label(i), i), '', p.source(i)]
    out += _list(p.tell('uses'), [p.label(u['element']) for u in e['uses']])
    out += _list(p.tell('usedBy'), [p.label(u['element']) for u in e['usedBy']])
    mine = [g for g in p.issues() if g.get('element') == i]
    if mine:
        out += ['', p.tell('review'), _issues(p, mine)]
    return '\n'.join(out)


def tool_impact(p, element, rule=None):
    """Come «Se lo modifico» nella mappa: chi usa l'elemento, o una sola delle sue regole."""
    if not p.page:
        raise Problem(p.tell('noImpactNow'))
    i = p.find(element)
    e = p.page['elements'][i]
    rules = e['rules']
    if rule:
        rules = [r for r in rules if rule.strip().lower() in (r['term'].lower(), str(r['line']))]
        if not rules:
            raise Problem(p.tell('noUsers', rule=rule, x=e['name'], rules=p.rules(e['rules'])))
    users = list(dict.fromkeys(([] if rule else e['usedBy']) + [u for r in rules for u in r['users']]))
    what = p.tell('ruleOf', x=p.label(i), rule=rule) if rule else p.label(i)
    if not users:
        return p.tell('noImpact', x=what)
    out = [p.tell('impact', x=what, n=len(users))] + ['- ' + p.label(u) for u in users]
    if not rule:
        out += _list(p.tell('perRule'), ['%s: %s' % (p.rules([r]), ', '.join(p.elements[u]['name'] for u in r['users'])) for r in rules])
    return '\n'.join(out)


def tool_diff(p, since='HEAD', until=None):
    for ref in (since, until):
        if ref is not None and (not ref or ref.startswith('-')):
            raise Problem(say(p.lex, 'diff', 'badRevision', x=ref))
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
        raise Problem(p.tell('diffFailed', x=e))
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
        out += [p.tell('resolved')] + ['- %s %s' % (_place(g), g['text']) for g in gone]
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
        raise Problem(say(model.voice(root) if project else voice(base), 'mcp', 'atlasOff'))
    if len(lit) > 1:
        raise Problem(say(voice(base), 'mcp', 'atlasMany') + '\n' + '\n'.join('- ' + x['project'] for x in lit))
    return lit[0]


def show(p, element=None, rule=None, example=None, file=None, line=None, view=None):
    """Porta la pagina aperta a un elemento, a un termine, a un esempio o a una riga."""
    if view and view not in live.LOOKS:
        raise Problem(p.tell('badView', x=', '.join(live.LOOKS)))
    i = p.find(element) if element else None
    if example:
        if not p.page:
            raise Problem(p.tell('examplesNotNow'))
        low = example.strip().lower()
        mine = [x for x in p.page['examples'] if not i or p.page['elements'][i]['to'] == x['part']]
        found = [x for x in mine if x['name'].lower() == low]
        if len(found) != 1:
            raise Problem('%s\n%s' % (p.tell('manyExamples' if found else 'noExample', x=example), '\n'.join('- %s (%s)' % (x['name'], _place(x)) for x in found or mine)))
        file, line, what = found[0]['file'], found[0]['line'], p.tell('example', x=found[0]['name'])
    elif i:
        e, what = p.elements[i], p.label(i)
        file, line = e['file'], e['line']
        rules = p.page['elements'][i]['rules'] if rule and p.page else []
        if rule:
            r = next((r for r in rules if rule.strip().lower() in (r['term'].lower(), str(r['line']))), None)
            if not r:
                raise Problem(p.tell('noRule', rule=rule, x=what, rules=p.rules(rules)))
            line, what = r['line'], p.tell('inside', x=r['term'], where=what)
        elif element != i and e['name'].lower() != element.strip().lower():  # un termine: la riga che lo definisce
            file, line = next((d['file'], d['line']) for t, x in p.index['terms'].items() if t.lower() == element.strip().lower()
                              for d in x['definedBy'] if d['element'] == i)
            what = p.tell('inside', x=element, where=what)
    elif file and line:
        file, what = file.replace('\\', '/'), p.tell('theLine')
        if not line.isdecimal() or not int(line) or file not in {f for f, _ in model.find_files(p.root)}:
            raise Problem(p.tell('notALine', x='%s:%s' % (file, line)))
        line = int(line)
    else:
        raise Problem(p.tell('showWhat'))
    url, moved = live.show(p.root, file, line, view)
    if not moved:
        raise Problem(p.tell('noAnswer', x=live.spot(url, file, line)) if url else
                      p.tell('atlasOffAt', x='%s:%d' % (os.path.join(p.root, *file.split('/')), line)))
    return p.tell('showing', x=what, where='%s:%d' % (file, line))


def selection(project, base):
    lit = _lit(project, base)
    s, root = lit['seen'], lit['project']
    lex = model.voice(root)
    out = [say(lex, 'mcp', 'project', x=root)]
    if not s:
        return '\n'.join(out + [say(lex, 'mcp', 'noPage')])
    p = Project(root)
    many = s.get('issues') or []
    if many:
        now, gone = _still(p, many)
        out += _chosen(p, p.tell('chosen', n=len(many)), now, gone)
    if s.get('issue') and s['issue'] not in many:
        out += _chosen(p, p.tell('lastIssue'), *_still(p, [s['issue']]))
    if s.get('title'):
        out += ['', p.tell('panel', x=s['title'])]
    if s.get('file'):
        out.append(p.tell('line', x=_place(s)))
    i = (s.get('issue') or {}).get('element') or s.get('element')
    if many and not s.get('issue') and s.get('key') in ('', 'rivedi'):
        return '\n'.join(out)
    if i in p.elements:
        out += ['', p.tell('element'), tool_read(p, i)]
    elif i:
        out += ['', p.tell('gone', x=i)]
    elif not s.get('issue') and not s.get('key'):
        out += ['', p.tell('startPage')]
    return '\n'.join(out)


# ---------------------------------------------------------------- descrizione degli strumenti

PROJECT = {'project': {'type': 'string', 'description': 'Folder that contains concept.md. Omit it to use the working folder.'}}


def _tool(name, description, run, required=(), **props):
    return {'run': run, 'spec': {
        'name': name, 'description': description,
        'inputSchema': {'type': 'object', 'properties': dict({k: {'type': 'string', 'description': v} for k, v in props.items()},
                                                              **(PROJECT if name != 'explain' else {})),
                        'required': list(required), 'additionalProperties': False},
        'annotations': {'readOnlyHint': True, 'openWorldHint': False}}}


TOOLS = {t['spec']['name']: t for t in [
    _tool('check', 'Every issue in the program (errors, warnings, format), each with file:line, the reason and how to fix it. '
          'The same list of things to review that the person sees in Atlas.', tool_check,
          code='Only this code, e.g. ERR07', file='Only this file, e.g. orders.concept.md'),
    _tool('explain', 'What a diagnostic code means: the rule, why it matters, what to do.', None,
          required=['code'], code='The code, e.g. ERR07'),
    _tool('read', 'One element of the program: its text with line numbers, what it uses, what uses it, its issues. '
          'Without `element`, the index of the whole program.', tool_read,
          element='Name (Prestito), identifier (Concept:Prestito) or a term it defines'),
    _tool('impact', 'What must be reviewed if an element, or just one of its rules, changes. Call it before editing.', tool_impact,
          required=['element'], element='Name, identifier or a term it defines', rule='Only this rule: its term or its line number'),
    _tool('diff', 'What changed in the program between two git revisions, by element and clause.', tool_diff,
          since='Older git revision (default HEAD)', until='Newer git revision (default: the files as they are now)'),
    _tool('current_selection', 'What the person has selected in Atlas (`concept atlas --open`): the '
          'element, and the issues they picked for you to work on, one or many. Call it when they say "this" or "these issues".', None),
    _tool('show', 'Move the Atlas page the person has open to an element, an example or a line, to show them where '
          'something is or how it works. An example shows its road and the check that stops it.', None,
          element='Name, identifier or a term it defines', rule='Only this rule of `element`: its term or its line number', example='Name of an example', file='File, e.g. orders.concept.md (with `line`)',
          line='Line number in `file`', view='What stays visible around it: all, path, up (where it comes from), down (what it affects), '
          'near. Omit it to keep the view the person chose'),
]}


def _titled(spec, title):
    return dict(spec, title=title, annotations=dict(spec['annotations'], title=title))


def call(name, args, base):
    if name == 'explain':
        return explain(args['code'], voice(base))
    if name == 'current_selection':
        return selection(args.get('project'), base)
    args = dict(args)
    if name == 'show':
        return show(Project(_lit(args.pop('project', None), base)['project']), **args)
    return TOOLS[name]['run'](Project(find_project(args.pop('project', None), base)), **args)


# ---------------------------------------------------------------- protocollo

def _invalid(spec, args, tell):
    if not isinstance(args, dict):
        return tell('argObject')
    known = spec['inputSchema']['properties']
    for k, v in args.items():
        if k not in known:
            return tell('argUnknown', x=k)
        if not isinstance(v, str):
            return tell('argText', x=k)
    return next((tell('argMissing', x=k) for k in spec['inputSchema']['required'] if not args.get(k)), None)


def answer(msg, base):
    """La risposta a un messaggio, o `None` se non ne vuole (notifiche e risposte)."""
    if not isinstance(msg, dict):
        return {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32600, 'message': 'Invalid request'}}
    if 'id' not in msg or 'method' not in msg:
        return None
    done = lambda r: {'jsonrpc': '2.0', 'id': msg['id'], 'result': r}  # noqa: E731
    fail = lambda c, t: {'jsonrpc': '2.0', 'id': msg['id'], 'error': {'code': c, 'message': t}}  # noqa: E731
    method, params = msg['method'], msg.get('params') or {}
    if not isinstance(params, dict):
        return fail(-32602, 'Invalid params')
    if method == 'initialize':
        asked = params.get('protocolVersion')
        return done({'protocolVersion': asked if asked in VERSIONS else VERSIONS[0], 'capabilities': {'tools': {}},
                     'serverInfo': {'name': 'concept', 'title': 'Concept Code', 'version': '0.1.0'}, 'instructions': INSTRUCTIONS})
    if method == 'ping':
        return done({})
    if method == 'tools/list':
        titles = voice(base)['messages']['mcp']['titles']
        return done({'tools': [_titled(t['spec'], titles[n]) for n, t in TOOLS.items()]})
    if method != 'tools/call':
        return fail(-32601, 'Method not found: %s' % method)
    name, args = params.get('name'), params.get('arguments') or {}
    if name not in TOOLS:
        return fail(-32602, 'Unknown tool: %s' % name)
    tell = lambda key, **values: say(voice(base), 'mcp', key, **values)  # noqa: E731
    bad = _invalid(TOOLS[name]['spec'], args, tell)
    try:
        text, error = (bad, True) if bad else (call(name, args, base), False)
    except Problem as e:
        text, error = str(e), True
    except Exception as e:  # un difetto dello strumento non deve chiudere il server
        text, error = tell('toolError', x='%s: %s' % (type(e).__name__, e)), True
    return done({'content': [{'type': 'text', 'text': text}], 'isError': error})


def serve(base, source=None, sink=None):
    source, sink = source or sys.stdin.buffer, sink or sys.stdout.buffer
    for line in source:
        if not line.strip():
            continue
        try:
            reply = answer(json.loads(line.decode('utf-8')), base)
        except ValueError:
            reply = {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'Parse error'}}
        if reply is not None:
            sink.write(json.dumps(reply, ensure_ascii=False).encode('utf-8') + b'\n')
            sink.flush()
