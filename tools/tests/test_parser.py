"""Test del lessico e del parser.

    python -I tools/tests/run.py

I risultati attesi sono in `tests/expected/`; per rigenerarli dopo una modifica voluta:

    CONCEPT_UPDATE_EXPECTED=1 python -I tools/tests/run.py
"""
import copy
import json
import os
import re
import sys
import unittest
from unittest import mock

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)

from conceptlib import check, facts, lexicon, model, structure  # noqa: E402
from conceptlib.lexicon import read_text, write_text  # noqa: E402

REPO = os.path.dirname(TOOLS)
EXPECTED = os.path.join(TOOLS, 'tests', 'expected')
PROJECTS = {
    'library': os.path.join(REPO, 'examples', 'library'),
    'cases': os.path.join(TOOLS, 'tests', 'fixtures', 'cases'),
}


def dump(m):
    return json.dumps(m, ensure_ascii=False, indent=1) + '\n'


class LexiconTest(unittest.TestCase):
    def test_every_language_covers_the_ontology(self):
        self.assertLessEqual({'italiano', 'english', 'español', 'deutsch', '简体中文', '日本語'}, set(lexicon.LANGUAGES))
        for code in lexicon.LANGUAGES.values():
            with self.subTest(language=code):
                self.assertEqual(lexicon.problems(code), [])

    def test_problems_of_a_language(self):
        src = lexicon.source('en')
        del src['words']['Effect']['create'], src['labels']['Action']['who']
        src['words']['Grammar']['invented'] = ['x']
        src['labels']['Screen']['about'] = src['labels']['Screen']['for']
        with mock.patch.object(lexicon, 'source', return_value=src):
            found = lexicon.problems('en')
        self.assertEqual(len(found), 4, found)

    def test_problems_in_the_messages(self):
        good, src = lexicon.source, lexicon.source('en')
        del src['messages']['check']['vague']
        src['messages']['check']['invented'] = src['messages']['why']['ERR01'][0] = 'x' * 61
        src['messages']['page']['line'] = 'Line {number}'
        with mock.patch.object(lexicon, 'source', side_effect=lambda c: src if c == 'en' else good(c)):
            found = lexicon.problems('en')
        self.assertEqual(len(found), 4, found)

    def test_messages_are_all_used(self):
        """Le chiavi usate dagli strumenti e quelle del lessico sono le stesse."""
        said, code = lexicon.load()['messages'], lambda f: read_text(os.path.join(TOOLS, 'conceptlib', f))
        page, shared, home = code('map.html'), code('shared.js'), code('home.html')
        used = {
            'check': set(re.findall(r"(?:r\.say\(\s*|'check', |what = |else )'(\w+)'", code('check.py'))),
            'map': set(re.findall(r"tell\('(\w+)'|else '(\w+)'\)(?=, tell)", code('map.py') + code('mappage.py'))),
            'live': set(re.findall(r"_say\(root, '(\w+)'", code('live.py'))),
            'page': set(re.findall(r'\bT\.(\w+)', page)) | set(re.findall(r'%([a-z]\w+)%', page)) | {'title', 'unnamed'}
            | set(re.findall(r"(?:TR\(|plural\([^']*?, |say\([^']*?, )'(\w+)'", page)) | {'alsoStarted', 'alsoSeen'}}
        kinds = {'added', 'removed', 'renamed', 'changed'}
        command, hook = read_text(os.path.join(TOOLS, 'concept.py')), read_text(os.path.join(os.path.dirname(TOOLS), 'hooks', 'check_concept.py'))
        used.update({
            'index': set(re.findall(r"tell\('(\w+)'", code('index.py'))),
            'diff': kinds | set(re.findall(r"tell\('(\w+)'", code('diff.py'))) | set(re.findall(r"'diff', '(\w+)'", code('diff.py') + code('mappage.py') + code('mcp.py'))),
            'mcp': set(re.findall(r"(?:tell\(|'mcp', |tell\('\w+' if [^']*? else )'(\w+)'", code('mcp.py'))) | {'titles', 'noIssues', 'noExample'},
            'command': set(re.findall(r"_tell\((?:[^',]|'language')*, '(\w+)'", command)) | set(re.findall(r"(?m)^    \('.*', '(\w+)'\),$", command)),
            'language': set(re.findall(r"tell\('(\w+)'", code('lexicon.py'))) | set(lexicon.KINDS.values()),
            'hook': set(re.findall(r"'hook', '(\w+)'", hook)),
            'settings': set(re.findall(r'\bS\.(\w+)', shared + home)) | set(re.findall(r"Refused\('(\w+)'", code('settings.py'))),
            'home': (set(re.findall(r'\bT\.(\w+)', home)) | set(re.findall(r'%([a-z]\w+)%', home)) | set(re.findall(r"(?:TR|many)\('(\w+)'", home))
                     | set(re.findall(r"(?:tell\(|count\(lex, |'home', )'(\w+)'", code('products.py') + code('home.py')))
                     | set(re.findall(r"_say\('(\w+)'", code('mcp.py')))) - {'lang', 'settings'}})
        used['map'] = {x for pair in used['map'] for x in pair if x}
        used['page'] -= {'lang', 'name', 'chiave', 'settings'}
        for part, keys in used.items():
            with self.subTest(part=part):
                self.assertEqual(keys, set(said[part]))

    def test_declarations(self):
        lex = lexicon.load('italiano')
        self.assertEqual(lex['declarations']['Concetto']['class'], 'Concept')
        self.assertEqual(lex['declarations']['Sistema esterno']['class'], 'ExternalSystem')
        self.assertFalse(lex['declarations']['Garanzie']['named'])
        labels = {c['label'] for c in lex['classes']['Action']['clauses']}
        self.assertEqual(labels, {'Chi:', 'Richiede:', 'Quando:', 'Effetto:', 'Restituisce:'})

    def test_values(self):
        values = lexicon.load('italiano')['values']
        self.assertEqual(values['Convention']['timeZone'], ['Fuso orario'])
        self.assertEqual(values['ValueType']['amount'], ['importo'])
        self.assertIn('suo', values['Diagnostic']['pronoun'])
        self.assertEqual(model.value_of('ValueType', 'testo, formato "C-"'), 'text')
        self.assertEqual(model.value_of('ValueType', 'quantità in kg'), 'quantity')
        self.assertIsNone(model.value_of('ValueType', 'indirizzo email'))

    def test_attribute_rejection_message(self):
        a = model.parse_attribute('un Nome (testo), unico, altrimenti "Esiste già, con questo nome."')
        self.assertEqual(a['rejectionMessage'], 'Esiste già, con questo nome.')
        self.assertEqual((a['name'], a['unique'], a.get('qualifiers')), ('Nome', True, None))

    def test_forms_come_from_lexicon(self):
        lex = copy.deepcopy(lexicon.load('italiano'))
        lex['values']['Effect']['create'] = ['makes']
        lex['values']['Grammar']['indefiniteArticle'] = ['a', 'an']
        lex['values']['Attribute']['optional'] = ['optional']
        try:
            model.use_lexicon(lex)
            e = model.classify_effect('makes a Loan with the data', model.Terms())
            self.assertEqual((e['kind'], e['subject']), ('Create', 'Loan with the data'))
            a = model.parse_attribute('a Note (testo), optional')
            self.assertEqual((a['name'], a['cardinality'], a.get('optional')), ('Note', '0..1', True))
            self.assertIsNone(model.classify_effect('si crea un Prestito', model.Terms())['kind'])
        finally:
            model.use_lexicon(lexicon.load('italiano'))


