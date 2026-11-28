# -*- coding: utf-8 -*-
"""The format 1 index.json that stemseal 0.2.3 and older read from main is frozen (update.build_index, RELEASING.md
"Moving from 0.2.3"). 0.2.3 has no policy.py and installs whatever that file lists, so rewriting it must never add a cell
or a version, and never keep a cell sealed under a policy after 2. Run: python -m unittest discover -s tests"""
import glob, json, os, shutil, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("STEMSEAL_HOME", tempfile.mkdtemp(prefix="stemseal_test_"))
from stemseal import seal, update

SHIPPED = os.path.join(ROOT, "stemseal", "cells")
GT = [{"input": {"x": i}, "expected": {"v": i * 2}} for i in range(20)]
CONTRACT = {"description": "doubles x", "input_schema": {}, "output_keys": ["v"]}
V2_SRC = "def cell_executor(input_data):\n    return {'v': input_data['x'] * 2}\n"
V3_SRC = ("from decimal import Context, Decimal\n_C = Context(prec=20)\n"
          "def cell_executor(input_data):\n    return {'v': int(_C.multiply(Decimal(input_data['x']), Decimal(2)))}\n")

def read(path, mode="rb"):
    with open(path, mode) as f: return f.read()

def put_cell(base, name, version, src, policy_number):
    d = os.path.join(base, name, version); os.makedirs(d)
    raw = {"cell.py": src.encode("utf-8"), "contract.json": json.dumps(CONTRACT).encode("utf-8"), "gt_cases.json": json.dumps(GT).encode("utf-8")}
    for f, b in raw.items():
        with open(os.path.join(d, f), "wb") as fh: fh.write(b)
    seal.write(d, seal.build(name, version, raw, policy_number, 20, 20, "t", "t"))
    return d

class IndexFreeze(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="stemseal_idx_")
        self.cells = os.path.join(self.tmp, "cells"); shutil.copytree(SHIPPED, self.cells)
        self.index = os.path.join(self.cells, "index.json"); self.before = read(self.index)
    def tearDown(self): shutil.rmtree(self.tmp, ignore_errors=True)
    def listed(self): return {(n, v) for n, vs in json.loads(read(self.index))["cells"].items() for v in vs}

    def test_rewriting_the_shipped_index_changes_nothing(self):
        r = update.build_index(self.cells)
        self.assertEqual(read(self.index), self.before); self.assertEqual(r["not_added"], [])

    def test_the_shipped_index_lists_only_policy_2_cells(self):
        for n, vs in json.loads(read(os.path.join(SHIPPED, "index.json")))["cells"].items():
            for v in vs:
                with self.subTest(cell="%s %s" % (n, v)):
                    self.assertLessEqual(json.loads(read(os.path.join(SHIPPED, n, v, "lock.json")))["policy"], update.INDEX_MAX_POLICY)

    def test_a_new_cell_is_not_added(self):
        for name, src, pol in (("new_v2_cell", V2_SRC, 2), ("new_v3_cell", V3_SRC, 3)):
            put_cell(self.cells, name, "1.0", src, pol)
        r = update.build_index(self.cells)
        self.assertEqual(read(self.index), self.before)
        self.assertEqual(sorted(r["not_added"]), ["new_v2_cell 1.0", "new_v3_cell 1.0"])

    def test_a_new_version_of_a_listed_cell_is_not_added(self):
        put_cell(self.cells, "vat_supply_price", "9.0", V3_SRC, 3)
        r = update.build_index(self.cells)
        self.assertEqual(read(self.index), self.before); self.assertEqual(r["not_added"], ["vat_supply_price 9.0"])

    def test_an_emptied_index_stays_empty(self):
        with open(self.index, "w", encoding="utf-8") as f: json.dump({"format": 1, "cells": {}}, f)
        r = update.build_index(self.cells)
        self.assertEqual(json.loads(read(self.index)), {"format": 1, "cells": {}})
        self.assertEqual(len(r["not_added"]), len(glob.glob(os.path.join(self.cells, "*", "*", "lock.json"))))

    def assertRefused(self, why):
        with self.assertRaises(ValueError) as e: update.build_index(self.cells)
        self.assertIn(why, str(e.exception)); self.assertEqual(read(self.index), self.before)

    def test_a_listed_cell_resealed_under_policy_3_is_refused(self):
        d = os.path.join(self.cells, "vat_supply_price", "1.0"); lock = json.loads(read(os.path.join(d, "lock.json")))
        seal.write(d, dict(lock, policy=3))
        self.assertRefused("sealed under policy 3")

    def test_a_listed_cell_replaced_by_other_code_is_refused(self):
        shutil.rmtree(os.path.join(self.cells, "vat_supply_price", "1.0"))
        put_cell(self.cells, "vat_supply_price", "1.0", V2_SRC, 2)          # a lock in order, for other code
        self.assertRefused("not the one index.json lists")

    def test_a_listed_cell_whose_files_do_not_match_its_lock_is_refused(self):
        p = os.path.join(self.cells, "vat_supply_price", "1.0", "cell.py")
        with open(p, "ab") as f: f.write(b"\n")
        self.assertRefused("cell.py")

    def test_a_listed_cell_that_is_not_shipped_is_refused(self):
        shutil.rmtree(os.path.join(self.cells, "vat_supply_price"))
        self.assertRefused("not shipped")

    def test_an_index_that_is_not_format_1_is_refused(self):
        with open(self.index, "w", encoding="utf-8") as f: json.dump({"format": 2, "cells": {}}, f)
        self.before = read(self.index)
        self.assertRefused("format 1")

def policy_2_checker():
    import importlib.util
    spec = importlib.util.spec_from_file_location("policy_v2", os.path.join(ROOT, "tests", "data", "policy2", "policy.py"))
    v2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)
    assert v2.POLICY_VERSION == 2
    return v2

class ShippedIndex(unittest.TestCase):
    """The committed index.json itself, however it was edited. A hand-edited entry fails here: these tests look at the code
    and at a fixed list, not at the lock's policy number (a field anyone can write)."""
    def entries(self):
        return [(n, v, e["sha256"]) for n, vs in json.loads(read(os.path.join(SHIPPED, "index.json")))["cells"].items() for v, e in vs.items()]

    def test_only_entries_from_the_frozen_list(self):
        """tests/data/index_frozen.json holds every (cell, version, sha256) index.json may list. Removing entries from index.json
        (or emptying it) passes; adding one, or changing its sha256, fails. Never add to the frozen list."""
        frozen = {tuple(r) for r in json.loads(read(os.path.join(ROOT, "tests", "data", "index_frozen.json")))["entries"]}
        self.assertEqual(len(frozen), 43)
        for e in self.entries():
            with self.subTest(entry=" ".join(e)): self.assertIn(e, frozen)

    def test_every_listed_cell_passes_the_policy_2_checker(self):
        """0.2.3 checks less than policy 2 does, so the code of every listed cell must pass the policy 2 checker."""
        v2 = policy_2_checker()
        for n, v, h in self.entries():
            with self.subTest(cell="%s %s" % (n, v)):
                src = read(os.path.join(SHIPPED, n, v, "cell.py"))
                self.assertEqual(seal.sha(src), h)
                self.assertEqual([v2.describe(p) for p in v2.check(src.decode("utf-8"))], [])

    def test_the_policy_2_checker_refuses_a_policy_3_cell(self):
        """So the test above catches a policy 3 cell put into index.json by hand, whatever its lock says."""
        self.assertTrue(policy_2_checker().check(V3_SRC))

if __name__ == "__main__":
    unittest.main()
