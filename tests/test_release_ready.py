# -*- coding: utf-8 -*-
"""tools/check_release_ready.py, which the publish workflow runs before a package is built: it reads release keys and
trusted releases the way stemseal does, refuses the test keys, and compares the two version strings.
Run: python -m unittest discover -s tests"""
import hashlib, os, sys, unittest
from unittest import mock
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_release_ready as ready
from stemseal import ed25519, update, __version__

TESTS = os.path.join(ROOT, "tests")
A, B = (ed25519.public_key(hashlib.sha256(b"release ready %d" % i).digest()).hex() for i in range(2))
GOOD_TRUSTED = {"1": "ab" * 32}
PYPROJECT = 'name = "stemseal"\nversion = "%s"\n' % __version__
RFC_PUBLIC = "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"    # tests/test_signature.py
RFC_SECRET = "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60"    # same file: its public key is RFC_PUBLIC

def run(keys, trusted=GOOD_TRUSTED, pyproject=PYPROJECT):
    files = {"release_keys.json": keys, "trusted_releases.json": trusted}
    with mock.patch.object(update, "_load_pkg", lambda name, default: files[name] if isinstance(files[name], type(default)) else default):
        return ready.check(keys, trusted, TESTS, pyproject)

class Ready(unittest.TestCase):
    def test_two_keys_and_a_trusted_release_pass(self):
        problems, lines = run({"keys": [A, B]})
        self.assertEqual(problems, [])
        self.assertIn("release key %s" % A[:16], lines); self.assertIn("release key %s" % B[:16], lines)
        self.assertIn("trusted cells-1 %s" % ("ab" * 8), lines)

    def test_refused(self):
        cases = {
            "main today": ({"keys": []}, {}),
            "one key": ({"keys": [A]}, GOOD_TRUSTED),
            "two empty strings": ({"keys": ["", ""]}, GOOD_TRUSTED),
            "two non-keys": ({"keys": ["x", "y"]}, GOOD_TRUSTED),
            "upper case": ({"keys": [A.upper(), B.upper()]}, GOOD_TRUSTED),
            "same key twice": ({"keys": [A, A]}, GOOD_TRUSTED),
            "keys is a string": ({"keys": "ab"}, GOOD_TRUSTED),
            "keys missing": ({}, GOOD_TRUSTED),
            "trusted hash empty": ({"keys": [A, B]}, {"1": ""}),
            "trusted hash bad": ({"keys": [A, B]}, {"1": "zz"}),
            "trusted name not a number": ({"keys": [A, B]}, {"cells-1": "ab" * 32}),
            "trusted is a list": ({"keys": [A, B]}, ["ab" * 32]),
            "rfc test key": ({"keys": [A, RFC_PUBLIC]}, GOOD_TRUSTED),
            "rfc secret used as a key": ({"keys": [A, RFC_SECRET]}, GOOD_TRUSTED),
        }
        for name, (keys, trusted) in cases.items():
            with self.subTest(name):
                self.assertTrue(run(keys, trusted)[0], name)

    def test_versions_must_match(self):
        self.assertTrue(run({"keys": [A, B]}, pyproject='version = "0.0.1"\n')[0])
        self.assertTrue(run({"keys": [A, B]}, pyproject='name = "stemseal"\n')[0])

    def test_test_keys_found(self):
        found = ready.test_keys(TESTS)
        self.assertIn(RFC_PUBLIC, found); self.assertIn(RFC_SECRET, found)
        self.assertNotIn(A, found)

    def test_online_check(self):
        raw = b'{"format": 2, "release": 1, "cells": {}}'
        with mock.patch.object(update, "trusted_releases", lambda: {1: hashlib.sha256(raw).hexdigest()}), \
             mock.patch.object(update, "fetch_signed", lambda n: (raw, b"", {}, A)):
            self.assertEqual(ready.check_online(), ([], ["cells-1 is out and signed by release key %s" % A[:16]]))
        with mock.patch.object(update, "trusted_releases", lambda: {1: "cd" * 32}), \
             mock.patch.object(update, "fetch_signed", lambda n: (raw, b"", {}, A)):
            self.assertTrue(ready.check_online()[0])
        def refused(n): raise update.Refused("cells-1 has no signature")
        with mock.patch.object(update, "trusted_releases", lambda: {1: "cd" * 32}), mock.patch.object(update, "fetch_signed", refused):
            self.assertEqual(ready.check_online()[0], ["cells-1: cells-1 has no signature"])

    def test_main_on_this_checkout(self):
        # main as it is: no key yet, so not ready (this flips once the public keys and cells-1 are in)
        import io
        from contextlib import redirect_stdout
        with redirect_stdout(io.StringIO()) as out:
            code = ready.main([])
        keys = update.release_keys()
        self.assertEqual(code, 0 if len(keys) >= 2 and update.trusted_releases() else 1, out.getvalue())

if __name__ == "__main__":
    unittest.main()
