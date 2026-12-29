"""Test della mappa accesa (`concept atlas --open`): `python -I tools/tests/run.py`."""
import http.client
import json
import os
import sys
import threading
import unittest
from unittest import mock

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)

from conceptlib import live  # noqa: E402

HELLO = os.path.join(os.path.dirname(TOOLS), 'examples', 'hello')


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.opened, self.works = [], True
        self.server, self.url = live.server(HELLO, lambda path: self.opened.append(path) or self.works, port=0)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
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
