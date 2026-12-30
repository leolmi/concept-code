"""La home di Atlas (`concept home`): tutti i prodotti che si gestiscono, con il loro stato, le note e le impostazioni.

È un piccolo server locale come quello di Atlas (live.py): risponde solo a questo computer e solo a chi conosce l'indirizzo, che
cambia a ogni avvio. Apre soltanto le cartelle dei prodotti che ha trovato, nel gestore dei file, nell'editor o in un terminale con
Claude, e Atlas sui loro programmi. Non scrive nei prodotti: scrive solo impostazioni e note (settings.py).

La pagina chiede ogni due secondi se c'è qualcosa di nuovo (`tick`): così vede le note aggiunte da un'AI, e un'AI la può
portare a un prodotto (`go`).
"""
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler

from . import lexicon, live, mappage, products, settings
from .lexicon import LANGUAGES, read_text, say

TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'home.html')
TOOL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'concept.py')
PORT = 48621  # accanto a quella di Atlas
RECENT = 60  # giorni dall'ultimo commit entro cui un prodotto è in lavorazione
LISTENS = 5  # secondi: una pagina che ha chiesto da poco è aperta e in vista
IDLE = 1800  # secondi senza pagine dopo cui si spegne la home che nessuno può fermare con Ctrl+C


# ---------------------------------------------------------------- la home accesa

def _card():
    return os.path.join(settings.folder(), 'home.json')


