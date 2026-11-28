# -*- coding: utf-8 -*-
"""Policy version 3 (stemseal/policy.py): what it added, the narrow forms of repr and format, attempts to get past them,
resource use, determinism, and what an install that only knows version 2 does with a version 3 cell.
Run: python -m unittest discover -s tests"""
import json, os, shutil, subprocess, sys, tempfile, time, unittest
import builtins as _builtins
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("STEMSEAL_HOME", tempfile.mkdtemp(prefix="stemseal_test_"))
from stemseal import hub, limits, policy, seal

RUNNER = os.path.join(ROOT, "stemseal", "_runner.py")
OLD = os.path.join(ROOT, "tests", "data", "policy2")       # _runner.py and policy.py of policy version 2 (main at 692b10e), byte for byte
POLICY_V2 = os.path.join(OLD, "policy.py")

def read(path):
    with open(path, encoding="utf-8") as f: return f.read()
def codes(src): return [p.code for p in policy.check(src)]
def whats(src): return [policy.describe(p) for p in policy.check(src)]
def cell(body, head="import decimal"):
    lines = "\n".join("    " + l for l in body.strip("\n").split("\n"))
    return head + "\ndef cell_executor(input_data):\n" + lines + "\n    return {'x': 1}\n"

# A general exact-arithmetic cell that uses every name version 3 added, in the way a real cell would:
# contexts made once at the top, signals as traps, refusals turned into a value.
SAMPLE = '''import math
from decimal import Context, Decimal, DecimalException, DivisionByZero, Inexact, InvalidOperation, Overflow, ROUND_HALF_UP

_EXACT = Context(prec=60, traps=[Inexact, InvalidOperation, Overflow, DivisionByZero])
_DIV = Context(prec=40, rounding=ROUND_HALF_UP, traps=[InvalidOperation, Overflow, DivisionByZero])

def _num(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError("not a number")
    return Decimal(repr(v)) if isinstance(v, float) else Decimal(v)

def cell_executor(input_data):
    try:
        a = _num(input_data.get("a")); b = _num(input_data.get("b"))
        op = input_data.get("op")
        if op == "add": r = _EXACT.add(a, b)
        elif op == "sub": r = _EXACT.subtract(a, b)
        elif op == "mul": r = _EXACT.multiply(a, b)
        elif op == "div": r = _DIV.divide(a, b)
        else: raise ValueError("unknown op")
        r = r.quantize(Decimal(1).scaleb(-4), rounding=ROUND_HALF_UP, context=_DIV)
    except DivisionByZero:
        return {"ok": False, "why": "DivisionByZero"}
    except Inexact:
        return {"ok": False, "why": "Inexact"}
    except (DecimalException, ArithmeticError, ValueError):
        return {"ok": False, "why": "ValueError"}
    return {"ok": True, "text": format(r.normalize(), "f"), "digits": len(r.normalize().as_tuple().digits)}
'''
def sample_cases():
    rows = [("add", 0.1, 0.2, "0.3"), ("add", 1, 2, "3"), ("add", -1.5, 1.5, "0"), ("add", 1e15, 1, "1000000000000001"),
            ("sub", 0.3, 0.1, "0.2"), ("sub", 10, 0.25, "9.75"), ("sub", 1, 1, "0"), ("sub", -2, 3, "-5"),
            ("mul", 0.1, 3, "0.3"), ("mul", 1.25, 4, "5"), ("mul", -2, 0.5, "-1"), ("mul", 12345, 1000, "12345000"),
            ("div", 1, 3, "0.3333"), ("div", 2, 3, "0.6667"), ("div", 10, 4, "2.5"), ("div", -1, 8, "-0.125"),
            ("div", 100, 7, "14.2857"), ("add", 0.0001, 0.00004, "0.0001")]
    cases = []
    for op, a, b, text in rows:
        d = len(text.replace("-", "").replace(".", "").strip("0")) or 1   # significant digits after normalize()
        cases.append({"input": {"op": op, "a": a, "b": b}, "expected": {"ok": True, "text": text, "digits": d}})
    cases.append({"input": {"op": "div", "a": 1, "b": 0}, "expected": {"ok": False, "why": "DivisionByZero"}})
    cases.append({"input": {"op": "add", "a": "1", "b": 2}, "expected": {"ok": False, "why": "ValueError"}})
    cases.append({"input": {"op": "add", "a": 1e300, "b": 1e-300}, "expected": {"ok": False, "why": "Inexact"}})
    return cases

