"""Test della pagina della mappa: `python -I tools/tests/run.py`."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)

from conceptlib import lexicon, mappage, model  # noqa: E402

EXAMPLES = os.path.join(os.path.dirname(TOOLS), 'examples')
LIBRARY = os.path.join(EXAMPLES, 'library')
CARPOOL = os.path.join(EXAMPLES, 'carpool')


def build(path):
    m = model.parse_project(path)
    return mappage.build(m, path, lexicon.load(m['language']))


class MapPageTest(unittest.TestCase):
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

    def test_every_element_starts_with_its_name(self):
        for d in (self.library, self.carpool):
            for i, e in d['elements'].items():
                self.assertIn(e['name'], e['source'][0])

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
        self.assertNotIn('Multe', [x['name'] for x in self.library['examples']])  # un procedimento non è sullo schema

    def test_every_element_has_a_place(self):
        for d in (self.library, self.carpool):
            places = {n['id'] for n in d['nodes']} | {f['id'] for f in d['features']} | {'compito:%d' % k for k in range(len(d['tasks']))}
            for i, e in d['elements'].items():
                self.assertTrue(e['to'] in places or e['to'] == '' or (e['to'] == i and 'text' in e), i)
                self.assertLessEqual(set(e['usedBy']) | {u for r in e['rules'] for u in r['users']}, set(d['elements']))
        e = self.library['elements']
        self.assertEqual((e['Program:Biblioteca']['to'], e['Action:Presta copia']['to']), ('', 'a:Presta copia'))
        self.assertIn('### Multe', e['Procedure:Calcola multa']['source'])  # non è sullo schema: si apre con il suo testo
        self.assertEqual(e['Procedure:Calcola multa']['usedBy'], ['Action:Restituisci copia'])

    def test_what_to_review_after_a_change(self):
        rules = {r['term']: r['users'] for r in self.library['elements']['Concept:Prestito']['rules']}
        self.assertIn('Screen:Banco', rules['scaduto'])
        self.assertNotIn('Action:Restituisci copia', rules['scaduto'])
        self.assertIn('Reaction:Figlio tolto', self.carpool['elements']['Action:Togli figlio']['usedBy'])

    def test_meanings_beside_the_checks(self):
        stops = next(n for n in self.library['nodes'] if n['id'] == 'a:Presta copia')['stops']
        said = {s['text']: [c['term'] for c in s['means']] for s in stops}
        self.assertEqual(said['il Socio non ha Prestiti scaduti'], ['scaduto', 'attivo', 'Data di scadenza'])
        self.assertEqual(said['la Copia è disponibile'], [])

    def test_program_card_and_gaps(self):
        d = self.library
        self.assertTrue(d['intent'] and d['outOfScope'] and d['profiles'] and d['declared'])
        self.assertTrue(all(g['element'] in d['elements'] for g in d['gaps'] if g['element']))
        self.assertEqual(self.carpool['gaps'], [])

    def test_program_with_defects(self):
        # L'hook la rigenera anche mentre il programma è a metà.
        root = os.path.join(TOOLS, 'tests', 'fixtures', 'defects')
        self.assertIn('<title>', mappage.as_html(build(root)))

    def test_page(self):
        html = mappage.as_html(self.library)
        self.assertIn('<title>Atlas di Biblioteca</title>', html)
        data = json.loads(re.search(r'id="data">(.*?)</script>', html, re.S).group(1))
        self.assertEqual((data['live'], len(data['examples'])), (False, len(self.library['examples'])))
        self.assertNotIn(os.path.dirname(TOOLS), html)  # si può passare a qualcuno: niente percorsi di questo computer
        self.assertEqual(html, mappage.as_html(build(LIBRARY)))


class ScriptTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'serve node')
    def test_syntax(self):
        """Un errore di sintassi lascia la pagina vuota, e da qui non si vedrebbe."""
        html = mappage.as_html(build(LIBRARY), live=True)
        for script in re.findall(r'<script(?![^>]*json)[^>]*>(.*?)</script>', html, re.S):
            r = subprocess.run(['node', '--check', '-'], input=script.encode('utf-8'), capture_output=True)
            self.assertEqual(r.returncode, 0, r.stderr.decode('utf-8', 'replace')[-600:])


if __name__ == '__main__':
    unittest.main()