def without_kinds(m):
    """`shape` senza la classe dei riferimenti: `die Nachricht Quittung`, `消息收据` la dicono, `the message Receipt` no."""
    for e in m['elements']:
        for r in e['refs']:
            r.pop('class', None)
    return shape(m)


def shape(x, key=None):
    """Un modello senza nomi e testi: resta ciò che due programmi uguali in lingue diverse hanno in comune.

    Non i termini, né `as` nei riferimenti: quali parole siano forme dello stesso termine dipende dalla
    lingua (in italiano `Saluti` e `Saluta` hanno la stessa chiave, `Greetings` e `Greet` no).
    """
    same = {'class', 'kind', 'in', 'cardinality', 'valueType', 'tableKind', 'area', 'constraintKind', 'file'}
    if isinstance(x, dict):
        return {k: shape(v, k) for k, v in x.items() if k not in ('language', 'lexicon', 'project', 'terms', 'as')}
    if isinstance(x, list):
        # L'ordine dei riferimenti segue quello delle parole nella frase.
        out = [shape(v, key) for v in x]
        return sorted(out, key=lambda v: json.dumps(v, sort_keys=True)) if key == 'refs' else out
    return x if not isinstance(x, str) or key in same else '·'


class EnglishTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = model.parse_project(os.path.join(TOOLS, 'tests', 'fixtures', 'english'))
        cls.e = {e['id']: e for e in cls.m['elements']}

    def test_same_program_in_two_languages(self):
        for name in ('hello', 'library'):
            with self.subTest(program=name):
                it, en = (model.parse_project(os.path.join(REPO, 'examples', n)) for n in (name, name + '-en'))
                self.assertEqual((it['lexicon'], en['lexicon']), ('it', 'en'))
                self.assertEqual(shape(it), shape(en))
                found = [[(f['code'], f['file'], f['line']) for f in check.check(m, lexicon.load(m['language']))] for m in (it, en)]
                self.assertEqual(*found)

    def test_same_program_in_spanish(self):
        examples, fixtures = os.path.join(REPO, 'examples'), os.path.join(TOOLS, 'tests', 'fixtures')
        for a, b in ((os.path.join(examples, 'hello'), os.path.join(examples, 'hello-es')),
                     (os.path.join(fixtures, 'english'), os.path.join(fixtures, 'spanish'))):
            with self.subTest(program=b):
                one, es = model.parse_project(a), model.parse_project(b)
                self.assertEqual(es['lexicon'], 'es')
                self.assertEqual(shape(one), shape(es))

    def test_same_program_in_german(self):
        examples, fixtures = os.path.join(REPO, 'examples'), os.path.join(TOOLS, 'tests', 'fixtures')
        for a, b in ((os.path.join(examples, 'hello'), os.path.join(examples, 'hello-de')),
                     (os.path.join(fixtures, 'english'), os.path.join(fixtures, 'german'))):
            with self.subTest(program=b):
                one, de = model.parse_project(a), model.parse_project(b)
                self.assertEqual(de['lexicon'], 'de')
                self.assertEqual(without_kinds(one), without_kinds(de))

    def test_same_program_in_chinese(self):
        examples, fixtures = os.path.join(REPO, 'examples'), os.path.join(TOOLS, 'tests', 'fixtures')
        for a, b in ((os.path.join(examples, 'hello'), os.path.join(examples, 'hello-zh')),
                     (os.path.join(fixtures, 'english'), os.path.join(fixtures, 'chinese'))):
            with self.subTest(program=b):
                one, zh = model.parse_project(a), model.parse_project(b)
                self.assertEqual(zh['lexicon'], 'zh')
                self.assertEqual(without_kinds(one), without_kinds(zh))

    def test_same_program_in_japanese(self):
        examples, fixtures = os.path.join(REPO, 'examples'), os.path.join(TOOLS, 'tests', 'fixtures')
        for a, b in ((os.path.join(examples, 'hello'), os.path.join(examples, 'hello-ja')),
                     (os.path.join(fixtures, 'english'), os.path.join(fixtures, 'japanese'))):
            with self.subTest(program=b):
                one, ja = model.parse_project(a), model.parse_project(b)
                self.assertEqual(ja['lexicon'], 'ja')
                self.assertEqual(without_kinds(one), without_kinds(ja))

    def test_no_findings(self):
        fixtures, examples = os.path.join(TOOLS, 'tests', 'fixtures'), os.path.join(REPO, 'examples')
        for path in (os.path.join(fixtures, 'english'), os.path.join(examples, 'hello-en'),
                     os.path.join(fixtures, 'spanish'), os.path.join(examples, 'hello-es'),
                     os.path.join(fixtures, 'german'), os.path.join(examples, 'hello-de'),
                     os.path.join(fixtures, 'chinese'), os.path.join(examples, 'hello-zh'),
                     os.path.join(fixtures, 'japanese'), os.path.join(examples, 'hello-ja')):
            m = model.parse_project(path)
            self.assertEqual(check.check(m, lexicon.load(m['language'])), [])

    def test_effects(self):
        kinds = {i: [x['kind'] for x in e['effects']] for i, e in self.e.items() if e.get('effects')}
        self.assertEqual(kinds['Action:Borrow'], ['Create', 'Set', 'Request'])
        self.assertEqual(kinds['Reaction:Loan notice'], ['Send', 'Increase'])
        loan, _, ask = self.e['Action:Borrow']['effects']
        self.assertTrue(loan['subject'].startswith('Loan with Neighbor'))
        self.assertEqual((ask['system'], ask['capability']), ('Mail', 'Send message'))

    def test_a_created_concept_triggers_the_reaction(self):
        self.assertEqual(facts.trigger_of(self.e['Reaction:Loan notice']), ('Create', 'Loan'))
        self.assertIn(('Create', 'Loan'), facts.facts_of(self.e['Action:Borrow']))

    def test_rules(self):
        self.assertEqual([r['kind'] for r in self.e['Concept:Loan']['rules']],
                         ['NamedCondition', 'NamedCondition', 'Derivation', 'Constraint', 'Constraint'])

    def test_inflected_terms(self):
        for language, term, yes, no in (
                ('english', 'Loan', ('Loan', 'Loans'), ('Loaned',)), ('english', 'Category', ('Categories',), ('Categor',)),
                ('english', 'Status', ('Status', 'Statuses'), ('Statu',)), ('english', 'Title', ('Titles',), ('Titli',)),
                ('español', 'vencido', ('vencida', 'vencidos', 'vencidas'), ('vencimiento',)),
                ('español', 'Devolución', ('Devoluciones',), ('Devoluto',)), ('español', 'Orden', ('Órdenes',), ('Ordenador',)),
                ('italiano', 'Figlio', ('Figlio', 'Figli'), ('Figliolo',)), ('italiano', 'aperta', ('aperto', 'aperte'), ('apert\u00f9ra',)),
                ('italiano', 'Banca', ('Banca', 'Banche'), ('Banco di prova',))):
            model.use_lexicon(lexicon.load(language))
            rx = model.loose(term)
            with self.subTest(term=term):
                self.assertTrue(all(rx.fullmatch(x) for x in yes))
                self.assertFalse(any(rx.fullmatch(x) for x in no))
        model.use_lexicon(lexicon.load('english'))

    def test_plurals(self):
        model.use_lexicon(lexicon.load('english'))
        try:
            for one, many in (('Loan', 'Loans'), ('Category', 'Categories'), ('Class', 'Classes'), ('Box', 'Boxes'),
                              ('Note', 'Notes'), ('Batch', 'Batches'), ('Day', 'Days')):
                self.assertEqual(model.term_key(one), model.term_key(many), one)
                self.assertTrue(model.same_name(one, many), one)
            for a, b in (('Party', 'Part'), ('Store', 'Story'), ('Status', 'State')):
                self.assertNotEqual(model.term_key(a), model.term_key(b), a)
        finally:
            model.use_lexicon(lexicon.load('italiano'))

    def test_plurals_in_spanish(self):
        model.use_lexicon(lexicon.load('español'))
        try:
            for one, many in (('Libro', 'Libros'), ('Autor', 'Autores'), ('Clase', 'Clases'), ('Mes', 'Meses'), ('País', 'Países'),
                              ('Vez', 'Veces'), ('Enlace', 'Enlaces'), ('Devolución', 'Devoluciones'), ('Almacén', 'Almacenes'),
                              ('Imagen', 'Imágenes'), ('Orden', 'Órdenes'), ('Origen', 'Orígenes'), ('Interés', 'Intereses'),
                              ('Autobús', 'Autobuses'), ('Menú', 'Menús'), ('Carácter', 'Caracteres'), ('Ley', 'Leyes')):
                self.assertEqual(model.term_key(one), model.term_key(many), one)
                self.assertTrue(model.same_name(one, many), one)
                self.assertTrue(model.loose(one).fullmatch(many), one)
            for a, b in (('Mes', 'Mesa'), ('Orden', 'Ordenador'), ('Cuenta', 'Cuento de hadas'), ('Préstamo', 'Prestado')):
                self.assertNotEqual(model.term_key(a), model.term_key(b), a)
        finally:
            model.use_lexicon(lexicon.load('italiano'))

    def test_plurals_in_german(self):
        model.use_lexicon(lexicon.load('deutsch'))
        try:
            for one, others in (('Werkzeug', 'Werkzeuge Werkzeugen Werkzeugs'), ('Nachbar', 'Nachbarn'), ('Kategorie', 'Kategorien'),
                                ('Vertrag', 'Verträge Verträgen Vertrages'), ('Handbuch', 'Handbücher Handbüchern Handbuchs'),
                                ('Kundin', 'Kundinnen'), ('Mitglied', 'Mitglieder Mitgliedern'), ('Ergebnis', 'Ergebnisse Ergebnisses'),
                                ('Startdatum', 'Startdaten'), ('Konto', 'Konten'), ('Gerät', 'Geräte Geräten'), ('Gelände', 'Geländes'),
                                ('Name', 'Namen Namens'), ('Länge', 'Längen')):
                for other in others.split():
                    self.assertEqual(model.term_key(one), model.term_key(other), other)
                    self.assertTrue(model.same_name(one, other), other)
                    self.assertTrue(model.loose(one).fullmatch(other), other)
            for a, b in (('Kauf', 'Käufer'), ('Spiel', 'Spieler'), ('Lehre', 'Lehrer'), ('Bild', 'Bildung'), ('Kunde', 'Kundin')):
                self.assertNotEqual(model.term_key(a), model.term_key(b), a)
                self.assertFalse(model.loose(a).fullmatch(b), a)
            # Solo le parole minuscole si declinano come aggettivi.
            self.assertTrue(all(model.loose('aktiv').fullmatch(x) for x in ('aktive', 'aktiven', 'aktiver', 'aktives', 'aktivem')))
        finally:
            model.use_lexicon(lexicon.load('italiano'))


