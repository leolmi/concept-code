"""Test della cartina: `python -I tools/tests/run.py`."""
import json
import os
import re
import sys
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)

from conceptlib import atlas, lexicon, model  # noqa: E402

EXAMPLES = os.path.join(os.path.dirname(TOOLS), 'examples')
LIBRARY = os.path.join(EXAMPLES, 'library')
CARPOOL = os.path.join(EXAMPLES, 'carpool')


def build(path):
    m = model.parse_project(path)
    return atlas.build(m, path, lexicon.load(m['language']))


class AtlasTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library, cls.carpool = build(LIBRARY), build(CARPOOL)

    def wires(self, d, kind, a=None, b=None):
        return [w for w in d['wires'] if w['kind'] == kind and a in (None, w['from']) and b in (None, w['to'])]

    def example(self, d, name):
        return next(x for x in d['examples'] if x['name'] == name)

    def stop(self, d, x, run=0):
        k = x['runs'][run]['stop']
        return None if k is None else next(n for n in d['nodes'] if n['id'] == x['part'])['stops'][k]

    def test_wires_join_nodes_and_data(self):
        for d in (self.library, self.carpool):
            nodes, data = {n['id'] for n in d['nodes']}, {x['id'] for x in d['data']}
            for w in d['wires']:
                self.assertLessEqual({w['from'], w['to']}, nodes)
                self.assertIn(w.get('data', d['data'][0]['id']), data)

    def test_navigation_written_in_full(self):
        # `andare a Scheda socio del Socio di ciascun Prestito`
        self.assertTrue(self.wires(self.library, 'nav', 'Screen:Prestiti scaduti', 'Screen:Scheda socio'))

    def test_notice_goes_through_the_external_system(self):
        w, = self.wires(self.library, 'notify')
        self.assertEqual((w['from'], w['to'], w['via']), ('ExternalSystem:Posta', 'Actor:Socio', ['r:Promemoria di scadenza']))

    def test_every_rejection_finds_its_check(self):
        for d in (self.library, self.carpool, build(os.path.join(EXAMPLES, 'hello'))):
            for x in d['examples']:
                for k, r in enumerate(x['runs']):
                    s = self.stop(d, x, k)
                    self.assertEqual(s and s['message'], r['rejected'], x['name'])

    def test_first_reason_wins(self):
        x = self.example(self.library, 'Più motivi di rifiuto: vale il primo')
        self.assertEqual((x['part'], x['actor'], x['runs'][0]['stop']), ('a:Presta copia', 'Actor:Bibliotecario', 0))

    def test_phases(self):
        # Le precondizioni prima degli effetti, i vincoli dopo.
        self.assertEqual(self.stop(self.library, self.example(self.library, 'Copia non disponibile'))['phase'], 1)
        self.assertEqual(self.stop(self.library, self.example(self.library, 'Limite raggiunto'))['phase'], 2)

    def test_cases(self):
        x = self.example(self.carpool, 'Un martedì di festa')
        self.assertEqual([r['label'] for r in x['runs']][:2], ['Data 2027-01-12', 'Data 2027-01-13'])
        self.assertIn('Data 2027-01-13', x['runs'][1]['when'])
        self.assertIsNone(x['runs'][0]['stop'])
        self.assertEqual(self.stop(self.carpool, x, 1)['message'], "In questa data l'allenamento non c'è.")

    def test_examples_without_an_actor(self):
        self.assertEqual(self.example(self.library, 'Libro presente')['part'], 's:Disponibilità libro')
        still = self.example(self.library, 'Sistema fermo per tutto il giorno')
        self.assertEqual((still['part'], still['actor'], still['runs'][0]['silent']), ('r:Promemoria di scadenza', None, True))
        self.assertFalse(self.example(self.library, 'Promemoria solo a chi scade fra 3 giorni')['runs'][0]['silent'])
        self.assertNotIn('Multe', [x['name'] for x in self.library['examples']])  # un procedimento non è sulla cartina

    def test_program_with_defects(self):
        # L'hook la rigenera anche mentre il programma è a metà.
        root = os.path.join(TOOLS, 'tests', 'fixtures', 'defects')
        self.assertIn('<title>', atlas.as_html(build(root), root, os.path.join(root, 'concept-atlas.html')))

    def test_page(self):
        out = os.path.join(LIBRARY, 'concept-atlas.html')
        html = atlas.as_html(self.library, LIBRARY, out)
        self.assertIn('<title>Cartina di Biblioteca</title>', html)
        data = json.loads(re.search(r'id="data">(.*?)</script>', html, re.S).group(1))
        self.assertEqual((data['root'], len(data['examples'])), ('.', len(self.library['examples'])))
        self.assertEqual(html, atlas.as_html(build(LIBRARY), LIBRARY, out))


if __name__ == '__main__':
    unittest.main()
