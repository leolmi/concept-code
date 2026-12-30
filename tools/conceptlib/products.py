"""I prodotti che si gestiscono, con il loro stato: la home (home.py) e il server MCP li mostrano.

Un prodotto è una cartella con `.git` o `concept.md`, al primo livello di una cartella di sviluppo. Stanno insieme `nome` e
`nome.concept`, e un programma con le release che lo citano (`Progetto:` in `.concept/release.md`). Lo stato non si scrive da
nessuna parte: si calcola ogni volta da git, dai programmi, dalle release e da `TODO.md`. Non cambia nessun file.
"""
import datetime
import json
import os
import re
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor

from . import check, lexicon, model
from .lexicon import say

SKIP = {'node_modules', 'dist', 'build', 'out', 'target', 'tmp', 'temp', 'vendor', 'venv', 'test', 'tests', 'fixtures', 'templates', '__pycache__'}
DEPTH = 3  # quanto si scende in un prodotto per trovare programmi e release
SHOWN = 200  # righe di un elenco che si mandano alla pagina
_parsing = threading.Lock()  # il parser tiene il lessico in uso in una variabile sola
_checked = {}


def key(path):
    return os.path.normcase(os.path.normpath(path))


# ---------------------------------------------------------------- git

def _git(folder, *args):
    """L'uscita di git, o `None`. Sola lettura: non aggiorna l'indice e non lancia i programmi scelti dal repository."""
    try:
        r = subprocess.run(['git', '--no-optional-locks', '-c', 'core.fsmonitor=false', '-c', 'core.quotepath=false', '-C', folder] + list(args),
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.decode('utf-8', 'replace') if r.returncode == 0 else None


def web(url):
    """L'indirizzo di un repository da aprire nel browser, senza credenziali; `None` se non è in rete."""
    m = re.match(r'(?:https?://|ssh://)(?:[^/@]*@)?([\w.-]+)(?::\d+)?/(.+?)(?:\.git)?/?$', url) or re.match(r'(?:[\w.-]+@)([\w.-]+):(.+?)(?:\.git)?/?$', url)
    return 'https://%s/%s' % m.groups() if m else None


def git_state(folder):
    """Lo stato git di una cartella, o `None` se non è sotto git."""
    own = os.path.exists(os.path.join(folder, '.git'))
    if not own and (_git(folder, 'rev-parse', '--is-inside-work-tree') or '').strip() != 'true':
        return None
    only = [] if own else ['--', '.']  # una cartella dentro un repository più grande
    state = _git(folder, 'status', '--porcelain', *only)
    last = (_git(folder, 'log', '-1', '--format=%cI%n%s', *only) or '').split('\n')
    urls = [r.split(' ', 1)[1] for r in (_git(folder, 'config', '--get-regexp', r'^remote\..*\.url$') or '').splitlines() if ' ' in r]
    ahead = _git(folder, 'rev-list', '--count', '--branches', '--not', '--remotes') if urls and last[0] else None
    return {'dirty': (state or '').splitlines(), 'last': last[0] or None, 'message': last[1] if len(last) > 1 else '',
            'remote': bool(urls), 'web': next((w for w in map(web, urls) if w), None), 'ahead': int(ahead) if ahead else 0}


# ---------------------------------------------------------------- programmi, release, cose da fare

def _read(path):
    try:
        with open(path, encoding='utf-8-sig', errors='replace') as f:
            return f.read(500000)
    except OSError:
        return ''


def _inside(folder):
    """Le cartelle con un programma e quelle con una release, nel prodotto."""
    programs, releases = [], []
    for path, dirs, files in os.walk(folder):
        if 'concept.md' in files:
            programs.append(path)
        if '.concept' in dirs and os.path.isfile(os.path.join(path, '.concept', 'release.md')):
            releases.append(path)
        deep = 0 if path == folder else os.path.relpath(path, folder).count(os.sep) + 1
        dirs[:] = [] if deep >= DEPTH else sorted(d for d in dirs if not d.startswith('.') and d.lower() not in SKIP)
    return programs, releases


def program(root):
    """Nome, versione e segnalazioni di un programma. Si ricalcola solo se un file è cambiato."""
    try:
        seen = json.dumps([[rel, os.stat(os.path.join(root, rel)).st_mtime_ns, os.stat(os.path.join(root, rel)).st_size] for rel, _ in model.find_files(root)])
        with _parsing:
            if _checked.get(key(root), (None,))[0] == seen:
                return _checked[key(root)][1]
            m = model.parse_project(root)
            p = m['program'] or {}
            found = check.check(m, lexicon.load(m['language']))
            count = lambda *s: sum(f['severity'] in s for f in found)  # noqa: E731
            out = {'path': root, 'name': p.get('name') or os.path.basename(root), 'version': p.get('version'),
                   'about': _first(p.get('intent')), 'errors': count('error'), 'warnings': sum(f['severity'] != 'error' and not f['code'].startswith('FMT') for f in found)}
            _checked[key(root)] = seen, out
            return out
    except Exception as e:  # il programma può essere a metà di una modifica: gli altri prodotti si vedono lo stesso
        return {'path': root, 'name': os.path.basename(root), 'version': None, 'about': '', 'errors': 0, 'warnings': 0, 'broken': str(e)}


def _first(text, longest=140):
    text = re.sub(r'\s+', ' ', text or '').strip()
    end = re.search(r'[.!?](?= )', text)
    text = text[:end.start()] if end and end.start() <= longest else text
    return text if len(text) <= longest else text[:longest].rsplit(' ', 1)[0] + '…'


def release(path):
    """Che cosa dice di sé una release (`.concept/release.md`)."""
    text = _read(os.path.join(path, '.concept', 'release.md'))

    def row(label):
        m = re.search(r'(?m)^(?:- )?%s:\s*(.+)$' % label, text)
        return m.group(1).strip() if m else ''

    def part(title):
        m = re.search(r'(?ms)^## %s[^\n]*\n(.*?)(?=^## |\Z)' % title, text)
        return m.group(1).strip() if m else ''
    made = re.match(r'(.+?)\s+v?(\d[\w.]*)', row('Programma'))
    title = re.search(r'(?m)^# Release:\s*(.+)$', text)
    name, tests = os.path.basename(path), re.match(r'(\d+) su (\d+)', row('Esempi'))
    ongoing, base = [], os.path.join(path, '.concept', 'changes')
    for d in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        state = re.search(r'(?m)^Stato:\s*(\w+)', _read(os.path.join(base, d, 'change.md')))
        if state and state.group(1).lower() != 'verificata':
            ongoing.append(d)
    project = row('Progetto').strip('`')
    return {'path': path, 'name': title.group(1).strip() if name == 'release' and title else name,
            'project': os.path.normpath(os.path.join(path, project)) if project and '<' not in project else None,
            'version': made.group(2) if made else None, 'tests': [int(x) for x in tests.groups()] if tests else None,
            'gaps': len(re.findall(r'(?m)^- L-\d+', part('Lacune'))), 'pending': part('Approvazione').lower().startswith('in attesa'), 'ongoing': ongoing}


def _plain(text):
    return re.sub(r'\s+', ' ', re.sub(r'[*_`]+', '', re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', text))).strip()


def todo(folder):
    """Le voci aperte di `TODO.md`."""
    return [_first(_plain(x)) for x in re.findall(r'(?m)^\s*[-*] \[ \]\s+(.+)$', _read(os.path.join(folder, 'TODO.md')))]


def about(folder):
    """Una frase su che cos'è: da `package.json`, o la prima riga di testo del README."""
    try:
        said = json.loads(_read(os.path.join(folder, 'package.json'))).get('description')
    except (ValueError, AttributeError):
        said = None
    if isinstance(said, str) and said.strip():
        return _first(said)
    text = re.sub(r'(?s)^---\n.*?\n---\n|<!--.*?-->|```.*?```', '', _read(os.path.join(folder, 'README.md')))
    for block in re.split(r'\n\s*\n', text):
        block = block.strip()
        if re.match(r'[#<|>\-=*+]|\d+\.|!?\[', block) and not re.match(r'\*\*\w', block) or len(_plain(block)) < 20 or _plain(block).endswith(':') or re.search(r'nx\.dev|\bNx\b', block):
            continue
        return _first(_plain(block))
    return ''


# ---------------------------------------------------------------- prodotti

def _folders(roots):
    out = {}
    for root in roots:
        try:
            names = sorted(os.listdir(root), key=str.lower)
        except OSError:
            continue
        for name in names:
            path = os.path.join(root, name)
            if not name.startswith('.') and os.path.isdir(path) and any(os.path.exists(os.path.join(path, x)) for x in ('.git', 'concept.md')):
                out.setdefault(key(path), path)
    return out


def _look(path):
    programs, releases = _inside(path)
    return {'path': path, 'name': os.path.basename(path), 'git': git_state(path), 'todo': todo(path), 'about': about(path),
            'programs': programs, 'releases': [release(r) for r in releases]}


def scan(roots):
    """Tutti i prodotti delle cartelle di sviluppo."""
    found = _folders(roots)
    with ThreadPoolExecutor(8) as pool:
        looks = dict(zip(found, pool.map(_look, found.values())))
    main = {k: k for k in looks}  # cartella -> la cartella che dà il nome al prodotto
    for k, x in looks.items():
        if k.endswith('.concept') and k[:-len('.concept')] in looks:
            main[k] = k[:-len('.concept')]
    for k, x in looks.items():  # una release accanto al suo programma
        own = next((r for r in x['releases'] if key(r['path']) == k), None)
        if own and own['project'] and key(own['project']) in looks and main[k] == k and not any(v == k for j, v in main.items() if j != k):
            main[k] = main[key(own['project'])]
    out = []
    for k in looks:
        if main[k] == k:
            out.append(_product([looks[k]] + [x for j, x in looks.items() if j != k and main[j] == k]))
    return out


def _product(parts):
    first = parts[0]
    programs = {key(p): dict(program(p), releases=[]) for x in parts for p in x['programs']}
    loose = []
    for x in parts:
        for r in x['releases']:
            owner = programs.get(key(r['project'])) if r['project'] else None
            if not owner:  # senza `Progetto:`: il programma nella cartella più vicina, risalendo
                up = [p for p in programs if key(r['path']).startswith(p + os.sep)]
                owner = programs[max(up, key=len)] if up else None
            r = dict(r, behind=bool(owner and r['version'] and owner['version'] and r['version'] != owner['version']))
            (owner['releases'] if owner else loose).append(r)
    name = first['name'][:-len('.concept')] if first['name'].endswith('.concept') else first['name']
    root = next((p for p in programs.values() if any(key(p['path']) == key(x['path']) for x in parts)), None)
    lasts = [x['git'] for x in parts if x['git'] and x['git']['last']]
    last = max(lasts, key=lambda g: _instant(g['last']), default=None)
    return {'id': first['path'], 'name': name, 'about': next((x['about'] for x in parts if x['about']), root['about'] if root else ''),
            'last': last and last['last'], 'message': last['message'] if last else '',
            'folders': [{'path': x['path'], 'name': x['name'], 'git': x['git'] and dict(x['git'], dirty=x['git']['dirty'][:SHOWN], count=len(x['git']['dirty']))} for x in parts],
            'programs': list(programs.values()), 'releases': loose, 'todo': [t for x in parts for t in x['todo']][:SHOWN]}


def _instant(text):
    return datetime.datetime.fromisoformat(text.replace('Z', '+00:00')).timestamp()


# ---------------------------------------------------------------- che cosa aspetta

def count(lex, what, n):
    one, many = lex['messages']['home'][what]
    return one if n == 1 else many.format(n=n)


def signs(p, lex):
    """Le etichette di un prodotto, dalla più grave: `bad` qualcosa non va, `half` un lavoro a metà, `todo` che cosa manca.
    `more` dice i particolari, dove servono; `what`
    distingue ciò che la pagina mostra già per esteso."""
    out, all_releases = [], [r for x in p['programs'] for r in x['releases']] + p['releases']

    def add(kind, text, *more, what=None):
        out.append({'kind': kind, 'what': what, 'text': text, 'more': list(more)})

    def tell(k, **values):
        return say(lex, 'home', k, **values)
    for f in p['folders']:
        if not f['git']:
            add('bad', tell('noGit', x=f['name']))
    for x in p['programs']:
        if x.get('broken'):
            add('bad', tell('broken', x=x['name']), x['broken'])
    wrong = [x for x in p['programs'] if x['errors']]
    if wrong:
        add('bad', count(lex, 'errors', sum(x['errors'] for x in wrong)), *['%s: %s' % (x['name'], count(lex, 'errors', x['errors'])) for x in wrong])
    behind = [(r, x) for x in p['programs'] for r in x['releases'] if r['behind']]
    if behind:
        add('half', count(lex, 'behind', len(behind)), *[tell('behindOf', x=r['name'], a='%s %s' % (x['name'], r['version']), b=x['version']) for r, x in behind])
    ongoing = ['%s: %s' % (r['name'], c) for r in all_releases for c in r['ongoing']]
    if ongoing:
        add('half', count(lex, 'ongoing', len(ongoing)), *ongoing)
    dirty, ahead = (sum(f['git'][k] for f in p['folders'] if f['git']) for k in ('count', 'ahead'))
    if dirty:
        add('half', count(lex, 'dirty', dirty), what='dirty')
    if ahead:
        add('half', count(lex, 'ahead', ahead))
    for f in p['folders']:
        if f['git'] and f['git']['last'] and not f['git']['remote']:
            add('todo', tell('noRemote', x=f['name']))
    warned = [x for x in p['programs'] if x['warnings']]
    if warned:
        add('todo', count(lex, 'warnings', sum(x['warnings'] for x in warned)), *['%s: %s' % (x['name'], count(lex, 'warnings', x['warnings'])) for x in warned])
    pending, gaps = [r for r in all_releases if r['pending']], [r for r in all_releases if r['gaps']]
    if pending:
        add('todo', count(lex, 'pending', len(pending)), tell('pendingOf', x=', '.join(r['name'] for r in pending)))
    if gaps:
        add('todo', count(lex, 'gaps', sum(r['gaps'] for r in gaps)), tell('gapsOf', x=', '.join('%s (%d)' % (r['name'], r['gaps']) for r in gaps)))
    if p['todo']:
        add('todo', count(lex, 'todo', len(p['todo'])), what='todo')
    return out
