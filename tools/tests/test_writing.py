"""Test dei termini dove le maiuscole e gli spazi non li indicano: `python -I tools/tests/run.py`.

I lessici sono quello inglese con poche parole cambiate: provano il riconoscimento, non la lingua.
"""
import copy
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)

from conceptlib import check, dataflow, lexicon, model, structure  # noqa: E402
from conceptlib.lexicon import write_text  # noqa: E402


def lexicon_with(capitals, spaces, declarations=(), labels=(), words=()):
    lex = copy.deepcopy(lexicon.load('english'))
    lex['writing'] = {'capitals': capitals, 'spaces': spaces}
    for old, new in dict(declarations).items():
        lex['declarations'][new] = lex['declarations'].pop(old)
    for (cls, prop), label in dict(labels).items():
        next(c for c in lex['classes'][cls]['clauses'] if c['property'] == prop)['label'] = label
    for (cls, ident), found in dict(words).items():
        lex['values'][cls][ident] = found
    return lex


CHINESE = lexicon_with(
    'none', False,
    {'Program': '程序', 'Module': '模块', 'Concept': '概念', 'Actor': '角色', 'Action': '操作', 'Screen': '界面'},
    {('Concept', 'attributes'): '包含:', ('Concept', 'states'): '状态:', ('Action', 'who'): '谁:', ('Action', 'requires'): '需要:',
     ('Action', 'when'): '条件:', ('Action', 'effects'): '效果:', ('Screen', 'allows'): '允许:', ('Screen', 'for'): '用于:'},
    {('Grammar', 'indefiniteArticle'): ['一个'], ('Grammar', 'definiteArticle'): [], ('Grammar', 'and'): ['和'],
     ('Grammar', 'with'): ['包括'], ('Grammar', 'inflectionEnding'): [], ('Grammar', 'pluralEnding'): [],
     ('Effect', 'create'): ['创建'], ('Effect', 'set'): ['变为'], ('Precondition', 'otherwise'): ['否则'],
     ('Rule', 'constraint'): ['必须'], ('Rule', 'copula'): ['是'], ('Attribute', 'optional'): ['可选'],
     ('ValueType', 'text'): ['文本'], ('Screen', 'navigate'): ['前往'], ('Procedure', 'let'): ['设']})
GERMAN = lexicon_with('nouns', True)

LENDING = """# 模块：借阅管理

# 概念：读者

包含：
- 一个姓名（文本）

# 概念：图书

包含：
- 一个书名（文本），可选

# 概念：图书借阅

包含：
- 一个读者
- 一个图书

# 角色：馆员

# 操作：借出图书

谁：一个馆员。

需要：
- 一个图书

条件：
- 图书必须可借，否则“不行，这本书已借出。”

效果：
- 创建一个图书借阅，包括读者和图书

# 界面：首页

用于：一个馆员。

允许：
- 借出图书
- 前往界面首页
"""


class NoSpacesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(model.use_lexicon, lexicon.load())
        with tempfile.TemporaryDirectory() as root:
            write_text(os.path.join(root, 'concept.md'), '# 程序：图书馆\n')
            write_text(os.path.join(root, 'lending.concept.md'), LENDING)
            cls.m = model.parse_project(root, CHINESE)
        cls.e = {e['id']: e for e in cls.m['elements']}

    def setUp(self):
        model.use_lexicon(CHINESE)

    def refs(self, element, prop):
        return [r['term'] for r in self.e[element]['refs'] if r['in'] == prop]

    def test_wide_punctuation(self):
        self.assertFalse([e for e in self.m['elements'] if e['class'] is None or e.get('unknownClauses')])
        self.assertEqual([(a['name'], a.get('valueType'), a['cardinality']) for a in self.e['Concept:图书']['attributes']],
                         [('书名', 'text', '0..1')])
        # Ciò che è tra virgolette resta com'è scritto.
        self.assertEqual(self.e['Action:借出图书']['preconditions'][0]['rejectionMessage'], '不行，这本书已借出。')

    def test_the_longest_term_wins(self):
        self.assertEqual(self.refs('Action:借出图书', 'effects'), ['图书借阅', '读者', '图书'])
        self.assertEqual(self.refs('Action:借出图书', 'who'), ['馆员'])
        self.assertEqual(self.refs('Screen:首页', 'allows'), ['借出图书', '首页'])

    def test_forms(self):
        effect, = self.e['Action:借出图书']['effects']
        self.assertEqual(effect['kind'], 'Create')
        self.assertTrue(effect['subject'].startswith('图书借阅'))
        self.assertEqual([a.get('target') for a in self.e['Screen:首页']['allows']], [None, '首页'])
        self.assertEqual(model.split_names('姓名和书名'), ['姓名', '书名'])
        self.assertEqual(model.F['let'].match('设总额是数量').group(1), '总额')

    def test_a_sign_or_a_longer_run_breaks_a_term(self):
        terms = model.Terms()
        for name in ('图书借阅', 'メンバー', 'ID'):
            terms.define(name, 'Concept', name, 'f', 1)
        found = lambda text: [t for t, _ in terms.find(text)[0]]  # noqa: E731
        self.assertEqual(found('图书, 借阅'), [])
        self.assertEqual(found('このメンバーのIDを'), ['メンバー', 'ID'])
        self.assertEqual(found('メンバーカードとUUIDを'), [])
        self.assertTrue(model.loose('メンバー').search('このメンバーの'))
        self.assertFalse(model.loose('メンバー').search('メンバーカード'))

    def test_nothing_is_called_undefined(self):
        self.assertFalse([e for e in self.m['elements'] if e.get('unresolved')])

    def test_words_of_the_check(self):
        lex = copy.deepcopy(CHINESE)
        lex['values']['Diagnostic']['vagueWord'] = ['经常']
        self.assertTrue(check.Words(lex).vague.search('读者经常借书'))

    def test_data(self):
        data = dataflow.Data(self.m)
        self.assertEqual(data.cited('读者必须有姓名'), [('读者', '姓名')])
        self.assertEqual(data.cited('书名'), [('图书', '书名')])


class EveryNounHasACapitalTest(unittest.TestCase):
    def tearDown(self):
        model.use_lexicon(lexicon.load())

    def test_a_noun_is_not_an_undefined_term(self):
        for lex, unknown in ((GERMAN, []), (lexicon.load('english'), ['Tisch'])):
            model.use_lexicon(lex)
            terms = model.Terms()
            terms.define('Buch', 'Concept', 'Buch', 'f', 1)
            refs, missing = terms.find('das Buch liegt auf dem Tisch, buch')
            self.assertEqual([t for t, _ in refs], ['Buch'])
            self.assertEqual([w for w, _ in missing], unknown)


class WritingTest(unittest.TestCase):
    def test_the_stem_is_in_every_form(self):
        """`stem_of` evita ricerche: se mancasse in una forma, quella citazione andrebbe persa senza dirlo.
        Può essere vuota (`Orden`, `Órdenes`): allora si cerca sempre."""
        words = {'italiano': ['Prestito', 'aperta', 'Copia', 'Data di scadenza', 'Parco'], 'english': ['Loan', 'Category', 'due date', 'Box'],
                 'deutsch': ['Buch', 'aktiv', 'Datum', 'Vertrag', 'offene Ausleihe'], 'español': ['Lápiz', 'Orden', 'Socio', 'abierta'],
                 '日本語': ['貸出', '返却日'], '简体中文': ['借用记录', '工具']}
        for language, terms in words.items():
            model.use_lexicon(lexicon.load(language))
            for term in terms:
                for w in term.split():
                    self.assertTrue(all(re.fullmatch(model._inflected(w), x) for x in model._forms(w)), (language, w))
                self.assertTrue(any(all(model.stem_of(term) in x for x in model._forms(w)) for w in term.split()), (language, term))

    def test_only_languages_without_spaces_change_punctuation(self):
        self.assertEqual(structure.plain('是：「好，"的"」。', CHINESE), '是: "好，\\"的\\"". ')
        self.assertEqual(structure.plain('a：b', lexicon.load()), 'a：b')

    def test_every_language_says_how_it_is_written(self):
        src = lexicon.source('en')
        src['writing']['capitals'] = 'x'
        with mock.patch.object(lexicon, 'source', return_value=src):
            self.assertEqual(len(lexicon.problems('en')), 1)


if __name__ == '__main__':
    unittest.main()