class RangeTest(unittest.TestCase):
    def test_bounds_said_or_not(self):
        lex = lexicon.load('english')
        model.use_lexicon(lex)
        self.addCleanup(model.use_lexicon, lexicon.load('italiano'))
        w = check.Words(lex)
        for text, found in (('between 100 and 500', True), ('between 100 and 500, or more', True),
                            ('between 100 and 500 (inclusive)', False), ('between 1 and 5 (exclusive)', False)):
            self.assertEqual(bool(w.range.search(text)), found, text)


class GermanVerbTest(unittest.TestCase):
    """In tedesco il verbo si divide, o sta in fondo alla frase."""

    def setUp(self):
        model.use_lexicon(lexicon.load('deutsch'))
        self.addCleanup(model.use_lexicon, lexicon.load('italiano'))

    def test_effects(self):
        for text, kind, parts in (
                ('eine Ausleihe wird mit Startdatum heute erstellt', 'Create', ('', 'Ausleihe mit Startdatum heute')),
                ('eine Ausleihe erstellt wird', 'Create', ('', 'Ausleihe')),
                ('der Status wird auf aktiv gesetzt', 'Set', ('der Status ', ' aktiv')),
                ('die Ausleihe wird gelöscht', 'Delete', ('die Ausleihe ', '')),
                # Vale il verbo della frase principale, e mai uno tra virgolette.
                ('der Status wird auf aktiv gesetzt, wenn eine Ausleihe erstellt wird', 'Set',
                 ('der Status ', ' aktiv, wenn eine Ausleihe erstellt wird')),
                ('die Notiz wird auf "wird erstellt" gesetzt', 'Set', ('die Notiz ', ' "wird erstellt"'))):
            with self.subTest(text=text):
                self.assertEqual(model.classify_effect(text, model.Terms())['kind'], kind)
                self.assertEqual(model.effect_parts(text), parts)

    def test_navigation(self):
        for text in ('zum Bildschirm Regal', 'zum Bildschirm Regal gehen', 'zurück zu Regal', 'zu Regal wechseln, wenn offen'):
            self.assertEqual(model.parse_allows({'line': 1, 'text': text}, model.Terms()).get('target'), 'Regal', text)

    def test_executed_action(self):
        terms = model.Terms()
        for name, cls in (('Mitglied', 'Actor'), ('Werkzeug', 'Concept'), ('Werkzeug ausleihen', 'Action')):
            terms.define(name, cls, name, 'f', 1)
        for text in ('ein Mitglied Werkzeug ausleihen mit Werkzeug "Bohrer" ausführt.',
                     'ein Mitglied führt Werkzeug ausleihen mit Werkzeug "Bohrer" aus.'):
            self.assertEqual(model._executed(text, terms), 'Werkzeug ausleihen')
        self.assertIsNone(model._executed('ein Mitglied "ausführt" schreibt', terms))

    def test_a_hyphen_makes_another_noun(self):
        terms = model.Terms()
        terms.define('E-Mail', 'Attribute', 'x', 'f', 1)
        self.assertEqual([t for t, _ in terms.find('die E-Mail und die E-Mail-Adresse')[0]], ['E-Mail'])
        self.assertFalse(model.loose('E-Mail').search('die E-Mail-Adresse'))