def announce(url):
    try:
        os.makedirs(settings.folder(), mode=0o700, exist_ok=True)
        if os.path.exists(_card()):
            os.remove(_card())
        with os.fdopen(os.open(_card(), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w', encoding='utf-8') as f:
            json.dump({'url': url}, f)
    except OSError:
        pass


def _announced():
    try:
        with open(_card(), encoding='utf-8') as f:
            url = json.load(f)['url']
        return url if url.startswith('http://127.0.0.1:') else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def withdraw(url):
    if _announced() == url:
        try:
            os.remove(_card())
        except OSError:
            pass


def _ask(url, body=None, timeout=3):
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urllib.request.Request(url, body), timeout=timeout) as r:
        return r.read().decode('utf-8')


def running():
    """L'indirizzo della home accesa, se risponde."""
    url = _announced()
    try:
        return url if url and _ask(url + 'alive') else None
    except (OSError, ValueError):
        return None


def go(url, product):
    """Porta la pagina aperta a un prodotto. Falso se nessuna pagina è in vista."""
    try:
        return bool(_ask(url + 'go', json.dumps({'product': product}).encode('utf-8'), timeout=LISTENS + 3))
    except (OSError, ValueError):
        return False


def light():
    """Accende la home in un processo a sé, che resta quando chi l'ha chiesta si chiude. L'indirizzo, o `None`."""
    flags = {'creationflags': subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP} if sys.platform == 'win32' else {'start_new_session': True}
    try:
        p = subprocess.Popen([sys.executable, '-I', TOOL, 'home', '--alone'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, cwd=os.path.expanduser('~'), **flags)
    except OSError:
        return None
    for _ in range(50):
        time.sleep(0.2)
        url = running()
        if url or p.poll() is not None:
            return url
    return None


# ---------------------------------------------------------------- aprire

def _start(command, folder, console=False):
    """Lancia un programma senza aspettarlo. Le variabili di una sessione di Claude in corso non passano a quella nuova."""
    env = {k: v for k, v in os.environ.items() if not k.startswith('CLAUDE')} if console else None
    flags = {}
    if sys.platform == 'win32':
        flags['creationflags'] = subprocess.CREATE_NEW_CONSOLE if console else subprocess.CREATE_NO_WINDOW
    quiet = {} if console else {k: subprocess.DEVNULL for k in ('stdin', 'stdout', 'stderr')}
    try:
        subprocess.Popen(command, cwd=folder, env=env, **quiet, **flags)
        return True
    except OSError:
        return False


def claude():
    """Come aprire Claude in un terminale, o `None` se manca qualcosa."""
    path = shutil.which('claude')
    if not path or sys.platform == 'win32':
        return path and [path]
    if sys.platform == 'darwin':
        return ['osascript', '-e', 'on run argv', '-e', 'tell application "Terminal" to do script "cd " & quoted form of (item 1 of argv) & " && claude"',
                '-e', 'end run']
    terminal = shutil.which('x-terminal-emulator')
    return terminal and [terminal, '-e', path]


def open_with(how, path):
    """Apre una cartella: `folder`, `editor` o `ai`."""
    if how == 'folder':
        return live.open_file(path)
    if how == 'editor':
        e = settings.editor()
        return bool(e) and _start([e['path'], path], path)
    command = claude()
    return bool(command) and _start(command + ([path] if sys.platform == 'darwin' else []), path, console=True)


def atlas(root, children):
    """Apre Atlas su un programma. Sta in un processo suo: il parser ha una lingua per volta."""
    url, _ = live.lit(root)
    if url:
        return webbrowser.open(url)
    flags = {'creationflags': subprocess.CREATE_NO_WINDOW} if sys.platform == 'win32' else {}
    try:
        child = subprocess.Popen([sys.executable, '-I', TOOL, 'atlas', root, '--open'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, **flags)
    except OSError:
        return False
    children.append((root, child))
    for _ in range(40):
        time.sleep(0.15)
        if child.poll() is not None:
            return False
        if live.lit(root)[0]:
            return True
    return False


# ---------------------------------------------------------------- pagina e server

def find(all_products, asked):
    """Il prodotto con quel percorso o quel nome, o `None`."""
    same = [p for p in all_products if products.key(p['id']) == products.key(asked)] or [p for p in all_products if p['name'].lower() == asked.strip().lower()]
    return same[0] if same else None


def as_html():
    lex, words = settings.voice(), settings.voice()['messages']['home']
    look = read_text(mappage.TEMPLATE)  # colori, caratteri, barra e icone sono quelli di Atlas
    data = {'words': words, 'lang': LANGUAGES[lex['language']], 'recent': RECENT, 'settings': settings.for_page(lex, True), 'ai': bool(claude())}
    return mappage.fill(read_text(TEMPLATE), dict(
        words, settings=lex['messages']['settings']['title'], lang=data['lang'], DATA=mappage.safe(data), SHARED=read_text(mappage.SHARED),
        LOOK=re.search(r'<style>(.*?)</style>', look, re.S).group(1), ICONS=re.search(r'<svg style="display:none">.*?</symbol></svg>', look, re.S).group(0),
        MARK=re.search(r'<link rel="icon".*?</svg>">', look, re.S).group(0)))


def server(port=PORT, opener=open_with, atlas_opener=atlas):
    """Il server, pronto da avviare; l'indirizzo della pagina; e come spegnere gli Atlas accesi da qui."""
    base, children = '/%s/' % secrets.token_urlsafe(16), []
    state = {'known': [], 'stamp': '', 'n': 0, 'go': None, 'seen': 0, 'reached': 0}
    ready = threading.Condition()

    def everything():
        lex, s = settings.voice(), settings.read()
        found = products.scan(s['folders'])
        state['known'] = found
        return {'products': [dict(p, signs=products.signs(p, lex), favorite=any(settings.same(p['id'], f) for f in s['favorites'])) for p in found],
                'notes': settings.notes(), 'settings': settings.for_page(lex, True), 'lang': LANGUAGES[lex['language']]}

    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, text, kind='text/plain'):
            body = text.encode('utf-8')
            self.send_response(status)
            for k, v in (('Content-Type', kind + '; charset=utf-8'), ('Content-Length', str(len(body))),
                         ('Cache-Control', 'no-store'), ('Referrer-Policy', 'no-referrer'), ('X-Frame-Options', 'DENY')):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def give(self, data):
            self.reply(200, json.dumps(data, ensure_ascii=False), 'application/json')

        def allowed(self, path):
            host = '127.0.0.1:%d' % self.server.server_address[1]
            return (self.path == path and self.headers.get('Host') == host
                    and self.headers.get('Origin', 'http://' + host) == 'http://' + host)

        def do_GET(self):
            if self.allowed(base + 'alive'):
                return self.reply(200, 'home')
            if self.allowed(base + 'tick'):
                with ready:
                    state['seen'] = time.monotonic()
                    state['reached'] = state['n']
                    ready.notify_all()
                    return self.give({'stamp': settings.stamp(), 'n': state['n'], 'go': state['go']})
            if self.allowed(base + 'data'):
                return self.give(everything())
            if not self.allowed(base):
                return self.reply(404, 'Non trovato.')
            self.reply(200, as_html(), 'text/html')

        def do_POST(self):
            try:
                size = int(self.headers.get('Content-Length', 0))
            except ValueError:
                size = 0
            body = self.rfile.read(size) if 0 < size < 1000000 else b''
            what = next((x for x in ('settings', 'note', 'done', 'open', 'go') if self.allowed(base + x)), None)
            if not what:
                return self.reply(404, 'Non trovato.')
            try:
                asked = json.loads(body)
            except ValueError:
                asked = None
            if not isinstance(asked, dict):
                return self.reply(400, 'Richiesta non valida.')
            lex = settings.voice()
            try:
                if what == 'settings':
                    settings.change(asked)
                    return self.give(settings.for_page(settings.voice(), True))
                if what == 'note':
                    p = find(state['known'], asked['product']) if isinstance(asked.get('product'), str) else None
                    settings.add_note(asked.get('text'), p and p['id'], p and p['name'])
                    return self.give(settings.notes())
                if what == 'done':
                    settings.close_note(asked.get('id'))
                    return self.give(settings.notes())
            except settings.Refused as e:
                return self.reply(400, e.tell(lex))
            except OSError as e:
                return self.reply(500, say(lex, 'home', 'notSaved', error=e))
            if what == 'go':
                return self.go(asked.get('product'))
            path, how = asked.get('path'), asked.get('with')
            if not isinstance(path, str) or how not in ('folder', 'editor', 'ai', 'atlas'):
                return self.reply(400, 'Richiesta non valida.')
            mine = [x['path'] for p in state['known'] for x in p['programs' if how == 'atlas' else 'folders']]
            path = next((x for x in mine if products.key(x) == products.key(path)), None)
            if not path:
                return self.reply(404, 'Non trovato.')
            if not (atlas_opener(path, children) if how == 'atlas' else opener(how, path)):
                return self.reply(500, say(lex, 'home', 'cannotOpen', x=path))
            self.reply(200, 'Aperto.')

        def go(self, product):
            if not isinstance(product, str):
                return self.reply(400, 'Richiesta non valida.')
            with ready:
                if time.monotonic() - state['seen'] > LISTENS or not state['seen']:
                    return self.reply(409, 'Nessuna pagina in vista.')
                state['n'] += 1
                state['go'], mine = product, state['n']
                done = ready.wait_for(lambda: state['reached'] >= mine, LISTENS)
            self.reply(200, 'Mostrato.') if done else self.reply(409, 'Nessuna pagina in vista.')

        def log_message(self, *args):
            pass

    try:
        s = live._Server(('127.0.0.1', port), Handler)
    except OSError:  # porta occupata: una qualunque
        s = live._Server(('127.0.0.1', 0), Handler)
    s.idle = lambda: time.monotonic() - max(state['seen'], s.born) if not any(c.poll() is None and live.lit(r)[1] for r, c in children) else 0
    s.born = time.monotonic()

    def stop():
        for root, child in children:
            if child.poll() is None:
                url = live.lit(root)[0]
                child.terminate()
                if url:
                    live.withdraw(root, url)
    return s, 'http://127.0.0.1:%d%s' % (s.server_address[1], base), stop


def serve(s, alone=False):
    """Risponde finché non si preme Ctrl+C; se è `alone`, finché qualcuno la guarda."""
    if not alone:
        return s.serve_forever()
    threading.Thread(target=s.serve_forever, daemon=True).start()
    while s.idle() < IDLE:
        time.sleep(30)
    s.shutdown()