def old_runner():
    """A folder holding the version 2 runner and policy, as an install of that version has them."""
    d = tempfile.mkdtemp(prefix="stemseal_v2_")
    for f in ("_runner.py", "policy.py"): shutil.copy(os.path.join(OLD, f), os.path.join(d, f))
    return os.path.join(d, "_runner.py")

def run_with(runner, src, inputs):
    p = subprocess.run([sys.executable, "-I", "-S", "-B", "-X", "utf8", runner],
                       input=json.dumps({"mode": "run", "src": src, "sha256": hub.sha(src), "inputs": inputs}).encode(),
                       capture_output=True, timeout=60, cwd=tempfile.mkdtemp())
    return p.returncode, json.loads(p.stdout.decode())

class WhatVersion3Added(unittest.TestCase):
    def test_version(self): self.assertEqual(policy.POLICY_VERSION, 3)

    def test_exactly_these_names_were_added(self):
        """Compared with the version 2 file kept in tests/data: nothing else moved."""
        import importlib.util
        spec = importlib.util.spec_from_file_location("policy_v2", POLICY_V2); v2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)
        self.assertEqual(v2.POLICY_VERSION, 2)
        self.assertEqual(set(policy.MODULES), set(v2.MODULES))
        added = {m: set(policy.MODULES[m]) - set(v2.MODULES[m]) for m in policy.MODULES}
        self.assertEqual({m: a for m, a in added.items() if a}, {"decimal": {"Context", "Inexact", "Overflow", "DivisionByZero", "DecimalException"}})
        self.assertTrue(all(set(v2.MODULES[m]) <= set(policy.MODULES[m]) for m in v2.MODULES))
        self.assertEqual(set(policy.ATTRIBUTES) - set(v2.ATTRIBUTES), {"multiply", "subtract", "divide", "scaleb", "as_tuple", "digits"})
        self.assertLessEqual(set(v2.ATTRIBUTES), set(policy.ATTRIBUTES))
        self.assertEqual(set(policy.BUILTINS), set(v2.BUILTINS))
        self.assertEqual(set(policy.CALL_ONLY), {"repr", "format"})
        self.assertEqual(set(policy.NODES), set(v2.NODES)); self.assertEqual(policy.CLASS_BASES, v2.CLASS_BASES)
        self.assertEqual(policy.HIDDEN_DEPS, v2.HIDDEN_DEPS)

    def test_the_sample_cell_passes(self): self.assertEqual(whats(SAMPLE), [])

    def test_global_context_functions_stay_refused(self):
        for n in ("getcontext", "setcontext", "localcontext", "DefaultContext", "BasicContext", "ExtendedContext", "MAX_PREC", "MAX_EMAX",
                  "Clamped", "Rounded", "Subnormal", "Underflow", "FloatOperation", "DivisionImpossible", "DivisionUndefined", "InvalidContext",
                  "ConversionSyntax", "DecimalTuple", "HAVE_THREADS", "HAVE_CONTEXTVAR"):
            with self.subTest(name=n):
                self.assertIn("E_ATTR", codes(cell("y = decimal.%s" % n)))
                self.assertIn("E_IMPORT", codes(cell("pass", "from decimal import %s" % n)))

    def test_context_settings_stay_unreadable_and_unsettable(self):
        """A cell gives settings when it makes a Context; it cannot read or change them afterwards, or touch flags and traps."""
        for a in ("prec", "rounding", "Emin", "Emax", "capitals", "clamp", "flags", "traps", "clear_flags", "clear_traps", "power",
                  "create_decimal", "create_decimal_from_float", "Etiny", "Etop", "radix", "fma", "to_sci_string", "to_eng_string"):
            with self.subTest(attr=a):
                self.assertIn("E_ATTR", codes(cell("c = decimal.Context()\ny = c.%s" % a)))
        self.assertIn("E_ATTR", codes(cell("c = decimal.Context()\nc.prec = 5")))

    def test_new_attributes_reach_only_these_standard_values(self):
        """An attribute is allowed by name on any value, so list every value a cell can hold that has one of the new names.
        Each is a pure calculation on numbers (Counter.subtract changes the counter the cell made, like the allowed .update)."""
        import re, decimal, fractions, collections, itertools
        vals = ["", 1, 1.5, True, None, [], {}, set(), (), frozenset(), complex(1), decimal.Decimal(1), decimal.Context(), decimal.Decimal(1).as_tuple(),
                fractions.Fraction(1, 2), re.compile("a"), re.match("a", "a"), collections.Counter(), collections.OrderedDict(), collections.defaultdict(int),
                (lambda: 0), Exception(), decimal.Inexact(), iter([]), range(1), enumerate([]), zip(), map(int, []), filter(None, []), reversed([]),
                itertools.chain(), itertools.groupby(""), {}.items(), {}.keys(), {}.values(), decimal.Context, decimal.Decimal, decimal.Inexact,
                int, str, float, fractions.Fraction, collections.Counter, ValueError]
        want = {"multiply": {"Context"}, "subtract": {"Context", "Counter"}, "divide": {"Context"}, "scaleb": {"Context", "Decimal"},
                "as_tuple": {"Decimal"}, "digits": {"DecimalTuple"}}
        for a, holders in want.items():
            with self.subTest(attr=a):
                got = {(v.__name__ if isinstance(v, type) else type(v).__name__) for v in vals if hasattr(v, a)}
                self.assertEqual(got, holders)

