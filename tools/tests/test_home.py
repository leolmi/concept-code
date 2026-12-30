"""Test della home (`concept home`): impostazioni, note, prodotti, server e strumenti MCP. `python -I tools/tests/run.py`."""
import http.client
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
sys.path.insert(0, os.path.join(TOOLS, 'tests'))

import isolated  # noqa: E402,F401
from conceptlib import home, lexicon, mcp, products, settings  # noqa: E402

CONCEPT = '# Programma: %s\n\nVersione: %s\nLingua: italiano\n\n## Intento\n\nTenere le prove in ordine.\n'
RELEASE = ('# Release: %s\n\n- Progetto: `%s`\n- Programma: Prova %s\n- Esempi: 3 su 3, 30-12-2026\n\n## Approvazione\n\nin attesa\n\n## Lacune\n\n'
           '- L-01 qui - manca - posta: finta\n')


def write(root, files):
    for name, text in files.items():
        path = os.path.join(root, *name.split('/'))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)


def git(folder, *args):
    subprocess.run(['git', '-c', 'user.name=Prova', '-c', 'user.email=prova@example.com', '-c', 'commit.gpgsign=false', '-C', folder] + list(args),
                   check=True, capture_output=True)


class HomeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.dev, self.own = os.path.join(tmp.name, 'dev'), os.path.join(tmp.name, 'own')
        os.makedirs(self.dev)
        patch = mock.patch.dict(os.environ, {'CONCEPT_CODE_HOME': self.own})
        patch.start()
        self.addCleanup(patch.stop)

    def fill(self):
        """`prova` con il suo programma a parte e una release indietro; `solo` a posto; `appunti` non è un prodotto."""
        write(self.dev, {'prova/README.md': '# Prova\n\n**Un esempio** di prodotto con [un link](x). Altro.\n', 'prova/TODO.md': '- [ ] **Prima** cosa\n- [x] fatta\n',
                         'prova.concept/concept.md': CONCEPT % ('Prova', '1.1'), 'prova-web/.concept/release.md': RELEASE % ('web', '../prova.concept', '1.0'),
                         'prova-web/node_modules/x/concept.md': CONCEPT % ('Altrui', '1.0'), 'solo/a.txt': 'a', 'appunti/a.txt': 'a'})
        for name in ('prova', 'prova-web', 'solo'):
            git(self.dev, 'init', '-q', name)
            git(os.path.join(self.dev, name), 'add', '.')
            git(os.path.join(self.dev, name), 'commit', '-q', '-m', 'Primo')
        write(self.dev, {'prova/nuovo.txt': 'n'})
        git(os.path.join(self.dev, 'solo'), 'remote', 'add', 'casa', 'https://utente:segreto@github.com/tizio/solo.git')
        settings.change({'addFolder': self.dev})


class SettingsTest(HomeTest):
    def test_change(self):
        self.assertEqual(settings.read(), {'folders': [], 'favorites': [], 'theme': 'light', 'language': None, 'editor': None})
        settings.change({'theme': 'dark', 'language': 'de', 'addFolder': self.dev})
        settings.change({'addFolder': self.dev + os.sep, 'favorite': 'x'})
        s = settings.read()
        self.assertEqual((s['theme'], s['language'], s['folders'], s['favorites']), ('dark', 'de', [self.dev], ['x']))
        self.assertEqual(settings.voice()['language'], 'deutsch')
        s = settings.change({'language': '', 'dropFolder': self.dev, 'unfavorite': 'x'})
        self.assertEqual((s['language'], s['folders'], s['favorites']), (None, [], []))
        self.assertTrue(os.path.isdir(self.dev))

    def test_refused(self):
        for asked in ({}, [], {'theme': 'blu'}, {'language': 'fr'}, {'addFolder': 'relativa'}, {'addFolder': self.dev + 'x'}, {'altro': '1'}, {'theme': 1}, {'editor': 'cmd'}):
            with self.subTest(asked=asked), self.assertRaises(settings.Refused) as e:
                settings.change(asked)
            self.assertTrue(e.exception.tell(lexicon.load()))
        self.assertFalse(os.path.exists(os.path.join(self.own, 'settings.json')))

    def test_program_keeps_its_words(self):
        """La lingua scelta cambia le scritte, non le parole con cui si legge il programma."""
        settings.change({'language': 'en'})
        lex = settings.voice(lexicon.load('italiano'))
        self.assertIn('Concetto', lex['declarations'])
        self.assertEqual(lex['messages']['settings']['title'], 'Settings')

    def test_broken_file_is_kept(self):
        write(self.own, {'notes.json': '[{"text": "a metà'})
        self.assertEqual(settings.notes(), [])
        settings.add_note('nuova')
        self.assertTrue(os.path.exists(os.path.join(self.own, 'notes.json.broken')))
        self.assertEqual([n['text'] for n in settings.notes()], ['nuova'])

    def test_notes(self):
        a = settings.add_note('  prima\r\nriga  ')
        settings.add_note('seconda', 'p', 'P')
        self.assertEqual([n['text'] for n in settings.notes()], ['seconda', 'prima\nriga'])
        settings.close_note(a['id'])
        self.assertEqual((len(settings.notes()), len(settings.notes(every=True))), (1, 2))
        for bad in ('  ', None, 'x' * (settings.LONGEST + 1)):
            with self.assertRaises(settings.Refused):
                settings.add_note(bad)
        with self.assertRaises(settings.Refused):
            settings.close_note(a['id'])

    def test_together(self):
        """La home e il server MCP possono scrivere insieme: nessuna nota si perde."""
        all_threads = [threading.Thread(target=settings.add_note, args=('n%d' % i,)) for i in range(12)]
        for t in all_threads:
            t.start()
        for t in all_threads:
            t.join()
        self.assertEqual(len(settings.notes()), 12)


