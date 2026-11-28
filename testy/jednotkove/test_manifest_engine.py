import unittest

from nastroje.diagnostika.manifest_engine import topo_sort


class TestManifestEngine(unittest.TestCase):
    def test_platne_zavislosti(self):
        graph = {
            "report": ["audit"],
            "audit": ["jadro"],
            "jadro": [],
        }
        result = topo_sort([
            {"id": name, "depends": deps}
            for name, deps in graph.items()
        ])
        pos = {name: i for i, name in enumerate(result)}

        for name, deps in graph.items():
            for dep in deps:
                self.assertLess(pos[dep], pos[name])

    def test_nezname_zavislosti(self):
        with self.assertRaises(ValueError):
            topo_sort([
                {"id": "A", "depends": ["NEEXISTUJE"]}
            ])

    def test_cyklus(self):
        with self.assertRaises(ValueError):
            topo_sort([
                {"id": "A", "depends": ["B"]},
                {"id": "B", "depends": ["A"]},
            ])

    def test_duplicitne_id(self):
        with self.assertRaises(ValueError):
            topo_sort([
                {"id": "A", "depends": []},
                {"id": "A", "depends": []},
            ])


if __name__ == "__main__":
    unittest.main()