class CallOnly(unittest.TestCase):
    def test_allowed_forms(self):
        for body in ("y = repr(0.1)", "y = repr(input_data)", "y = format(decimal.Decimal(1), 'f')", "y = format(1.5, ',.2f')",
                     "y = format(12, '08d')", "y = format(-3, '+')", "y = [format(v, 'f') for v in [decimal.Decimal(1)]]"):
            with self.subTest(body=body): self.assertEqual(whats(cell(body)), [])

    def test_used_as_a_value(self):
        for body in ("f = repr", "y = map(repr, [1])", "y = [format]", "y = repr.x", "y = {1: format}", "y = sorted([1], key=repr)",
                     "y = (repr)", "y = format if 1 else 2", "y = isinstance(repr, int)"):
            with self.subTest(body=body): self.assertIn("E_NAME", codes(cell(body)))

    def test_other_call_forms(self):
        for body in ("y = repr()", "y = repr(1, 2)", "y = repr(*[1])", "y = repr(obj=1)", "y = format(1)", "y = format(1, 'f', 2)",
                     "y = format(1, *['f'])", "y = format(1, format_spec='f')", "y = format(*[1, 'f'])", "y = format(**{'value': 1})"):
            with self.subTest(body=body): self.assertIn("E_NAME", codes(cell(body)))

    def test_format_spec_must_be_a_short_plain_literal(self):
        for spec in ("s", "x", "f"):
            self.assertEqual(whats(cell("y = format(1, %r)" % spec)), [])
        bad = ["input_data['spec']", "'f' + ''", "str('f')", "f'{1}'", "b'f'", "'n'", "',n'", "'a' * 3", "1",
               repr("{0.__class__}"), repr("{0}"), repr("{}"), repr("{0[0]}"), repr("!r"), repr("0" * 21)]
        for spec in bad:
            with self.subTest(spec=spec): self.assertIn("E_NAME", codes(cell("s = 'f'\ny = format(1, %s)" % spec)))

    def test_format_family_attributes_stay_refused(self):
        """The field lookups ("{0.__class__}", "{0[k]}") belong to str.format and str.format_map, which stay refused."""
        for body in ("y = '{0.__class__}'.format(1)", "y = '{0[a]}'.format_map({'a': 1})", "y = ''.format", "y = decimal.Decimal(1).__format__('f')",
                     "y = repr.__self__", "y = format.__module__", "y = (1).__repr__()", "y = '%s'.__mod__(1)"):
            with self.subTest(body=body): self.assertIn("E_ATTR", codes(cell(body)))

    def test_cannot_be_replaced(self):
        self.assertIn("E_NAME", codes(cell("repr = str")))
        self.assertIn("E_NAME", codes("def format(x, y):\n    return 1\n" + cell("pass", "")))
        self.assertIn("E_NAME", codes(cell("return {'r': [repr for repr in [1]]}")))

    def test_a_cell_has_no_way_to_give_a_value_its_own_repr_or_format(self):
        """repr and format call the value's own __repr__/__format__. A cell can only define the one exception class form,
        names starting with __ are refused, and setting attributes is refused, so every value has a standard-library method."""
        for src in ("class A(Exception):\n    def __repr__(self):\n        return 1\n" + cell("pass", ""),
                    "class A(Exception):\n    __format__ = 1\n" + cell("pass", ""),
                    cell("A = type('A', (), {})")):
            with self.subTest(src=src[:40]): self.assertTrue(policy.check(src))