class ChineseTest(unittest.TestCase):
    """Senza spazi né maiuscole, e con il proprietario davanti al dato."""

    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(model.use_lexicon, lexicon.load('italiano'))
        cls.m = model.parse_project(os.path.join(TOOLS, 'tests', 'fixtures', 'chinese'))
        cls.e = {e['id']: e for e in cls.m['elements']}

    def setUp(self):
        model.use_lexicon(lexicon.load('简体中文'))
        model.know(self.m)

    def test_values(self):
        loan, status, ask = self.e['Action:借用工具']['effects']
        self.assertEqual([x['kind'] for x in (loan, status, ask)], ['Create', 'Set', 'Request'])
        self.assertTrue(loan['subject'].startswith('借用记录'))
        self.assertEqual((status['value'], ask['system'], ask['capability']), ('已借出', '邮件服务', '发送消息'))
        self.assertEqual(facts.trigger_of(self.e['Reaction:借用通知']), ('Create', '借用记录'))
        active, late, due, _, fixed = self.e['Concept:借用记录']['rules']
        self.assertEqual((active['term'], late['term'], late['subject']), ('有效', '逾期', '借用记录'))
        self.assertEqual((due['kind'], fixed['constraintKind']), ('Derivation', 'change'))
        self.assertEqual([t['text'] for t in self.m['terms'] for d in t['definedBy'] if d.get('derived')], ['到期日期'])

    def test_effects(self):
        terms = model.Terms()
        for name in ('借用记录', '发送消息', '创建通知'):
            terms.define(name, 'Attribute', name, 'f', 1)
        model.know({'terms': list(terms.defs.values()), 'elements': []})
        for text, kind, parts in (
                ('创建一个借用记录，其中工具为该工具', 'Create', ('', '借用记录，其中工具为该工具')),
                ('一个借用记录被创建时', 'Create', ('', '借用记录时')),
                ('借用记录的状态变为有效', 'Set', ('借用记录的状态', '有效')),
                # Un verbo dentro un nome non è l'effetto, se fuori ce n'è un altro.
                ('借用记录的次数增加1', 'Increase', ('借用记录的次数', '1')),
                ('将创建通知发送给邻居', 'Send', ('将创建通知', '给邻居')),
                ('删除借用记录', 'Delete', ('', '借用记录'))):
            with self.subTest(text=text):
                self.assertEqual(model.classify_effect(text, terms)['kind'], kind)
                self.assertEqual(model.effect_parts(text), parts)

    def test_a_name_inside_a_longer_one(self):
        model.know({'terms': [{'text': x} for x in ('工具', '工具架', '添加工具', '借用工具记录')], 'elements': [{'states': ['不可用', '可用']}]})
        rx = model.loose('工具')
        self.assertEqual([m.start() for m in rx.finditer('工具架和工具，添加工具，借用工具记录，工具')], [4, 19])
        self.assertFalse(model.loose('可用').search('不可用'))
        self.assertTrue(model.loose('可用').search('工具可用'))

    def test_unique_within(self):
        self.assertEqual(model.parse_attribute('一个名称 (文本), 在类别内唯一')['unique'], '类别')
        self.assertIs(model.parse_attribute('一个名称 (文本), 唯一')['unique'], True)

    def test_words_of_the_check(self):
        w = check.Words(lexicon.load('简体中文'))
        self.assertEqual([m.group(1) for m in w.pronoun.finditer('其他工具, 其中它的名称')], ['它'])
        self.assertTrue(w.day_unit.search('14天'))
        self.assertFalse(w.day_unit.search('今天'))
        self.assertTrue(w.range.search('介于100和500之间'))
        self.assertFalse(w.range.search('介于100和500之间 (含两端)'))


