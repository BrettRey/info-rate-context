"""P7 piece 3: the counting tools refuse the read texts. Invented texts only."""
import importlib.util
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec); sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


G = load('p7_guard', ROOT / 'src/stage3/read_text_guard.py')
PASSAGES = ['Pama nula tapa lina. Mapa tula pama nula! Lina tapa mapa tula?',
            'Tula lina pama tapa mapa. Nula pama lina tula tapa.']


class ReadTextGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT / 'tests'); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.table = self.root / 'texts.tsv'
        self.table.write_text('Language\tText\ttext\n' + ''.join(f'SPA\tO{i}\t{t}\n' for i, t in enumerate(PASSAGES)))

    def write(self, name, lines):
        path = self.root / name; path.write_text('\n'.join(lines) + '\n'); return path

    def check(self, path, **kwargs):
        return G.check(path, texts_table=self.table, readings=(), root=self.root, **kwargs)

    def test_read_texts_are_refused_and_corpora_are_not(self):
        copy = self.root / 'copy.tsv'; shutil.copy(self.table, copy)
        sentences = self.write('sentences.txt', ['Pama nula tapa lina.', 'mapa  tula pama nula', 'Lina tapa mapa tula?'])
        whole = self.write('whole.txt', ['ignored line', PASSAGES[1]])
        corpus = self.write('corpus.txt', ['Pama nula tapa lina.'] + [f'line {i} of a subtitle' for i in range(9)])
        (self.root / 'data/ref').mkdir(parents=True)
        inside = self.write('data/ref/anything.txt', ['nothing to see'])
        for path in (copy, sentences, whole, inside):
            with self.subTest(path=path.name), self.assertRaises(G.ReadTextRefused):
                self.check(path)
        self.check(corpus)                       # one coincidental sentence among many lines
        self.check(sentences, authorized=True)   # the production command's gated route

    def test_segment_entropy_cli_refuses(self):
        E = load('p7_segment_entropy', ROOT / 'src/stage3/segment_entropy.py')
        sentences = self.write('sentences.txt', ['Pama nula tapa lina.', 'Mapa tula pama nula!'])
        with patch.object(E.G, 'TEXTS', self.table), patch.object(sys, 'argv',
                ['segment_entropy.py', 'SPA', 'A', str(sentences), '--counts-only']), \
                patch('sys.stderr') as stderr:
            self.assertEqual(E.main(), 1)
        self.assertIn('read-text-guard', ''.join(c.args[0] for c in stderr.write.call_args_list))


if __name__ == '__main__':
    unittest.main(verbosity=2)
