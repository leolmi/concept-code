"""Ciò che vale per la home e per Atlas insieme: cartelle di sviluppo, lingua, tema, editor, prodotti preferiti; e le note.

Sta in `~/.concept-code/` (o dove dice `CONCEPT_CODE_HOME`), fuori dai progetti: `settings.json` e `notes.json`. Li scrivono
la home, Atlas acceso e il server MCP, che possono essere accesi insieme: si legge, si cambia e si riscrive tenendo un lucchetto.
"""
import contextlib
import datetime
import glob
import json
import os
import re
import secrets
import shutil
import sys
import time

from . import lexicon

THEMES = ('light', 'dark', 'system')
NAMES = {'it': 'Italiano', 'en': 'English', 'es': 'Español', 'de': 'Deutsch', 'zh': '简体中文', 'ja': '日本語'}
EDITORS = [('code', 'VS Code'), ('cursor', 'Cursor'), ('windsurf', 'Windsurf'), ('codium', 'VSCodium'), ('zed', 'Zed'),
           ('subl', 'Sublime Text'), ('idea', 'IntelliJ IDEA'), ('webstorm', 'WebStorm'), ('pycharm', 'PyCharm'),
           ('phpstorm', 'PhpStorm'), ('rider', 'Rider'), ('goland', 'GoLand'), ('clion', 'CLion'), ('rustrover', 'RustRover')]
LONGEST = 5000  # caratteri di una nota


class Refused(ValueError):
    """Una richiesta che non si può accettare: `key` e `values` dicono il perché (`messages.settings`)."""

    def __init__(self, key, **values):
        super().__init__(key)
        self.key, self.values = key, values

    def tell(self, lex):
        return lexicon.say(lex, 'settings', self.key, **self.values)


def folder():
    return os.environ.get('CONCEPT_CODE_HOME') or os.path.join(os.path.expanduser('~'), '.concept-code')


def _path(name):
    return os.path.join(folder(), name)


def _read(name, kind):
    try:
        with open(_path(name), encoding='utf-8-sig') as f:
            found = json.load(f)
        return found if isinstance(found, kind) else kind()
    except (OSError, ValueError):
        return kind()


@contextlib.contextmanager
def _changing(name, kind):
    """Dà il contenuto da cambiare e lo riscrive. Un file rovinato non si perde: resta accanto, con `.broken`."""
    os.makedirs(folder(), mode=0o700, exist_ok=True)
    path, lock = _path(name), _path(name + '.lock')
    until = time.monotonic() + 5
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
            break
        except (FileExistsError, PermissionError):
            if time.monotonic() > until:  # chi lo teneva è stato chiuso a metà
                break
            time.sleep(0.02)
    try:
        if os.path.exists(path):
            try:
                with open(path, encoding='utf-8-sig') as f:
                    whole = isinstance(json.load(f), kind)
            except ValueError:
                whole = False
            if not whole:
                os.replace(path, path + '.broken')
        now = _read(name, kind)
        yield now
        with open(path + '.new', 'w', encoding='utf-8', newline='\n') as f:
            json.dump(now, f, ensure_ascii=False, indent=1)
        for left in range(20, -1, -1):
            try:
                os.replace(path + '.new', path)
                break
            except PermissionError:  # su Windows, se qualcuno lo sta leggendo
                if not left:
                    raise
                time.sleep(0.02)
    finally:
        with contextlib.suppress(OSError):
            os.remove(lock)


def stamp():
    """Cambia quando cambiano le impostazioni o le note."""
    out = []
    for name in ('settings.json', 'notes.json'):
        try:
            out.append(str(os.stat(_path(name)).st_mtime_ns))
        except OSError:
            out.append('0')
    return '-'.join(out)


# ---------------------------------------------------------------- impostazioni

def same(a, b):
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def _texts(x):
    return [t for t in x if isinstance(t, str) and t] if isinstance(x, list) else []


def read():
    s = _read('settings.json', dict)
    return {'folders': _texts(s.get('folders')), 'favorites': _texts(s.get('favorites')),
            'theme': s['theme'] if s.get('theme') in THEMES else 'light',
            'language': s['language'] if s.get('language') in lexicon.LANGUAGES.values() else None,
            'editor': s['editor'] if isinstance(s.get('editor'), str) else None}


