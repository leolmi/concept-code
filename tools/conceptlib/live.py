"""La mappa accesa (`concept map --open`): una pagina web non può chiedere al sistema operativo di aprire un file,
quindi lo fa per lei questo piccolo server locale.

Risponde solo a questo computer e solo a chi conosce l'indirizzo, che cambia a ogni avvio; apre solo i file del
programma, e non ne scrive nessuno. La pagina si ricalcola a ogni caricamento.
"""
import json
import os
import secrets
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import lexicon, mappage, model

PORT = 48620  # sempre la stessa, se è libera: così il browser ricorda il tema scelto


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


def server(root, opener=open_file, port=PORT):
    """Il server, pronto da avviare, e l'indirizzo della pagina."""
    root, base = os.path.abspath(root), '/%s/' % secrets.token_urlsafe(16)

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
            if not self.allowed(base):
                return self.reply(404, 'Non trovato.')
            try:
                m = model.parse_project(root)
                html = mappage.as_html(mappage.build(m, root, lexicon.load(m['language'])), live=True)
            except Exception as e:  # il programma può essere a metà di una modifica
                return self.reply(500, 'La mappa non si può calcolare adesso: %s\nCorreggi il programma e ricarica.' % e)
            self.reply(200, html, 'text/html')

        def do_POST(self):
            if not self.allowed(base + 'open'):
                return self.reply(404, 'Non trovato.')
            try:
                size = int(self.headers.get('Content-Length', 0))
                asked = json.loads(self.rfile.read(size) if 0 < size < 10000 else b'').get('file')
            except (ValueError, AttributeError):
                return self.reply(400, 'Richiesta non valida.')
            if not isinstance(asked, str):
                return self.reply(400, 'Richiesta non valida.')
            if asked not in {rel for rel, _ in model.find_files(root)}:
                return self.reply(404, 'Il file non fa parte del programma.')
            if not opener(os.path.join(root, *asked.split('/'))):
                return self.reply(500, 'Il sistema non ha trovato un programma con cui aprirlo.')
            self.reply(200, 'Aperto.')

        def log_message(self, *args):
            pass

    try:
        s = _Server(('127.0.0.1', port), Handler)
    except OSError:  # porta occupata: una qualunque
        s = _Server(('127.0.0.1', 0), Handler)
    return s, 'http://127.0.0.1:%d%s' % (s.server_address[1], base)