class JapaneseTest(unittest.TestCase):
    """Il verbo in fondo: ciò che regge gli sta davanti."""

    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(model.use_lexicon, lexicon.load('italiano'))
        cls.m = model.parse_project(os.path.join(TOOLS, 'tests', 'fixtures', 'japanese'))
        cls.e = {e['id']: e for e in cls.m['elements']}

    def setUp(self):
        model.use_lexicon(lexicon.load('日本語'))
        model.know(self.m)

    def terms(self):
        terms = model.Terms()
        for cls, name in (('Concept', '貸出'), ('Actor', '会員'), ('Actor', '管理者'), ('Screen', '返却窓口'), ('Screen', '入力画面'),
                          ('ExternalSystem', 'メールサービス'), ('Capability', '通知送信')):
            terms.define(name, cls, name, 'f', 1)
        return terms

    def test_values(self):
        loan, status, ask = self.e['Action:借用']['effects']
        self.assertEqual([x['kind'] for x in (loan, status, ask)], ['Create', 'Set', 'Request'])
        self.assertTrue(loan['subject'].startswith('貸出'))
        self.assertEqual((status['value'], ask['system'], ask['capability']), ('貸出中', 'メールサービス', '通知送信'))
        self.assertEqual(facts.trigger_of(self.e['Reaction:貸出通知']), ('Create', '貸出'))
        self.assertEqual(self.e['Reaction:毎日の催促']['schedule'], '毎日08:00')
        active, late, due, _, fixed = self.e['Concept:貸出']['rules']
        self.assertEqual((active['term'], late['term'], late['subject']), ('有効', '延滞', '貸出'))
        self.assertEqual((active['condition'], due['kind'], fixed['constraintKind']), ('返却日が空の', 'Derivation', 'change'))
        self.assertEqual([t['text'] for t in self.m['terms'] for d in t['definedBy'] if d.get('derived')], ['返却期限'])
        mail = self.e['ExternalSystem:メールサービス']['capabilities'][0]
        self.assertEqual((mail['name'], mail['inputs'], mail['outcomes']), ('通知送信', '宛先', ['送信済み', '拒否']))
        self.assertEqual([x.get('rejected') for x in self.e['Action:借用']['examples']],
                         [None, 'この道具は利用できません。', 'この隣人の貸出が多すぎます。'])

    def test_effects(self):
        for text, kind, parts in (
                ('開始日を今日として、貸出を作成する', 'Create', ('', '貸出, 開始日を今日として')),
                ('隣人が会員なら、貸出を作成する', 'Create', ('隣人が会員なら, ', '貸出')),
                ('貸出が作成されたとき', 'Create', ('', '貸出')),
                ('道具の状態を貸出中にする', 'Set', ('道具の状態', '貸出中')),
                # Conta il verbo che chiude la frase, e l'ultimo `を`.
                ('貸出が作成されたとき、道具の状態を貸出中にする', 'Set', ('貸出が作成されたとき、道具の状態', '貸出中')),
                ('貸出を持つ隣人の名前を「新規」に変更する', 'Set', ('貸出を持つ隣人の名前', '「新規」')),
                ('貸出の催促を1増やす', 'Increase', ('貸出の催促', '1')),
                ('分類を道具に追加する', 'Add', ('分類', '道具')),
                ('貸出を削除する', 'Delete', ('', '貸出')),
                ('隣人に受領書を送信する', 'Send', ('', '隣人に受領書'))):
            with self.subTest(text=text):
                text, parts = structure.plain(text, lexicon.load('日本語')), tuple(
                    structure.plain(x, lexicon.load('日本語')) for x in parts)
                self.assertEqual(model.classify_effect(text, self.terms())['kind'], kind)
                self.assertEqual(model.effect_parts(text), parts)

    def test_a_condition_or_a_value(self):
        # Senza articoli, `X は … のとき Y である` è una condizione solo se X è un concetto.
        self.assertEqual(model.classify_rule('貸出は, 返却日が空のとき有効である')['kind'], 'NamedCondition')
        self.assertEqual(model.classify_rule('貸出の返却期限は, 貸出が有効なとき今日である')['kind'], 'Derivation')
        self.assertEqual(model.classify_rule('道具を返す')['kind'], None)

    def test_other_forms(self):
        terms = self.terms()
        item = lambda text, *more: model.parse_allows({'line': 1, 'text': text, 'items': [{'line': 2, 'text': x} for x in more]}, terms)  # noqa: E731
        self.assertEqual([item(x)['target'] for x in ('返却窓口画面へ移動する', '画面返却窓口に進む', '入力画面へ戻る')],
                         ['返却窓口', '返却窓口', '入力画面'])
        self.assertEqual(item('返却, 道具に備考がある場合は"返しますか？"と確認する')['confirmation'],
                         {'text': '返しますか？', 'condition': '道具に備考がある'})
        self.assertEqual(item('返却, "はい"と"いいえ"から選ぶ')['confirmation'], {'choices': ['はい', 'いいえ']})
        self.assertEqual(item('返却, 次の警告を確認する:', '"遅れています", 貸出が延滞の場合')['confirmation']['warnings'],
                         [{'text': '遅れています', 'line': 2, 'condition': '貸出が延滞の'}])
        self.assertEqual(model.F['let'].match('日数を今日と開始日の差とする').group(1), '日数')
        self.assertEqual(model.F['asQuery'].match('自分の貸出と同じ').group(1), '自分の貸出')
        self.assertTrue(model.F['schedule'].match('60分ごとに'))
        self.assertEqual(model._actors('会員, 管理者, 貸出がない場合', terms), ['会員', '管理者, 貸出がない場合'])
        self.assertEqual(model.parse_attribute('名称 (テキスト), 分類内で一意')['unique'], '分類')
        self.assertIs(model.parse_attribute('名称 (テキスト), 一意')['unique'], True)

    def test_and_inside_a_name(self):
        model.know({'terms': [{'text': 'まとめ'}], 'elements': []})
        self.assertEqual(model.split_names('まとめと名前'), ['まとめ', '名前'])

    def test_words_of_the_check(self):
        w = check.Words(lexicon.load('日本語'))
        self.assertEqual([m.group(1) for m in w.pronoun.finditer('それぞれの道具, 道具であれば, それの名称')], ['それ'])
        self.assertTrue(w.day_unit.search('14日後'))
        self.assertFalse(w.day_unit.search('今日'))
        self.assertTrue(w.range.search('100から500の間'))
        self.assertFalse(w.range.search('100から500の間 (両端を含む)'))