class AtRunTime(unittest.TestCase):
    """The runner with policy 3, through the same path call/verify/register use."""
    def run_cell(self, body, inputs=None, head="import decimal", timeout=None):
        src = cell(body, head)
        return hub.run_isolated(src, hub.sha(src), inputs or [{}], timeout=timeout)

    def test_sample_passes_its_ground_truth_and_is_deterministic(self):
        rep = hub.gt_check(SAMPLE, sample_cases())
        self.assertEqual((rep["passed"], rep["total"]), (21, 21), rep["failures"]); self.assertTrue(rep["deterministic"])

    def test_sample_registers_with_policy_3(self):
        d = tempfile.mkdtemp()
        r = hub.register("exact_arith_sample", SAMPLE, {"description": "exact add/sub/mul/div", "input_schema": {}, "output_keys": ["ok"]},
                         sample_cases(), base=d)
        self.assertTrue(r["locked"], r)
        lock = json.loads(read(os.path.join(d, "exact_arith_sample", "1.0", "lock.json")))
        self.assertEqual(lock["policy"], 3)
        self.assertIsNone(seal.problem_all(lock, os.path.join(d, "exact_arith_sample", "1.0"), "exact_arith_sample", "1.0"))

    def test_flags_from_one_input_do_not_change_the_next(self):
        """Contexts made at the top keep their flags across the inputs of one run; traps fire on the operation itself, so the
        same input gives the same answer before and after one that raised."""
        src = SAMPLE
        ins = [{"op": "div", "a": 1, "b": 3}, {"op": "div", "a": 1, "b": 0}, {"op": "add", "a": 1e300, "b": 1e-300}, {"op": "div", "a": 1, "b": 3}]
        r = hub.run_isolated(src, hub.sha(src), ins)
        self.assertEqual(r[0], r[3]); self.assertEqual(r[1]["out"]["why"], "DivisionByZero"); self.assertEqual(r[2]["out"]["why"], "Inexact")

    def test_a_context_does_not_change_the_default_one(self):
        body = ("c = decimal.Context(prec=3, rounding=decimal.ROUND_DOWN)\nc.divide(decimal.Decimal(2), decimal.Decimal(3))\n"
                "return {'v': str(decimal.Decimal(2) / decimal.Decimal(3))}")
        r = self.run_cell(body)
        self.assertEqual(r[0]["out"]["v"], "0.6666666666666666666666666667")

    def test_repr_and_format_give_the_same_text_every_time(self):
        body = ("return {'r': [repr(v) for v in [0.1, 1e16, -0.0, 1 / 3, 'a', [1, 2.5], {'k': None}]],\n"
                "        'f': [format(decimal.Decimal(v), 'f') for v in ['1E+3', '1.50', '-0']] + [format(1234567.891, ',.2f')]}")
        a, b = self.run_cell(body), self.run_cell(body)
        self.assertEqual(a, b)
        self.assertEqual(a[0]["out"]["r"][:4], ["0.1", "1e+16", "-0.0", "0.3333333333333333"])
        self.assertEqual(a[0]["out"]["f"], ["1000", "1.50", "-0", "1,234,567.89"])

    def assertStopped(self, body):
        t = time.time()
        r = self.run_cell(body, timeout=3)
        self.assertFalse(r[0]["ok"], r); self.assertLessEqual(time.time() - t, 3 + 3)
        r = hub.run_isolated(SAMPLE, hub.sha(SAMPLE), [{"op": "add", "a": 1, "b": 2}])   # the next call answers normally
        self.assertEqual(r[0]["out"]["text"], "3")

    @unittest.skipUnless(limits.MEMORY_ENFORCED, "memory limit not enforced on this system")
    def test_large_precision_is_stopped_by_the_memory_limit(self):
        """prec and Emax as large as decimal allows, and wide format specs: the memory limit ends the work and the call fails."""
        for body in (
            "c = decimal.Context(prec=999999999999999999)\nreturn {'v': str(c.divide(decimal.Decimal(1), decimal.Decimal(3)))}",
            "c = decimal.Context(prec=999999999, Emax=999999999999999999, Emin=-999999999999999999)\nreturn {'v': len(str(c.divide(decimal.Decimal(1), decimal.Decimal(7))))}",
            "c = decimal.Context(prec=999999999)\nreturn {'v': str(c.sqrt(decimal.Decimal(2)))[:5]}",
            "c = decimal.Context(prec=999999999, Emin=-999999999999999999)\nreturn {'v': len(format(decimal.Decimal(1).quantize(decimal.Decimal(1).scaleb(-999999990, c), context=c), 'f'))}",
            "return {'v': len(format(1, '99999999999999999d'))}",
            "return {'v': len(format(1, '900000000d'))}"):
            with self.subTest(body=body[:70]): self.assertStopped(body)

    def test_long_calculation_is_stopped_by_the_time_limit(self):
        self.assertStopped("c = decimal.Context(prec=999999999)\nreturn {'v': str(c.exp(decimal.Decimal(2)))}")

    def test_new_names_trigger_no_event(self):
        """Run through the real runner (policy on, hook on): no import, file or other event."""
        rep = run_with(RUNNER, SAMPLE, [c["input"] for c in sample_cases()])[1]
        self.assertIsNone(rep["blocked"]); self.assertTrue(all(x["ok"] for x in rep["results"]))

