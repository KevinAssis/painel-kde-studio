from collections import Counter
from itertools import product
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase

from rotacao import cycle, group_order, library


class RotationTests(TestCase):
    def test_contagem_exata_e_sem_adjacencia_quando_possivel(self):
        groups = {"A": (["a"], 1), "B": (["b"], 2), "C": (["c"], 3)}
        for seed in range(30):
            deck = cycle(groups, rng=Random(seed))
            self.assertEqual(Counter(image for _, image in deck), {"a": 1, "b": 2, "c": 3})
            self.assertTrue(all(a[0] != b[0] for a, b in zip(deck, deck[1:])))

    def test_minimiza_adjacencias_com_desequilibrio_e_entre_ciclos(self):
        for values in product(range(1, 7), repeat=3):
            counts = dict(zip("ABC", values))
            for previous in (None, "A", "B", "C"):
                order = list(group_order(counts, previous, Random(4)))
                self.assertEqual(Counter(order), counts)
                expected = max(0, max(2 * count - sum(values) - (group != previous)
                                      for group, count in counts.items()))
                self.assertEqual(sum(a == b for a, b in zip([previous] + order, order)), expected)

    def test_uma_visita_por_imagem_sem_peso(self):
        groups = {"A": (["a", "aa"], 1), "B": (["b", "bb"], 1)}
        self.assertEqual(Counter(path for _, path in cycle(groups)), {"a": 1, "aa": 1, "b": 1, "bb": 1})

    def test_pasta_mais_especifica_prevalece(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            child = root / "child"
            child.mkdir()
            (root / "a.jpg").touch()
            (child / "b.PNG").touch()
            groups = library([{"path": temp, "weight": 1}, {"path": str(child), "weight": 3}])
            self.assertEqual(groups[temp], ([str(root / "a.jpg")], 1))
            self.assertEqual(groups[str(child)], ([str(child / "b.PNG")], 3))

    def test_ignora_conteudo_identico_sem_apagar_os_arquivos(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            originals = root / "a"
            copies = root / "b"
            originals.mkdir()
            copies.mkdir()
            first = originals / "primeira.jpg"
            copy = copies / "copia.png"
            distinct = copies / "outra.jpg"
            first.write_bytes(b"abc")
            copy.write_bytes(b"abc")
            distinct.write_bytes(b"def")
            options = [{"path": str(originals), "weight": 2}, {"path": str(copies), "weight": 1}]
            groups = library(options, deduplicate=True)
            self.assertEqual(groups, {str(originals): ([str(first)], 2),
                                      str(copies): ([str(distinct)], 1)})
            self.assertTrue(copy.is_file())