class ProductsTest(HomeTest):
    def test_scan(self):
        self.fill()
        found = {p['name']: p for p in products.scan([self.dev, self.dev + '-manca'])}
        self.assertEqual(sorted(found), ['prova', 'solo'])
        p = found['prova']
        self.assertEqual([f['name'] for f in p['folders']], ['prova', 'prova-web', 'prova.concept'])
        self.assertEqual((p['about'], p['todo'], p['message']), ('Un esempio di prodotto con un link', ['Prima cosa'], 'Primo'))
        self.assertEqual([(x['name'], [(r['name'], r['behind'], r['tests']) for r in x['releases']]) for x in p['programs']], [('Prova', [('prova-web', True, [3, 3])])])
        lex = lexicon.load()
        said = [(s['kind'], s['text']) for s in products.signs(p, lex)]
        for x in (('bad', 'prova.concept senza git'), ('half', '1 release indietro'), ('half', '1 file non committato'), ('todo', 'prova solo su questo computer'),
                  ('todo', '1 aspetto da approvare'), ('todo', '1 lacuna'), ('todo', '1 da fare')):
            self.assertIn(x, said)
        self.assertEqual(found['solo']['folders'][0]['git']['web'], 'https://github.com/tizio/solo')
        self.assertNotIn('segreto', json.dumps(found))

    def test_web(self):
        for url in ('git@github.com:a/b.git', 'https://github.com/a/b', 'ssh://git@github.com:22/a/b.git'):
            self.assertEqual(products.web(url), 'https://github.com/a/b')
        self.assertIsNone(products.web('C:/copie/b.git'))
        self.assertIsNone(products.web('javascript:alert(1)'))


