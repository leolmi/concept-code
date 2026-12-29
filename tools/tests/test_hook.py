"""Test dell'hook dopo ogni scrittura: `python -I tools/tests/run.py`."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)

from conceptlib.lexicon import read_text, write_text  # noqa: E402

HOOK = os.path.join(REPO, 'hooks', 'check_concept.py')
HELLO = os.path.join(REPO, 'examples', 'hello')


class HookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.join(self.tmp.name, 'hello')
        shutil.copytree(HELLO, self.root, ignore=shutil.ignore_patterns('concept-map.html', 'concept-atlas.html'))
        self.concept = os.path.join(self.root, 'concept.md')
        self.map = os.path.join(self.root, 'concept-map.html')

    def fire(self, path):
        r = subprocess.run([sys.executable, '-I', HOOK], input=json.dumps({'tool_input': {'file_path': path}}),
                           capture_output=True, encoding='utf-8')
        self.assertEqual((r.returncode, r.stderr), (0, ''))
        return r.stdout

    def test_map_is_not_created(self):
        self.assertEqual(self.fire(self.concept), '')
        self.assertFalse(os.path.exists(self.map))

    def test_existing_map_is_refreshed_silently(self):
        write_text(self.map, 'vecchia')
        self.assertEqual(self.fire(self.concept), '')
        self.assertIn('<title>Mappa di Saluti', read_text(self.map))

    def test_existing_atlas_is_refreshed(self):
        path = os.path.join(self.root, 'concept-atlas.html')
        write_text(path, 'vecchia')
        self.assertEqual(self.fire(self.concept), '')
        self.assertIn('<title>Cartina di Saluti', read_text(path))
        self.assertFalse(os.path.exists(self.map))

    def test_other_files_leave_the_map_alone(self):
        write_text(self.map, 'vecchia')
        self.fire(os.path.join(self.root, 'README.md'))
        self.assertEqual(read_text(self.map), 'vecchia')

    def test_map_is_refreshed_with_errors_too(self):
        write_text(self.map, 'vecchia')
        text = read_text(self.concept)
        self.assertIn('- Fuso orario:', text)
        write_text(self.concept, '\n'.join(x for x in text.split('\n') if not x.startswith('- Fuso orario:')))
        self.assertIn('ERR12', self.fire(self.concept))
        self.assertIn('ERR12', read_text(self.map))

    def test_failure_does_not_stop_the_check(self):
        os.mkdir(self.map)  # non si può scrivere
        write_text(self.concept, '\n'.join(x for x in read_text(self.concept).split('\n') if not x.startswith('- Fuso orario:')))
        self.assertIn('ERR12', self.fire(self.concept))

    def test_failed_build_keeps_the_old_map(self):
        sys.path.insert(0, os.path.dirname(HOOK))
        self.addCleanup(sys.path.remove, os.path.dirname(HOOK))
        import check_concept
        write_text(self.map, 'vecchia')
        check_concept.refresh_map({}, self.root, {})  # modello non valido
        self.assertEqual(read_text(self.map), 'vecchia')


if __name__ == '__main__':
    unittest.main()