class OlderInstalls(unittest.TestCase):
    """An install that knows only policy 2 checks every cell with its own policy before it runs it (_runner.py) and before it
    installs it (update.py, purity_check). Here the runner is given the version 2 runner and policy from main at 692b10e.
    No package shipped with them: 0.2.3 has no policy.py and is kept from newer cells by the frozen index.json
    (tests/test_index_freeze.py)."""
    def test_version_2_refuses_a_version_3_cell(self):
        code, rep = run_with(old_runner(), SAMPLE, [{"op": "add", "a": 1, "b": 2}])
        self.assertEqual(code, 3); self.assertEqual(rep["blocked"], "policy")
        self.assertTrue(any("Context" in p for p in rep["problems"]), rep["problems"])
        self.assertTrue(all(not r["ok"] for r in rep["results"]))

    def test_version_2_still_runs_a_version_2_cell(self):
        src = "def cell_executor(input_data):\n    return {'v': input_data.get('a', 0) + 1}\n"
        code, rep = run_with(old_runner(), src, [{"a": 1}])
        self.assertEqual(rep["results"], [{"ok": True, "out": {"v": 2}}])

    def test_every_shipped_cell_passes_both_versions(self):
        """Cells sealed under policy 2 need no new seal: both policy files allow every shipped cell.
        When the first policy 3 cell is shipped, narrow the policy 2 half of this test to the cells index.json lists; do not
        delete it. (tests/test_index_freeze.py checks those cells against the policy 2 checker as well.)"""
        import glob, importlib.util
        spec = importlib.util.spec_from_file_location("policy_v2", POLICY_V2); v2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)
        files = sorted(glob.glob(os.path.join(ROOT, "stemseal", "cells", "*", "*", "cell.py")))
        self.assertTrue(files)
        for f in files:
            src = read(f)
            with self.subTest(cell=os.path.relpath(f, ROOT)):
                self.assertEqual(v2.check(src), []); self.assertEqual(policy.check(src), [])
                lock = json.loads(read(os.path.join(os.path.dirname(f), "lock.json")))
                self.assertEqual(lock["policy"], 2)

    def test_the_kept_version_2_files_are_the_ones_on_main(self):
        """tests/data/policy2 must stay byte for byte the version 2 runner and policy of main at commit 692b10e."""
        import hashlib
        for f, want in V2_SHA256.items():
            with open(os.path.join(OLD, f), "rb") as fh: self.assertEqual(hashlib.sha256(fh.read()).hexdigest(), want, f)

V2_SHA256 = {"_runner.py": "78e9d0c7e6dc57bc6a2c7f24d51696644d75bf65adc73ab23baa272756a89090",
             "policy.py": "085706abfe5983aa0130b13d6daf5c1353fbf2ae32e96cda756ff1bd0bede0fe"}

if __name__ == "__main__":
    unittest.main()
