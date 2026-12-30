"""Test della mappa accesa (`concept atlas --open`): `python -I tools/tests/run.py`."""
import http.client
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)

import isolated  # noqa: E402,F401
from conceptlib import live  # noqa: E402

HELLO = os.path.join(os.path.dirname(TOOLS), 'examples', 'hello')


class Lit(unittest.TestCase):
    def setUp(self):
        self.opened, self.works = [], True
        self.server, self.url = live.server(HELLO, lambda path: self.opened.append(path) or self.works, port=0)
        threading.Thread(target=self.server.serve_forever, args=(0.05,), daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.host, self.base = self.url[len('http://'):].split('/', 1)
        self.base = '/' + self.base

    def ask(self, method, path, body=None, **headers):
        c = http.client.HTTPConnection(self.host, timeout=10)
        self.addCleanup(c.close)
        c.request(method, path, body, headers)
        r = c.getresponse()
        return r.status, r.read().decode('utf-8')


class ServerTest(Lit):
    def open(self, file, **headers):
        return self.ask('POST', self.base + 'open', json.dumps({'file': file}), **headers)

    def test_page(self):
        status, html = self.ask('GET', self.base)
        self.assertEqual(status, 200)
        self.assertIn('<title>Atlas di Saluti</title>', html)
        self.assertIn('"live":true', html)

    def test_opens_a_file_of_the_program(self):
        self.assertEqual(self.open('greetings.concept.md')[0], 200)
        self.assertEqual(self.open('profiles/public-web.profile.concept.md', Origin='http://' + self.host)[0], 200)
        self.assertEqual(self.opened, [os.path.join(HELLO, 'greetings.concept.md'),
                                       os.path.join(HELLO, 'profiles', 'public-web.profile.concept.md')])

    def test_opens_nothing_else(self):
        for f in ('../library/concept.md', os.path.join(HELLO, 'concept.md'), 'README.md', ''):
            self.assertEqual(self.open(f)[0], 404, f)
        self.assertEqual(self.ask('POST', self.base + 'open', 'non è json'.encode())[0], 400)
        self.assertEqual(self.ask('POST', self.base + 'open', '{"file":["concept.md"]}')[0], 400)
        self.assertEqual(self.open(None)[0], 400)
        self.assertEqual(self.opened, [])

    def test_answers_only_to_its_own_page(self):
        self.assertEqual(self.ask('GET', '/')[0], 404)
        self.assertEqual(self.ask('POST', '/open', '{"file":"concept.md"}')[0], 404)
        self.assertEqual(self.open('concept.md', Origin='https://example.org')[0], 404)
        self.assertEqual(self.open('concept.md', Host='example.org')[0], 404)
        self.assertEqual(self.server.server_address[0], '127.0.0.1')
        self.assertEqual(self.opened, [])

    def test_says_when_it_cannot_open(self):
        self.works = False
        status, text = self.open('concept.md')
        self.assertEqual(status, 500)
        self.assertIn('non ha trovato un programma', text)


class ShowTest(Lit):
    """Portare la pagina aperta a una riga: la pagina ascolta su `next/…` e conferma."""

    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for name, value in (('LIT', os.path.join(tmp.name, 'lit')), ('ARRIVES', 0.4)):
            patch = mock.patch.object(live, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        live.announce(HELLO, self.url)

    def page(self, name, confirms=True):
        """Una pagina finta: raccoglie ciò che le arriva e, se è viva, conferma."""
        got, c = [], http.client.HTTPConnection(self.host, timeout=10)
        c.request('GET', self.base + 'next/' + name)
        r = c.getresponse()
        self.addCleanup(c.close)
        if r.status != 200:
            return r.status

        def listen():
            try:
                for row in r:
                    if row.startswith(b'data: '):
                        got.append(json.loads(row[6:]))
                        if confirms:
                            self.ask('POST', self.base + 'shown', json.dumps({'n': got[-1]['n']}))
            except (OSError, ValueError, AttributeError):
                pass
        threading.Thread(target=listen, daemon=True).start()
        time.sleep(0.05)
        return got

    def test_moves_the_page(self):
        got = self.page('a')
        self.assertEqual(live.show(HELLO, 'greetings.concept.md', 9, 'up'), (self.url, True))
        self.assertEqual([got[0][k] for k in ('file', 'line', 'look')], ['greetings.concept.md', 9, 'up'])
        self.assertEqual(got[0]['stamp'], live.stamp(HELLO))
        self.assertIn('"stamp":"%s"' % got[0]['stamp'], self.ask('GET', self.base)[1])

    def test_no_page(self):
        self.assertEqual(live.show(HELLO, 'concept.md', 1), (self.url, False))
        self.page('muta', confirms=False)
        self.assertEqual(live.show(HELLO, 'concept.md', 1), (self.url, False))
        live.withdraw(HELLO, self.url)
        self.assertEqual(live.show(HELLO, 'concept.md', 1), (None, False))

    def test_the_page_seen_last(self):
        a, b = self.page('a'), self.page('b')
        self.assertTrue(live.show(HELLO, 'concept.md', 1)[1])
        self.assertEqual((len(a), len(b)), (0, 1))
        self.ask('POST', self.base + 'seen', json.dumps({'key': '', 'page': 'a'}))
        self.assertTrue(live.show(HELLO, 'concept.md', 1)[1])
        self.assertEqual((len(a), len(b)), (1, 1))

    def test_few_pages_listen(self):
        for k in range(live.PAGES + 1):
            self.assertEqual(self.page('p%d' % k), [])
        self.assertEqual(self.page('p0'), 204)

    def test_refuses(self):
        for body in ({'file': '../library/concept.md', 'line': 1}, {'file': 'README.md', 'line': 1}):
            self.assertEqual(self.ask('POST', self.base + 'show', json.dumps(body))[0], 404)
        for line, look in (('1', None), (0, None), (True, None), (1, 'altro'), (1, ['up'])):
            self.assertEqual(self.ask('POST', self.base + 'show', json.dumps({'file': 'concept.md', 'line': line, 'look': look}))[0], 400)
        self.assertEqual(self.ask('GET', self.base + 'next/a', Host='example.org')[0], 404)
        self.assertEqual(self.ask('GET', self.base + 'next/../x')[0], 404)

    def test_address_of_a_line(self):
        self.assertEqual(live.spot('http://127.0.0.1:1/x/', 'a.concept.md', 3), 'http://127.0.0.1:1/x/#testo%3Aa.concept.md%3A3')


class OpenFileTest(unittest.TestCase):
    """Il comando giusto per ogni sistema, senza aprire niente."""

    def commands(self, platform, results):
        with mock.patch.object(live, '_run', side_effect=results) as run:
            done = live.open_file('/p/concept.md', platform)
        return done, [c.args for c in run.call_args_list]

    def test_windows(self):
        with mock.patch.object(os, 'startfile', create=True) as start:
            self.assertEqual(self.commands('win32', []), (True, []))
            start.assert_called_once_with('/p/concept.md')
        with mock.patch.object(os, 'startfile', create=True, side_effect=OSError):
            self.assertEqual(self.commands('win32', [True]), (True, [('rundll32.exe', 'shell32.dll,OpenAs_RunDLL', '/p/concept.md')]))

    def test_mac(self):
        self.assertEqual(self.commands('darwin', [True]), (True, [('open', '/p/concept.md')]))
        self.assertEqual(self.commands('darwin', [False, True]), (True, [('open', '/p/concept.md'), ('open', '-t', '/p/concept.md')]))

    def test_linux(self):
        self.assertEqual(self.commands('linux', [True]), (True, [('xdg-open', '/p/concept.md')]))
        self.assertEqual(self.commands('linux', [False, False]), (False, [('xdg-open', '/p/concept.md'), ('gio', 'open', '/p/concept.md')]))

    def test_run(self):
        self.assertTrue(live._run(sys.executable, '-c', 'pass'))
        self.assertFalse(live._run(sys.executable, '-c', 'raise SystemExit(3)'))
        self.assertFalse(live._run('programma-che-non-esiste'))


if __name__ == '__main__':
    unittest.main()