def change(asked):
    """Cambia ciò che è chiesto: `theme`, `language` (vuota: automatica), `editor`, e `addFolder`, `dropFolder`, `favorite`,
    `unfavorite` con un percorso. Controlla tutto prima di scrivere."""
    known = {'theme', 'language', 'editor', 'addFolder', 'dropFolder', 'favorite', 'unfavorite'}
    if not isinstance(asked, dict) or not asked or set(asked) - known or any(not isinstance(v, str) for v in asked.values()):
        raise Refused('badRequest')
    if asked.get('theme', 'light') not in THEMES:
        raise Refused('badChoice', x=', '.join(THEMES))
    codes = sorted(lexicon.LANGUAGES.values())
    if asked.get('language') and asked['language'] not in codes:
        raise Refused('badChoice', x=', '.join(codes))
    if asked.get('editor') and asked['editor'] not in {e['id'] for e in editors()}:
        raise Refused('badChoice', x=', '.join(e['id'] for e in editors()))
    add = asked.get('addFolder')
    if add is not None:
        add = os.path.expanduser(add.strip().strip('"'))
        if not os.path.isabs(add) or not os.path.isdir(add):
            raise Refused('notFolder', x=add)
        add = os.path.normpath(add)
    with _changing('settings.json', dict) as s:
        for k in ('theme', 'language', 'editor'):
            if k in asked:
                s[k] = asked[k] or None
        for key, plus, minus in (('folders', add, asked.get('dropFolder')), ('favorites', asked.get('favorite'), asked.get('unfavorite'))):
            have = _texts(s.get(key))
            if minus is not None:
                have = [x for x in have if not same(x, minus)]
            if plus and not any(same(x, plus) for x in have):
                have.append(plus)
            s[key] = have
    return read()


def voice(lex=None):
    """Il lessico con cui parlare: la lingua scelta nelle impostazioni; se è automatica quella di `lex`, il programma, o del sistema.

    Di `lex` restano le parole con cui si legge il programma: cambiano solo i messaggi."""
    chosen = read()['language']
    if not chosen:
        return lex or lexicon.spoken()
    said = lexicon.load(next(k for k, v in lexicon.LANGUAGES.items() if v == chosen))
    return dict(lex, messages=said['messages']) if lex else said


def editors():
    """Gli editor installati: quelli che si lanciano da terminale e, su Windows, quelli di JetBrains."""
    out = []
    for name, title in EDITORS:
        path = shutil.which(name)
        if not path and sys.platform == 'win32':
            spots = [os.path.join(os.environ.get(v, ''), *rest, '*', 'bin', name + '64.exe') for v, rest in
                     (('ProgramFiles', ['JetBrains']), ('LOCALAPPDATA', ['Programs'])) if os.environ.get(v)]
            path = max((p for s in spots for p in glob.glob(s)), key=os.path.getmtime, default=None)
        if path:
            out.append({'id': name, 'name': title, 'path': path})
    return out


def editor():
    found, chosen = editors(), read()['editor']
    return next((e for e in found if e['id'] == chosen), found[0] if found else None)


def for_page(lex, live):
    """Le impostazioni come servono alle pagine. `live`: la pagina ha un server che le può cambiare."""
    s = read()
    out = {'live': bool(live), 'theme': s['theme'], 'words': lex['messages']['settings']}
    if live:
        now = editor()
        out.update(language=s['language'] or '', languages=[[c, NAMES.get(c, n)] for n, c in sorted(lexicon.LANGUAGES.items(), key=lambda x: NAMES.get(x[1], x[0]))],
                   folders=[{'path': f, 'there': os.path.isdir(f)} for f in s['folders']],
                   editor=now and now['id'], editors=[[e['id'], e['name']] for e in editors()])
    return out


# ---------------------------------------------------------------- note

def notes(every=False):
    """Le note da fare, dalla più recente; `every`: anche quelle fatte."""
    good = [n for n in _read('notes.json', list) if isinstance(n, dict) and isinstance(n.get('text'), str) and isinstance(n.get('id'), str)]
    return [n for n in good[::-1] if every or not n.get('done')]


def _now():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


def add_note(text, product=None, name=None):
    text = re.sub(r'\r\n?', '\n', text).strip() if isinstance(text, str) else ''
    if not text or len(text) > LONGEST:
        raise Refused('badNote', n=LONGEST)
    note = {'id': secrets.token_hex(4), 'text': text, 'product': product, 'name': name, 'created': _now()}
    with _changing('notes.json', list) as all_notes:
        all_notes.append(note)
    return note


def close_note(ident):
    """Segna una nota come fatta: non si vede più, ma nel file resta."""
    with _changing('notes.json', list) as all_notes:
        note = next((n for n in all_notes if isinstance(n, dict) and n.get('id') == ident and not n.get('done')), None)
        if note:
            note['done'] = _now()
    if not note:
        raise Refused('noNote', x=ident)
    return note
