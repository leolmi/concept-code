"""La mappa accesa (`concept atlas --open`): una pagina web non può chiedere al sistema operativo di aprire un file,
quindi lo fa per lei questo piccolo server locale.

Risponde solo a questo computer e solo a chi conosce l'indirizzo, che cambia a ogni avvio; apre solo i file del
programma, e non ne scrive nessuno: cambia solo le impostazioni (settings.py). La pagina si ricalcola a ogni caricamento.

Nell'altro verso, `concept atlas --at <file>:<riga>` e lo strumento `show` del server MCP portano la pagina aperta
a un punto del programma (`show`): la pagina tiene aperto un filo (`next/…`) e conferma quando ci è arrivata.

La pagina gli dice anche che cosa è stato scelto (`seen`): il server MCP (mcp.py) lo chiede da qui, e così l'AI sa
che cosa la persona sta guardando. Per farsi trovare, la mappa accesa lascia il suo indirizzo in `LIT`.
"""
import hashlib
import json
import os
import queue
import re
import secrets
import subprocess
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import lexicon, mappage, model, settings

PORT = 48620  # sempre la stessa, se è libera: così il browser ricorda il tema scelto
# Un file per ogni mappa accesa. Nella cartella dell'utente, non in quella temporanea: l'indirizzo è riservato a lui.
LIT = os.path.join(os.path.expanduser('~'), '.concept-code', 'lit')
LOOKS = ('all', 'path', 'up', 'down', 'near')  # i modi di guardare della pagina: Tutto, Percorso, Monte, Valle, Vicini
PAGES = 4  # pagine in ascolto: un browser tiene poche connessioni verso lo stesso indirizzo, e servono anche al resto
ARRIVES = 1.5  # secondi entro cui una pagina viva conferma di essersi spostata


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


def _lit_url(root):
    try:
        with open(_card(root), encoding='utf-8') as f:
            url = json.load(f)['url']
        return url if url.startswith('http://127.0.0.1:') else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def lit(root):
    """L'indirizzo della mappa accesa su un programma, se risponde; e se una pagina è aperta."""
    url = _lit_url(root)
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url + 'seen', timeout=2) as r:
            return url, json.loads(r.read().decode('utf-8')) is not None
    except (OSError, ValueError, TypeError):
        return None, False


def show(root, file, line, look=None):
    """Porta Atlas acceso a una riga del programma: l'indirizzo della mappa (`None` se è spenta) e se una pagina si è spostata."""
    url = _lit_url(root)
    if not url:
        return None, False
    ask = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        body = json.dumps({'file': file, 'line': line, 'look': look}).encode('utf-8')
        with ask.open(urllib.request.Request(url + 'show', body), timeout=PAGES * ARRIVES + 4):
            return url, True
    except urllib.error.HTTPError as e:
        with e:
            return (url, False) if e.code == 409 else (None, False)
    except OSError:  # spenta senza salutare
        return None, False


def spot(url, file, line):
    """L'indirizzo della pagina già aperta a quella riga."""
    return url + '#' + urllib.parse.quote('testo:%s:%d' % (file, line), safe='')


def stamp(root):
    """Cambia quando cambia un file del programma: una pagina aperta prima ha le righe di allora."""
    seen = []
    for rel, _ in model.find_files(root):
        st = os.stat(os.path.join(root, *rel.split('/')))
        seen.append((rel, st.st_mtime_ns, st.st_size))
    return hashlib.sha256(repr(seen).encode('utf-8')).hexdigest()[:16]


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


def _voice(root):
    try:
        lex = lexicon.load(model.read_language(root))
    except (OSError, ValueError):  # il programma dichiara una lingua che non c'è
        lex = lexicon.load()
    return settings.voice(lex)


def _say(root, key, **values):
    return lexicon.say(_voice(root), 'live', key, **values)


