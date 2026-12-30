"""Test della pagina della mappa: `python -I tools/tests/run.py`."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)

import isolated  # noqa: E402,F401
from conceptlib import check, lexicon, mappage, model  # noqa: E402
from conceptlib.lexicon import read_text, write_text  # noqa: E402

EXAMPLES = os.path.join(os.path.dirname(TOOLS), 'examples')
LIBRARY = os.path.join(EXAMPLES, 'library')
CARPOOL = os.path.join(EXAMPLES, 'carpool')
ENGLISH = os.path.join(TOOLS, 'tests', 'fixtures', 'english')
SPANISH = os.path.join(TOOLS, 'tests', 'fixtures', 'spanish')
GERMAN = os.path.join(TOOLS, 'tests', 'fixtures', 'german')
CHINESE = os.path.join(TOOLS, 'tests', 'fixtures', 'chinese')
JAPANESE = os.path.join(TOOLS, 'tests', 'fixtures', 'japanese')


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

    def test_modules_gather_features_information_and_screens(self):
        of = lambda d, kind: {m['name']: m[kind] for m in d['modules'] if m[kind]}  # noqa: E731
        name = {f['id']: f['name'] for f in self.library['features']}
        self.assertEqual({k: [name[i] for i in v] for k, v in of(self.library, 'features').items()}, {
            'Catalogo': ['Consultazione del catalogo', 'Gestione dei libri e delle copie'], 'Soci': ['Gestione dei soci'],
            'Prestiti': ['Prestito e restituzione', 'Controllo delle scadenze']})
        self.assertEqual(of(self.library, 'infos')['Prestiti'], ['Concept:Prestito'])
        for d in (self.library, self.carpool):
            for kind, all_ in (('features', [f['id'] for f in d['features']]), ('infos', [n['id'] for n in d['nodes'] if n['col'] == 'info']),
                               ('screens', [n['id'] for n in d['nodes'] if n['kind'] == 'schermata'])):
                put = [i for m in d['modules'] for i in m[kind]]
                self.assertEqual(len(put), len(set(put)))  # ognuno in un modulo solo
                self.assertEqual(set(put) - set(all_), set())
                if kind != 'screens':
                    self.assertEqual(set(put), set(all_))

    def test_a_component_written_in_another_module_says_so(self):
        # Programmazione settimanale sta in Allenamenti, con tre azioni scritte in Viaggi.
        f = next(f for f in self.carpool['features'] if f['name'] == 'Programmazione settimanale dei trasporti')
        self.assertIn(f['id'], next(m for m in self.carpool['modules'] if m['name'] == 'Allenamenti')['features'])
        self.assertEqual(sorted(n['written'] for n in self.carpool['nodes'] if n['id'] in f['parts'] and 'written' in n), ['Viaggi'] * 3)

    def test_features_declared_in_more_modules_stay_there(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.join(tmp, 'p')
            shutil.copytree(LIBRARY, root)
            path, other = (os.path.join(root, x) for x in ('features.concept.md', 'members.concept.md'))
            text = read_text(path)
            start = text.index('# Funzionalità: Prestito e restituzione')
            end = text.index('\n# ', start) + 1
            write_text(path, text[:start] + text[end:])
            write_text(other, read_text(other).rstrip() + '\n\n' + text[start:end])
            d = build(root)
            name = {f['id']: f['name'] for f in d['features']}
            self.assertIn('Prestito e restituzione', [name[i] for i in next(m for m in d['modules'] if m['name'] == 'Soci')['features']])

    def test_one_module_alone_is_not_a_level(self):
        self.assertEqual(build(os.path.join(EXAMPLES, 'hello'))['modules'], [])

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
        self.assertEqual(re.findall(r'data-mode="(\w*)"', html), ['', 'path', 'up', 'down', 'near'])
        self.assertIn('>Monte</button>', html)


class ChangesTest(unittest.TestCase):
    """Che cosa è cambiato da una revisione, in un repository di prova."""

    def git(self, *args):
        return subprocess.run(['git', '-C', self.root, '-c', 'user.name=t', '-c', 'user.email=t@example.org', '-c', 'commit.gpgsign=false',
                               '-c', 'core.autocrlf=false'] + list(args), capture_output=True, check=True)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = os.path.join(tmp.name, 'library')
        shutil.copytree(LIBRARY, self.root, ignore=shutil.ignore_patterns('concept-atlas.html'))
        self.git('init', '-q')
        self.git('add', '.')
        self.git('commit', '-qm', 'prima')

    def changes(self, since='HEAD'):
        m = model.parse_project(self.root)
        return mappage.build(m, self.root, lexicon.load(m['language']), since)

    def test_changes(self):
        self.assertEqual(self.changes()['changes'], [])
        path = os.path.join(self.root, 'loans.concept.md')
        with open(path, encoding='utf-8') as f:
            text = f.read()
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text.replace('la Copia è disponibile, altrimenti "La copia non è disponibile."',
                                 'la Copia è disponibile, altrimenti "La copia non si può prestare."'))
        d = self.changes()
        c = next(c for c in d['changes'] if c['element'] == 'Action:Presta copia')
        self.assertEqual((c['kind'], c['what'], c['reading'], d['since']), ('changed', 'azione', False, 'HEAD'))
        p = next(p for p in c['props'] if p['label'] == 'Quando')
        self.assertIn('La copia non si può prestare.', p['changed'][0][1])
        self.assertIn('"since":"HEAD"', mappage.as_html(d))

    def test_bad_revision(self):
        for since in ('non-esiste', '--output=x', ''):
            with self.assertRaises(RuntimeError):
                self.changes(since)


class EnglishPageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = build(ENGLISH)

    def test_results_and_actors(self):
        shows = {(w['from'], w['to']) for w in self.d['wires'] if w['kind'] == 'show'}
        self.assertEqual(shows, {('q:My loans', 'Screen:Home'), ('q:Shelf', 'Screen:Home')})
        self.assertEqual({x['actor'] for x in self.d['examples']}, {'Actor:Member'})
        reused = next(x for x in self.d['examples'] if x['name'] == 'Tool on loan')
        self.assertEqual(reused['runs'][0]['given'][0], 'as in Tool available')


def places(d):
    """La pagina con, al posto di ogni nome, dove è dichiarato: ciò che lo stesso programma in due lingue ha in comune."""
    at = lambda x: '%s:%s' % (x['file'], x['line'])  # noqa: E731
    ids = {i: '%s %s' % (i.split(':')[0], at(e)) for i, e in d['elements'].items()}
    ids.update({n['id']: '%s %s' % (n['col'], at(n)) for n in d['nodes'] if n['file']})
    of = lambda i: ids.get(i, i)  # noqa: E731
    data = {x['id']: '%s %s' % (of(x['concept']), at(x)) for x in d['data']}
    return {
        'nodes': {of(n['id']): (n['col'], n.get('feature'), n.get('initial'), sorted(map(of, ['Actor:' + w for w in n['who']])),
                                [(at(s), s['phase'], sorted(map(at, s['means']))) for s in n.get('stops', [])]) for n in d['nodes']},
        'data': {data[x['id']]: (x['derived'], sorted(data[k] for k in x['deps'])) for x in d['data']},
        'wires': {(of(w['from']), of(w['to']), w['kind'], data.get(w.get('data'))): (
            sorted(w['how']), sorted(data[k] for k in w.get('src', [])), sorted(map(of, w.get('via', []))),
            sorted((str(y['file']), y['line'] or 0, y.get('role', '')) for y in w['why'])) for w in d['wires']},
        'examples': {at(x): (of(x['part']), of(x['actor']), [(r['rejected'] is None, r['stop'], r['silent'], len(r['given']))
                                                             for r in x['runs']]) for x in d['examples']},
        'groups': [(of(g['element']), of('Actor:' + g.get('actor', '')), [of(p) for p in g['parts']])
                   for g in d['features'] + d['tasks']],
        'gaps': sorted((g['kind'], g['file'], g['line']) for g in d['gaps']),
        'means': {of(i): sorted(map(at, e['means'])) for i, e in d['elements'].items()},
        'rules': {of(i): sorted((r['line'], sorted(map(of, r['users']))) for r in e['rules']) for i, e in d['elements'].items()},
        'usedBy': {of(i): set(map(of, e['usedBy'])) for i, e in d['elements'].items()}}


class TwoLanguagesTest(unittest.TestCase):
    def test_same_page(self):
        for name in ('hello', 'library'):
            it, en = (places(build(os.path.join(EXAMPLES, n))) for n in (name, name + '-en'))
            used = it.pop('usedBy'), en.pop('usedBy')
            for part in it:
                with self.subTest(program=name, part=part):
                    self.assertEqual(it[part], en[part])
            # In italiano `Prestiti scaduti` è sia l'interrogazione sia i Prestiti che sono scaduti; in inglese
            # `Overdue loans` e `overdue Loans` si distinguono.
            differ = {i for i in used[0] if used[0][i] != used[1][i]}
            self.assertEqual(differ, set() if name == 'hello' else {'info loans.concept.md:11', 'Query loans.concept.md:242'})

    def test_same_page_in_spanish(self):
        for a, b in ((os.path.join(EXAMPLES, 'hello'), os.path.join(EXAMPLES, 'hello-es')), (ENGLISH, SPANISH)):
            one, es = places(build(a)), places(build(b))
            for part in one:
                with self.subTest(program=b, part=part):
                    self.assertEqual(one[part], es[part])

    def test_same_page_in_german(self):
        for a, b in ((os.path.join(EXAMPLES, 'hello'), os.path.join(EXAMPLES, 'hello-de')), (ENGLISH, GERMAN)):
            one, de = places(build(a)), places(build(b))
            for part in one:
                with self.subTest(program=b, part=part):
                    self.assertEqual(one[part], de[part])

    def test_same_page_in_chinese(self):
        for a, b in ((os.path.join(EXAMPLES, 'hello'), os.path.join(EXAMPLES, 'hello-zh')), (ENGLISH, CHINESE)):
            one, zh = places(build(a)), places(build(b))
            for part in one:
                with self.subTest(program=b, part=part):
                    self.assertEqual(one[part], zh[part])

    def test_same_page_in_japanese(self):
        for a, b in ((os.path.join(EXAMPLES, 'hello'), os.path.join(EXAMPLES, 'hello-ja')), (ENGLISH, JAPANESE)):
            one, ja = places(build(a)), places(build(b))
            for part in one:
                with self.subTest(program=b, part=part):
                    self.assertEqual(one[part], ja[part])


class EnglishWordsTest(unittest.TestCase):
    def test_the_page_speaks_the_language_of_the_program(self):
        path = os.path.join(EXAMPLES, 'library-en')
        html = mappage.as_html(build(path))
        self.assertIn('<html lang="en">', html)
        self.assertIn('<title>Atlas of Library</title>', html)
        self.assertNotRegex(html.split('<script type')[0], r'%[a-z]+%|Cerca|Indietro|Vista')
        m = model.parse_project(path)
        text = check.as_text(check.check(m, lexicon.load(m['language'])), lexicon.load(m['language']))
        self.assertIn('goes before', text)
        self.assertIn('Why:\nFMT01 A fixed order helps to find things.', text)
        self.assertIn('0 errors, 0 warnings, 3 format', text)

    def test_the_page_speaks_spanish(self):
        html = mappage.as_html(build(SPANISH))
        self.assertIn('<html lang="es">', html)
        self.assertIn('<title>Atlas de Cobertizo de herramientas</title>', html)

    def test_the_page_speaks_german(self):
        html = mappage.as_html(build(GERMAN))
        self.assertIn('<html lang="de">', html)
        self.assertIn('<title>Atlas von Werkzeugschuppen</title>', html)

    def test_the_page_speaks_chinese(self):
        html = mappage.as_html(build(CHINESE))
        self.assertIn('<html lang="zh">', html)
        self.assertIn('<title>工具房的 Atlas</title>', html)

    def test_the_page_speaks_japanese(self):
        d = build(JAPANESE)
        html = mappage.as_html(d)
        self.assertIn('<html lang="ja">', html)
        self.assertIn('<title>道具小屋の Atlas</title>', html)
        reused = next(x for x in d['examples'] if x['name'] == '道具が貸出中')
        self.assertEqual(reused['runs'][0]['given'][0], '道具が利用可能と同じ')

    def test_a_name_that_looks_like_a_placeholder(self):
        html = mappage.as_html(dict(build(ENGLISH), name='%DATA% "<b>'))
        self.assertIn('<title>Atlas of %DATA% &quot;&lt;b></title>', html)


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