class ServerTest(HomeTest):
    def setUp(self):
        super().setUp()
        self.fill()
        settings.change({'language': 'it'})
        self.opened = []
        self.server, self.url, stop = home.server(port=0, opener=lambda how, path: self.opened.append((how, path)) or True,
                                                  atlas_opener=lambda root, children: self.opened.append(('atlas', root)) or True)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.addCleanup(stop)
        self.host, base = self.url[len('http://'):].split('/', 1)
        self.base = '/' + base

    def ask(self, what='', body=None, base=None, **headers):
        c = http.client.HTTPConnection(self.host, timeout=20)
        c.request('POST' if body is not None else 'GET', (base or self.base) + what, body=None if body is None else json.dumps(body), headers=headers)
        r = c.getresponse()
        text = r.read().decode('utf-8')
        c.close()
        return r.status, text

    def test_page(self):
        status, page = self.ask()
        self.assertEqual(status, 200)
        self.assertIn('I miei prodotti', page)
        self.assertNotRegex(page, r'%[A-Za-z]+%')

    def test_only_from_here(self):
        for what in ('', 'data', 'tick'):
            self.assertEqual(self.ask(what, base='/altro/')[0], 404)
            self.assertEqual(self.ask(what, Host='esempio.it')[0], 404)
        self.assertEqual(self.ask('note', {'text': 'x'}, Origin='http://esempio.it')[0], 404)
        self.assertEqual(settings.notes(), [])

    def test_data_and_open(self):
        d = json.loads(self.ask('data')[1])
        p = next(p for p in d['products'] if p['name'] == 'prova')
        self.assertFalse(p['favorite'])
        settings.change({'favorite': p['id']})
        self.assertTrue(next(p for p in json.loads(self.ask('data')[1])['products'] if p['name'] == 'prova')['favorite'])
        root = p['programs'][0]['path']
        self.assertEqual(self.ask('open', {'path': p['id'], 'with': 'folder'})[0], 200)
        self.assertEqual(self.ask('open', {'path': root, 'with': 'atlas'})[0], 200)
        self.assertEqual(self.opened, [('folder', p['id']), ('atlas', root)])
        for path, how, status in ((self.dev, 'folder', 404), (p['id'], 'atlas', 404), (p['id'], 'cmd', 400), (None, 'folder', 400)):
            self.assertEqual(self.ask('open', {'path': path, 'with': how})[0], status)
        self.assertEqual(len(self.opened), 2)

    def test_notes_and_settings(self):
        self.ask('data')
        before = json.loads(self.ask('tick')[1])['stamp']
        n = json.loads(self.ask('note', {'text': 'Idea', 'product': os.path.join(self.dev, 'prova')})[1])[0]
        self.assertEqual((n['text'], n['name']), ('Idea', 'prova'))
        self.assertNotEqual(json.loads(self.ask('tick')[1])['stamp'], before)
        self.assertEqual(json.loads(self.ask('done', {'id': n['id']})[1]), [])
        self.assertEqual(self.ask('note', {'text': ' '})[0], 400)
        self.assertEqual(json.loads(self.ask('settings', {'theme': 'dark'})[1])['theme'], 'dark')
        self.assertEqual(self.ask('settings', {'theme': 'blu'}), (400, 'Valore non valido. Si può scegliere fra: light, dark, system'))
        self.assertEqual(self.ask('settings', [])[0], 400)

    def test_go(self):
        self.assertFalse(home.go(self.url, 'prova'))  # nessuna pagina in vista
        self.ask('tick')
        got = []
        t = threading.Thread(target=lambda: got.append(home.go(self.url, 'prova')))
        t.start()
        until = time.monotonic() + 4
        while time.monotonic() < until and json.loads(self.ask('tick')[1])['go'] != 'prova':
            time.sleep(0.02)
        t.join()
        self.assertEqual(got, [True])

    def test_mcp(self):
        def use(name, **args):
            r = mcp.answer({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': name, 'arguments': args}}, self.dev)['result']
            return r['isError'], r['content'][0]['text']
        self.assertIn('prova.concept senza git', use('products')[1])
        self.assertIn('prova-web 1.0', use('products', product='PROVA')[1])
        self.assertEqual(use('products', product='boh'), (True, 'Nessun prodotto si chiama boh. Ci sono: prova, solo'))
        self.assertFalse(use('add_note', text='Da fare presto', product='solo')[0])
        n = settings.notes()[0]
        self.assertIn(n['id'], use('notes', product='solo')[1])
        self.assertEqual(use('notes', product='prova')[1], 'Nessuna nota.')
        self.assertFalse(use('close_note', note=n['id'])[0])
        self.assertTrue(use('close_note', note=n['id'])[0])
        self.assertFalse(use('settings', favorite='solo', theme='dark')[0])
        self.assertEqual((settings.read()['favorites'], settings.read()['theme']), ([os.path.join(self.dev, 'solo')], 'dark'))
        self.assertIn('★ solo', use('products')[1])
        self.assertFalse(use('settings', unfavorite='solo', language='auto')[0])
        self.assertEqual((settings.read()['favorites'], settings.read()['language']), ([], None))
        self.assertTrue(use('settings', theme='blu')[0])
        home.announce(self.url)
        with mock.patch.object(mcp.webbrowser, 'open') as opened, mock.patch.object(home, 'light') as light:
            self.assertFalse(use('home', product='solo')[0])
        opened.assert_called_once_with(self.url + '#solo')
        light.assert_not_called()


if __name__ == '__main__':
    unittest.main()