def server(root, opener=open_file, port=PORT, since=None):
    """Il server, pronto da avviare, e l'indirizzo della pagina. `since`: la revisione git con cui confrontare."""
    root, base = os.path.abspath(root), '/%s/' % secrets.token_urlsafe(16)

    state = {'seen': None, 'n': 0}
    lock, pages, retired, arrived = threading.Lock(), {}, set(), {}  # `pages`: in fondo quella guardata per ultima

    def send(file, line, look):
        """Sposta la pagina guardata per ultima; se è stata chiusa non conferma, e si prova con quella di prima."""
        with lock:
            listening = list(pages.values())[::-1]
        for q in listening:
            with lock:
                state['n'] += 1
                n = state['n']
                done = arrived[n] = threading.Event()
            q.put({'n': n, 'file': file, 'line': line, 'look': look, 'stamp': stamp(root)})
            ok = done.wait(ARRIVES)
            with lock:
                del arrived[n]
            if ok:
                return True
        return False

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

        def listen(self, page):
            """Il filo con una pagina: le dice dove andare. Resta aperto finché la pagina non si chiude."""
            q = queue.Queue()
            with lock:
                if page in retired:
                    return self.reply(204, '')  # il browser non ci riprova
                pages.pop(page, None)
                pages[page] = q
                if len(pages) > PAGES:
                    old = next(iter(pages))
                    retired.add(old)
                    pages.pop(old).put(None)
            try:
                self.send_response(200)
                for k, v in (('Content-Type', 'text/event-stream; charset=utf-8'), ('Cache-Control', 'no-store')):
                    self.send_header(k, v)
                self.end_headers()
                while True:
                    try:
                        go = q.get(timeout=10)
                    except queue.Empty:
                        self.wfile.write(b': \n\n')  # se la pagina non c'è più, qui si scopre
                        continue
                    if go is None:
                        return
                    self.wfile.write(b'data: ' + json.dumps(go).encode('ascii') + b'\n\n')
            except OSError:
                pass
            finally:
                with lock:
                    if pages.get(page) is q:
                        del pages[page]

        def do_GET(self):
            page = re.fullmatch(re.escape(base) + r'next/([a-z0-9]{1,32})', self.path)
            if page and self.allowed(self.path):
                return self.listen(page.group(1))
            if self.allowed(base + 'seen'):
                return self.reply(200, json.dumps(state['seen'], ensure_ascii=False), 'application/json')
            if not self.allowed(base):
                return self.reply(404, 'Non trovato.')
            try:
                now = stamp(root)  # prima di leggere: se un file cambia intanto, la pagina risulta vecchia
                m = model.parse_project(root)
                html = mappage.as_html(mappage.build(m, root, settings.voice(lexicon.load(m['language'])), since), live=now)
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
            what = next((x for x in ('seen', 'open', 'show', 'shown', 'settings') if self.allowed(base + x)), None)
            if not what:
                return self.reply(404, 'Non trovato.')
            try:
                asked = json.loads(body)
                file = asked.get('file')
            except (ValueError, AttributeError):
                return self.reply(400, 'Richiesta non valida.')
            if what == 'settings':
                try:
                    settings.change(asked)
                except settings.Refused as e:
                    return self.reply(400, e.tell(_voice(root)))
                return self.reply(200, json.dumps(settings.for_page(_voice(root), True), ensure_ascii=False), 'application/json')
            if what == 'shown':
                with lock:
                    done = arrived.get(asked['n']) if isinstance(asked.get('n'), int) else None
                if done:
                    done.set()
                return self.reply(200, 'Visto.')
            if what == 'seen':
                state['seen'] = _clean(asked)
                with lock:
                    if isinstance(asked.get('page'), str) and asked['page'] in pages:
                        pages[asked['page']] = pages.pop(asked['page'])
                return self.reply(200, 'Visto.')
            if not isinstance(file, str):
                return self.reply(400, 'Richiesta non valida.')
            if file not in {rel for rel, _ in model.find_files(root)}:
                return self.reply(404, _say(root, 'notInProgram'))
            if what == 'show':
                line, look = asked.get('line'), asked.get('look')
                if type(line) is not int or line < 1 or look not in (None,) + LOOKS:
                    return self.reply(400, 'Richiesta non valida.')
                return self.reply(200, 'Mostrato.') if send(file, line, look) else self.reply(409, 'Nessuna pagina aperta.')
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
