"""La mappa accesa (`concept atlas --open`): una pagina web non può chiedere al sistema operativo di aprire un file,
quindi lo fa per lei questo piccolo server locale.

Risponde solo a questo computer e solo a chi conosce l'indirizzo, che cambia a ogni avvio; apre solo i file del
programma, e non ne scrive nessuno. La pagina si ricalcola a ogni caricamento.

La pagina gli dice anche che cosa è stato scelto (`seen`): il server MCP (mcp.py) lo chiede da qui, e così l'AI sa
che cosa la persona sta guardando. Per farsi trovare, la mappa accesa lascia il suo indirizzo in `LIT`.
"""
import hashlib
import json
import os
import secrets
import subprocess
import sys
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import lexicon, mappage, model

PORT = 48620  # sempre la stessa, se è libera: così il browser ricorda il tema scelto
# Un file per ogni mappa accesa. Nella cartella dell'utente, non in quella temporanea: l'indirizzo è riservato a lui.
LIT = os.path.join(os.path.expanduser('~'), '.concept-code', 'lit')


def same(a, b):
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def _card(root):
    return os.path.join(LIT, hashlib.sha256(os.path.normcase(os.path.realpath(root)).encode('utf-8')).hexdigest()[:16] + '.json')


def announce(root, url):
    """Dice al server MCP dove trovare la mappa. Se non si può scrivere, la mappa funziona lo stesso."""
    try:
        os.makedirs(LIT, mode=0o700, exist_ok=True)
        path = _card(root)
        if os.path.exists(path):
            os.remove(path)
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w', encoding='utf-8') as f:
            json.dump({'project': os.path.abspath(root), 'url': url}, f)
    except OSError:
        pass


def withdraw(root, url):
    """Toglie l'indirizzo, se nel frattempo non è diventato quello di un'altra mappa."""
    try:
        with open(_card(root), encoding='utf-8') as f:
            mine = json.load(f)['url'] == url
        if mine:
            os.remove(_card(root))
    except (OSError, ValueError, KeyError):
        pass


def lit_maps():
    """Le mappe accese che rispondono, ognuna con ciò che è stato scelto (`seen`, `None` se nessuna pagina è aperta)."""
    out, ask = [], urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for name in sorted(os.listdir(LIT)) if os.path.isdir(LIT) else []:
        try:
            with open(os.path.join(LIT, name), encoding='utf-8') as f:
                card = json.load(f)
            if not card['url'].startswith('http://127.0.0.1:'):
                continue
            with ask.open(card['url'] + 'seen', timeout=2) as r:
                out.append({'project': card['project'], 'seen': json.loads(r.read().decode('utf-8'))})
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue  # spenta senza salutare, o un file rovinato
    return out


def _clean(asked):
    """Ciò che la pagina dice di avere scelto, ridotto ai campi previsti. `None`: la pagina è stata chiusa."""
    def fields(x, texts):
        out = {k: x[k][:500] for k in texts if isinstance(x.get(k), str)}
        out['line'] = x['line'] if isinstance(x.get('line'), int) else None
        return out
    if not isinstance(asked.get('key'), str):
        return None
    out, many = fields(asked, ('key', 'title', 'element', 'file')), asked.get('issues')
    # Il testo resta intero: serve a ritrovare la segnalazione nel programma attuale.
    cards = [dict(fields(g, ('file', 'element')), text=g['text']) if isinstance(g, dict) and isinstance(g.get('text'), str)
             and isinstance(g.get('file'), str) else None for g in [asked.get('issue')] + (many if isinstance(many, list) else [])]
    if cards[0]:
        out['issue'] = cards[0]
    out['issues'] = [g for g in cards[1:] if g]
    return out


def _run(*command):
    """Vero se il comando è partito. Qualche sistema aspetta che l'editor si chiuda: dopo poco si va avanti."""
    try:
        p = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return False
    try:
        return p.wait(timeout=3) == 0
    except subprocess.TimeoutExpired:
        return True


def open_file(path, platform=sys.platform):
    """Apre il file con il programma che l'utente ha scelto per quel tipo, come un doppio clic. Vero se ci riesce."""
    if platform == 'win32':
        try:
            os.startfile(path)
            return True
        except OSError:  # nessun programma associato: la finestra «Apri con»
            return _run('rundll32.exe', 'shell32.dll,OpenAs_RunDLL', path)
    if platform == 'darwin':
        return _run('open', path) or _run('open', '-t', path)  # -t: l'editor di testo predefinito
    return _run('xdg-open', path) or _run('gio', 'open', path)


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != 'nt'  # su Windows lascerebbe due server sulla stessa porta


def _say(root, key, **values):
    try:
        lex = lexicon.load(model.read_language(root))
    except (OSError, ValueError):  # il programma dichiara una lingua che non c'è
        lex = lexicon.load()
    return lexicon.say(lex, 'live', key, **values)


def server(root, opener=open_file, port=PORT):
    """Il server, pronto da avviare, e l'indirizzo della pagina."""
    root, base = os.path.abspath(root), '/%s/' % secrets.token_urlsafe(16)

    state = {'seen': None}

    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, text, kind='text/plain'):
            body = text.encode('utf-8')
            self.send_response(status)
            for k, v in (('Content-Type', kind + '; charset=utf-8'), ('Content-Length', str(len(body))),
                         ('Cache-Control', 'no-store'), ('Referrer-Policy', 'no-referrer'), ('X-Frame-Options', 'DENY')):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def allowed(self, path):
            host = '127.0.0.1:%d' % self.server.server_address[1]
            return (self.path == path and self.headers.get('Host') == host
                    and self.headers.get('Origin', 'http://' + host) == 'http://' + host)

        def do_GET(self):
            if self.allowed(base + 'seen'):
                return self.reply(200, json.dumps(state['seen'], ensure_ascii=False), 'application/json')
            if not self.allowed(base):
                return self.reply(404, 'Non trovato.')
            try:
                m = model.parse_project(root)
                html = mappage.as_html(mappage.build(m, root, lexicon.load(m['language'])), live=True)
            except Exception as e:  # il programma può essere a metà di una modifica
                return self.reply(500, _say(root, 'broken', error=e))
            self.reply(200, html, 'text/html')

        def do_POST(self):
            try:
                size = int(self.headers.get('Content-Length', 0))
            except ValueError:
                size = 0
            # Si legge anche ciò che si rifiuta: chiudere prima può far perdere la risposta.
            body = self.rfile.read(size) if 0 < size < 1000000 else b''
            seen = self.allowed(base + 'seen')
            if not seen and not self.allowed(base + 'open'):
                return self.reply(404, 'Non trovato.')
            try:
                asked = json.loads(body)
                file = asked.get('file')
            except (ValueError, AttributeError):
                return self.reply(400, 'Richiesta non valida.')
            if seen:
                state['seen'] = _clean(asked)
                return self.reply(200, 'Visto.')
            if not isinstance(file, str):
                return self.reply(400, 'Richiesta non valida.')
            if file not in {rel for rel, _ in model.find_files(root)}:
                return self.reply(404, _say(root, 'notInProgram'))
            if not opener(os.path.join(root, *file.split('/'))):
                return self.reply(500, _say(root, 'noOpener'))
            self.reply(200, 'Aperto.')

        def log_message(self, *args):
            pass

    try:
        s = _Server(('127.0.0.1', port), Handler)
    except OSError:  # porta occupata: una qualunque
        s = _Server(('127.0.0.1', 0), Handler)
    return s, 'http://127.0.0.1:%d%s' % (s.server_address[1], base)