class ExpectedTest(unittest.TestCase):
    def test_expected_models(self):
        for name, path in PROJECTS.items():
            with self.subTest(project=name):
                got = dump(model.parse_project(path))
                self.assertEqual(got, dump(model.parse_project(path)), 'risultato non deterministico')
                target = os.path.join(EXPECTED, name + '.model.json')
                if os.environ.get('CONCEPT_UPDATE_EXPECTED') or not os.path.exists(target):
                    os.makedirs(EXPECTED, exist_ok=True)
                    write_text(target, got)
                self.assertEqual(got, read_text(target))


class LibraryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = model.parse_project(PROJECTS['library'])
        cls.e = {e['id']: e for e in cls.m['elements']}

    def test_program(self):
        p = self.m['program']
        self.assertEqual((p['name'], p['version'], p['language']), ('Biblioteca', '1.2', 'italiano'))
        self.assertEqual([x['file'] for x in p['modules']],
                         ['members.concept.md', 'catalog.concept.md', 'loans.concept.md', 'external.concept.md', 'interaction.concept.md',
                          'features.concept.md'])
        self.assertTrue(p['intent'].startswith('Una biblioteca presta libri'))
        self.assertIn({'kind': 'currency', 'label': 'Valuta', 'value': 'euro', 'line': 56}, p['conventions'])

    def test_concept(self):
        c = self.e['Concept:Copia']
        self.assertEqual(c['plural'], 'Copie')
        self.assertEqual(c['states'], ['disponibile', 'in prestito', 'in riparazione', 'dismessa'])
        self.assertEqual(c['initialState'], 'disponibile')
        a = {x['name']: x for x in c['attributes']}
        self.assertTrue(a['Codice inventario']['assignedBySystem'])
        self.assertTrue(a['Codice inventario']['unique'])

    def test_rules(self):
        kinds = [r['kind'] for r in self.e['Concept:Prestito']['rules']]
        self.assertEqual(kinds, ['Derivation', 'NamedCondition', 'NamedCondition', 'Constraint', 'Constraint'])
        self.assertEqual(self.e['Concept:Prestito']['rules'][3]['rejectionMessage'],
                         'Il socio ha raggiunto il limite di prestiti.')

    def test_more_actors(self):
        for i in ('Query:Catalogo', 'Screen:Catalogo'):
            self.assertEqual([w['actor'] for w in self.e[i]['who']], ['Bibliotecario', 'Socio'])

    def test_action(self):
        a = self.e['Action:Presta copia']
        self.assertEqual(a['who'][0]['actor'], 'Bibliotecario')
        self.assertEqual([p['rejectionMessage'] for p in a['preconditions']],
                         ['La tessera del socio non è attiva.', 'Il socio ha prestiti scaduti da restituire.',
                          'La copia non è disponibile.'])
        self.assertEqual([x['kind'] for x in a['effects']], ['Create', 'Set'])
        ex = a['examples'][1]
        self.assertEqual((ex['name'], ex['executes'], ex['rejected']),
                         ('Limite raggiunto', 'Presta copia', 'Il socio ha raggiunto il limite di prestiti.'))

    def test_terms_and_refs(self):
        texts = {t['text'] for t in self.m['terms']}
        self.assertTrue({'Socio', 'Copia', 'Data di scadenza', 'Posta', 'Elenco soci'} <= texts)
        refs = {r['term'] for r in self.e['Action:Restituisci copia']['refs']}
        self.assertTrue({'Prestito', 'Multa', 'Calcola multa', 'Copia'} <= refs)
        unresolved = {u['word'] for e in self.m['elements'] for u in e.get('unresolved', [])}
        self.assertEqual(unresolved, set())

    def test_screen_and_external(self):
        s = self.e['Screen:Banco']
        self.assertTrue(s['initial'])
        self.assertEqual([x['target'] for x in s['allows']], ['Elenco soci', 'Catalogo', 'Restituzione', 'Prestiti scaduti'])
        p = self.e['ExternalSystem:Posta']
        self.assertEqual(p['capabilities'][0]['outcomes'], ['inviato', 'non recapitabile'])

    def test_features_and_tasks(self):
        f = self.e['Feature:Consultazione del catalogo']
        self.assertEqual([x['name'] for x in f['queries'] + f['services']], ['Catalogo', 'Disponibilità libro'])
        # `Catalogo` è anche un modulo e una schermata: la clausola dice che è l'interrogazione.
        self.assertEqual([r['class'] for r in f['refs'] if r['in'] == 'queries'], ['Query'])
        t = self.e['Task:Restituire in tempo']
        self.assertEqual((t['who'][0]['actor'], t['result'][:7]), ('Socio', 'sa che '))
        # Il nome è un titolo, non un termine.
        self.assertNotIn('Restituire in tempo', {x['text'] for x in self.m['terms']})

    def test_calculation_table(self):
        ex = self.e['Procedure:Calcola multa']['examples'][0]
        self.assertEqual(ex['tableKind'], 'calculation')
        self.assertEqual(ex['table']['header'], ['Giorni di ritardo', 'Multa'])


class CasesTest(unittest.TestCase):
    def test_cases_and_reuse(self):
        m = model.parse_project(PROJECTS['cases'])
        e = {x['id']: x for x in m['elements']}
        exs = {x['name']: x for x in e['Action:Prenota sala']['examples']}
        cases = exs['Persone e orari']
        self.assertEqual(cases['givenFrom'], 'Sala piccola')
        self.assertEqual(cases['tableKind'], 'cases')
        self.assertEqual(cases['placeholders'], ['Fine', 'Persone'])
        self.assertEqual(len(cases['table']['rows']), 3)
        more = exs["Sala piena di un'altra"]
        self.assertEqual(more['givenFrom'], 'Sala piccola')
        self.assertEqual(len(more['given']), 1)
        rules = e['Concept:Prenotazione']['rules']
        self.assertEqual([r['kind'] for r in rules], ['Derivation', 'NamedCondition', 'Constraint', 'Constraint'])
        self.assertIn('Durata', {t['text'] for t in m['terms']})


if __name__ == '__main__':
    unittest.main()
