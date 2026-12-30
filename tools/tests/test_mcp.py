"""Test del server MCP (`concept mcp`): `python -I tools/tests/run.py`."""
import http.client
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)

import isolated  # noqa: E402,F401
from conceptlib import live, mcp  # noqa: E402

DEFECTS = os.path.join(TOOLS, 'tests', 'fixtures', 'defects')
EXAMPLES = os.path.join(os.path.dirname(TOOLS), 'examples')
LIBRARY = os.path.join(EXAMPLES, 'library')


def use(name, base=DEFECTS, **args):
    r = mcp.answer({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': name, 'arguments': args}}, base)
    return r['result']['isError'], r['result']['content'][0]['text']


class ToolsTest(unittest.TestCase):
    def ok(self, *a, **k):
        error, text = use(*a, **k)
        self.assertFalse(error, text)
        return text

    def bad(self, *a, **k):
        error, text = use(*a, **k)
        self.assertTrue(error, text)
        return text

    def test_check(self):
        text = self.ok('check')
        self.assertIn('orders.concept.md:30 ERR07: parola vaga "spesso"', text)
        only = self.ok('check', code='err07')
        self.assertTrue(only.startswith('1 segnalazioni, di cui 1 errori.'), only)
        self.assertIn('Perché: Non si può verificare.', only)
        self.assertNotIn('orders.concept.md', self.ok('check', file='stock.concept.md'))
        self.assertIn('Nessuna segnalazione', self.ok('check', code='ERR21'))

    def test_explain(self):
        self.assertIn('Niente parole vaghe', self.ok('explain', code='err07'))
        self.assertIn('non lo cerca', self.ok('explain', code='ERR02'))
        self.assertIn('Che cosa fare', self.ok('explain', code='FMT01'))
        self.assertIn('ERR01', self.bad('explain', code='ERR99'))

    def test_read(self):
        text = self.ok('read', element='Ordine')
        self.assertIn('`Concept:Ordine`', text)
        self.assertIn('29  - Un Ordine è grande', text)
        self.assertIn('ERR01', text)
        self.assertIn('# Indice: Difetti', self.ok('read'))
        self.assertIn('Forse: Ordine', self.bad('read', element='Ordinee'))

    def test_impact(self):
        self.assertIn('da rivedere', self.ok('impact', LIBRARY, element='Prestito'))
        self.assertIn('manca element', self.bad('impact', LIBRARY))

    def test_projects(self):
        self.assertIn('several projects', self.bad('check', EXAMPLES))
        self.assertIn('Biblioteca', self.ok('read', EXAMPLES, project='library'))
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIn('No Concept Code project', self.bad('check', tmp))

    def test_diff_refuses_options(self):
        self.assertIn('non valida', self.bad('diff', since='--output=x'))

    def test_speaks_the_language_of_the_program(self):
        for name, title, users, missing, why in (('en', '# Index: Greetings', 'Used by:', 'No element is called “x”.', 'Why: '), ('es', '# Índice: ', 'Usado por:', 'Ningún elemento', 'Por qué: '),
                                    ('de', '# Index: ', 'Verwendet von:', 'Kein Element', 'Warum: '), ('zh', '# 索引：', '被以下元素使用：', '没有名为', '原因：'),
                                    ('ja', '# 索引：', 'これを使うもの：', '「x」という要素はありません', '理由：')):
            with self.subTest(language=name):
                base = os.path.join(EXAMPLES, 'hello-' + name)
                self.assertTrue(self.ok('read', base).startswith(title))
                action = next(i for i in mcp.Project(base).elements if i.startswith('Action:'))
                self.assertIn(users, self.ok('read', base, element=action))
                self.assertIn(missing, self.bad('read', base, element='x'))
                self.assertIn(why, self.ok('explain', base, code='ERR07'))
        self.assertIn('Rule (in Italian): ', self.ok('explain', TOOLS, code='ERR07'))

    def test_arguments(self):
        self.assertIn('sconosciuto', self.bad('check', altro='x'))
        self.assertIn('testo', self.bad('check', code=7))


class SelectionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patch = mock.patch.object(live, 'LIT', os.path.join(tmp.name, 'lit'))
        patch.start()
        self.addCleanup(patch.stop)

    def light(self, root=DEFECTS):
        server, url = live.server(root, lambda p: True, port=0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        live.announce(root, url)
        return url

    def tell(self, url, body):
        host, base = url[len('http://'):].split('/', 1)
        c = http.client.HTTPConnection(host, timeout=10)
        self.addCleanup(c.close)
        c.request('POST', '/' + base + 'seen', json.dumps(body))
        self.assertEqual(c.getresponse().status, 200)

    def test_off(self):
        error, text = use('current_selection')
        self.assertTrue(error)
        self.assertIn('Atlas non è acceso', text)

    def test_element_and_issues(self):
        url = self.light()
        self.assertIn('nessuna pagina', use('current_selection')[1])
        issue = {'text': 'ERR07: parola vaga "spesso"', 'file': 'orders.concept.md', 'line': 30, 'element': 'Concept:Ordine'}
        self.tell(url, {'key': 'i:Ordine', 'title': 'informazione: Ordine', 'element': 'Concept:Ordine', 'issue': issue})
        text = use('current_selection')[1]
        self.assertIn('Ultima segnalazione cliccata:\n- orders.concept.md:30 ERR07', text)
        self.assertIn('Non si può verificare.', text)
        self.assertIn('29  - Un Ordine è grande', text)
        old = {'text': 'ERR07: parola vaga "circa"', 'file': 'orders.concept.md', 'line': 9}
        self.tell(url, {'key': 'rivedi', 'issues': [issue, old]})
        text = use('current_selection')[1]
        self.assertIn('Segnalazioni scelte per te, da lavorare insieme (2):\n- orders.concept.md:30 ERR07', text)
        self.assertIn('Già risolte, o cambiate dopo che la pagina è stata aperta:\n- orders.concept.md:9', text)
        self.tell(url, {})
        self.assertIn('nessuna pagina', use('current_selection')[1])

    def test_show(self):
        self.assertIn('non è acceso', use('show', LIBRARY, element='Prestito')[1])
        self.light(LIBRARY)
        self.assertIn('nessuna pagina', use('show', LIBRARY, element='Prestito')[1])
        with mock.patch.object(live, 'show', return_value=('http://127.0.0.1:1/x/', True)) as moved:
            for args, line in (({'element': 'Prestito'}, 11), ({'element': 'Data di scadenza'}, 23), ({'element': 'Prestito', 'rule': 'scaduto', 'view': 'up'}, 25), ({'example': 'limite raggiunto'}, 76),
                               ({'file': 'loans.concept.md', 'line': '50'}, 50)):
                error, text = use('show', LIBRARY, **args)
                self.assertFalse(error, text)
                self.assertIn('Atlas ora mostra', text)
                _, file, got, view = moved.call_args.args
                self.assertEqual((file, view), ('loans.concept.md', args.get('view')))
                self.assertEqual(got, line)
        for args, why in (({}, 'Che cosa mostro'), ({'example': 'niente'}, 'Limite raggiunto'), ({'file': '../x.md', 'line': '1'}, 'Non è una riga'),
                          ({'file': 'loans.concept.md', 'line': '0'}, 'Non è una riga'), ({'element': 'Prestito', 'view': 'x'}, 'può essere'), ({'element': 'Prestito', 'rule': 'x'}, 'scaduto (riga 25)')):
            error, text = use('show', LIBRARY, **args)
            self.assertTrue(error)
            self.assertIn(why, text)

    def test_more_maps(self):
        self.light()
        self.light(LIBRARY)
        self.assertIn('più progetti', use('current_selection', os.path.join(EXAMPLES, 'hello'))[1])
        self.assertIn('defects', use('current_selection', DEFECTS)[1])
        self.assertIn('library', use('current_selection', TOOLS, project=LIBRARY)[1])

    def test_withdraw(self):
        url = self.light()
        live.withdraw(DEFECTS, 'http://127.0.0.1:1/altra/')
        self.assertEqual(len(live.lit_maps()), 1)
        live.withdraw(DEFECTS, url)
        self.assertEqual(live.lit_maps(), [])

    def test_survives_a_ruined_file(self):
        os.makedirs(live.LIT)
        for name, text in (('a.json', '{'), ('b.json', '[]'), ('c.json', '{"project":"x","url":"http://example.org/"}')):
            with open(os.path.join(live.LIT, name), 'w') as f:
                f.write(text)
        self.assertEqual(live.lit_maps(), [])


class ProtocolTest(unittest.TestCase):
    def test_session(self):
        lines = [{'id': 0, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18'}}, {'method': 'notifications/initialized'},
                 {'id': 1, 'method': 'tools/list'}, {'id': 2, 'method': 'altro'}, {'id': 3, 'method': 'tools/call', 'params': {'name': 'x'}}]
        text = '\n'.join(json.dumps(x) for x in lines) + '\nnon è json\n'
        out = io.BytesIO()
        mcp.serve(DEFECTS, io.BytesIO(text.encode('utf-8')), out)
        got = [json.loads(x) for x in out.getvalue().decode('utf-8').splitlines()]
        self.assertEqual(got[0]['result']['protocolVersion'], '2025-06-18')
        self.assertEqual({t['name'] for t in got[1]['result']['tools']}, {'check', 'explain', 'read', 'impact', 'diff', 'current_selection', 'show',
                                                                      'home', 'products', 'notes', 'add_note', 'close_note', 'settings'})
        self.assertEqual([t['name'] for t in got[1]['result']['tools'] if not t['annotations']['readOnlyHint']], ['add_note', 'close_note', 'settings'])
        self.assertEqual(got[1]['result']['tools'][0]['title'], 'Controlla')
        self.assertEqual([x['error']['code'] for x in got[2:]], [-32601, -32602, -32700])

    def test_command(self):
        """Dal vero, con git: niente altro su stdout, e git non consuma i messaggi che seguono."""
        ask = [{'id': 1, 'method': 'tools/call', 'params': {'name': 'diff', 'arguments': {}}}, {'id': 2, 'method': 'ping'}]
        r = subprocess.run([sys.executable, '-I', os.path.join(TOOLS, 'concept.py'), 'mcp', LIBRARY], capture_output=True, timeout=60,
                           input='\n'.join(map(json.dumps, ask)).encode('utf-8'))
        got = [json.loads(x) for x in r.stdout.decode('utf-8').splitlines()]
        self.assertEqual([x['id'] for x in got], [1, 2])
        if not got[0]['result']['isError']:  # senza un repository il confronto non c'è
            self.assertIn('# Differenze: Biblioteca', got[0]['result']['content'][0]['text'])


if __name__ == '__main__':
    unittest.main()
