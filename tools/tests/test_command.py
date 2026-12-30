"""Test della riga di comando e della lingua in cui parla: `python -I tools/tests/run.py`."""
import contextlib
import io
import os
import re
import shutil
import sys
import tempfile
import unittest
from unittest import mock

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)

import concept  # noqa: E402
import isolated  # noqa: E402,F401
from conceptlib import diff, lexicon, model  # noqa: E402

EXAMPLES = os.path.join(os.path.dirname(TOOLS), 'examples')


def run(*args, lang='en_US.UTF-8'):
    out = io.TextIOWrapper(io.BytesIO(), encoding='utf-8')
    with mock.patch.dict(os.environ, {'LC_ALL': lang}), contextlib.redirect_stdout(out):
        code = concept.main(list(args))
        out.flush()
        return code, out.buffer.getvalue().decode('utf-8').replace('\r\n', '\n')


class CommandTest(unittest.TestCase):
    def test_help_in_every_language(self):
        for code in lexicon.LANGUAGES.values():
            with self.subTest(language=code):
                status, text = run('--help', lang=code + '_XX.UTF-8')
                self.assertEqual(status, 0)
                self.assertTrue(text.startswith(lexicon.source(code)['messages']['command']['about']), text)
                self.assertEqual(text.count('concept.py '), len(concept.COMMANDS))

    def test_a_language_without_a_lexicon_gets_english(self):
        for lang in ('fr_FR.UTF-8', 'C.UTF-8', 'POSIX'):
            self.assertIn('Usage:', run('--help', lang=lang)[1])

    def test_wrong_use(self):
        for cmd in ('parse', 'check', 'index', 'diff', 'atlas'):
            with self.subTest(command=cmd):
                status, text = run(cmd)
                self.assertEqual(status, 2)
                self.assertIn('Usage:', text)
                self.assertEqual({x.split()[0] for x in re.findall(r'concept\.py (.*)', text)}, {cmd})
        self.assertEqual(run('x'), (2, 'Unknown command: x\n'))
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIn('is not in a Concept Code project', run('atlas', '--at', os.path.join(tmp, 'x.md') + ':1')[1])

    def test_a_broken_language_does_not_stop_the_tools(self):
        good, src = lexicon.source, lexicon.source('de')
        del src['messages']['command']
        with mock.patch.object(lexicon, 'source', side_effect=lambda c: src if c == 'de' else good(c)):
            status, text = run('lexicon', lang='de_DE')
        self.assertEqual(status, 1)
        self.assertIn('`messages.command.about` is missing', text)

    def test_atlas_speaks_the_language_of_the_program(self):
        with tempfile.TemporaryDirectory() as tmp:
            text = run('atlas', os.path.join(EXAMPLES, 'hello-en'), '--out', os.path.join(tmp, 'a.html'), lang='it_IT')[1]
        self.assertTrue(text.startswith('written '), text)

    def test_diff_speaks_the_language_of_the_program(self):
        with tempfile.TemporaryDirectory() as tmp:
            new = os.path.join(tmp, 'new')
            shutil.copytree(os.path.join(EXAMPLES, 'hello-en'), new)
            path = os.path.join(new, 'greetings.concept.md')
            text = lexicon.read_text(path)
            lexicon.write_text(path, text.replace('of at most 50', 'of at most 60') + '\n# Actor: Guest\n\nSomeone else.\n')
            status, text = run('diff', os.path.join(EXAMPLES, 'hello-en'), new, '--md', lang='it_IT')
        self.assertEqual(status, 0)
        for part in ('# Differences: Greetings', '1 added, 0 removed, 0 renamed, 1 changed.', '**Guest** — added', '  - changed: a Name', 'To review, because they use it: '):
            self.assertIn(part, text)

    def test_bad_revision(self):
        for name, says in (('hello-en', 'Invalid git revision'), ('hello', 'Revisione git non valida')):
            with self.assertRaisesRegex(RuntimeError, says):
                diff.at(os.path.join(EXAMPLES, name), '--output=x')

    def test_voice_of_a_program_in_an_unknown_language(self):
        with tempfile.TemporaryDirectory() as tmp:
            lexicon.write_text(os.path.join(tmp, 'concept.md'), '# Program: X\n\nLanguage: klingon.\n')
            self.assertEqual(model.voice(tmp)['language'], 'english')


if __name__ == '__main__':
    unittest.main()
