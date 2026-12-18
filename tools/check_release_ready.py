# -*- coding: utf-8 -*-
"""Is this stemseal ready to publish as a package? Run by the publish workflow before building (after `pip install .`).

  python tools/check_release_ready.py [--online]

Reads release_keys.json and trusted_releases.json the way stemseal itself reads them (stemseal.update), so an entry
stemseal would drop (empty, upper case, wrong length, a key repeated) fails here instead of shipping a package that
takes no cell release. Refuses the keys written in the repository's tests, and prints the 16-character fingerprint of
each key so the owner can compare it with the one on the USB stick. Checks that pyproject.toml and stemseal/__init__.py
carry the same version. With --online it also downloads the newest trusted cells-N and checks that it is out, signed
by a key of this package, and the release.json that trusted_releases.json lists. Uses no secret."""
import json, os, re, sys

FINGERPRINT = 16
HEX64 = re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{64}(?![0-9a-fA-F])")

def test_keys(tests_dir):
    """Every 64-hex string in the test files, and the public key it gives when used as a secret seed."""
    from stemseal import ed25519
    out = set()
    for root, _, names in os.walk(tests_dir):
        for name in names:
            if not name.endswith(".py"): continue
            with open(os.path.join(root, name), encoding="utf-8", errors="replace") as f: text = f.read()
            for h in HEX64.findall(text):
                h = h.lower(); out.add(h); out.add(ed25519.public_key(bytes.fromhex(h)).hex())
    return out

def _version(pyproject_text):
    m = re.search(r'(?m)^version\s*=\s*"([^"]+)"', pyproject_text)
    return m.group(1) if m else None

def check(raw_keys, raw_trusted, tests_dir, pyproject_text):
    """(problems, lines to print). raw_*: the files' JSON as read. stemseal's own reading is update.release_keys()."""
    from stemseal import update, __version__
    problems, lines = [], []
    keys = [k.hex() for k in update.release_keys()]
    entries = raw_keys.get("keys") if isinstance(raw_keys, dict) else None
    if not isinstance(entries, list): problems.append("release_keys.json: \"keys\" is not a list")
    elif len(entries) != len(keys): problems.append("release_keys.json: %d entries, stemseal reads %d of them as keys" % (len(entries), len(keys)))
    if len(set(keys)) != len(keys): problems.append("release_keys.json: a key is listed twice")
    if len(set(keys)) < 2: problems.append("release_keys.json: needs two different keys (main and spare), stemseal reads %d" % len(set(keys)))
    for k in sorted(set(keys) & test_keys(tests_dir)): problems.append("release_keys.json: %s is a test key from tests/" % k[:FINGERPRINT])
    for k in keys: lines.append("release key %s" % k[:FINGERPRINT])
    trusted = update.trusted_releases()
    if not isinstance(raw_trusted, dict): problems.append("trusted_releases.json is not an object")
    elif len(raw_trusted) != len(trusted): problems.append("trusted_releases.json: %d entries, stemseal reads %d" % (len(raw_trusted), len(trusted)))
    if not trusted: problems.append("trusted_releases.json lists no cell release")
    for n in sorted(trusted): lines.append("trusted cells-%d %s" % (n, trusted[n][:FINGERPRINT]))
    v = _version(pyproject_text)
    if v != __version__: problems.append("pyproject.toml says %s, stemseal/__init__.py says %s" % (v, __version__))
    return problems, lines

def check_online():
    """The newest trusted cells-N is published, signed by a key of this package, and is the listed release.json."""
    from stemseal import update, seal
    trusted = update.trusted_releases()
    if not trusted: return ["no trusted cell release to look for"], []
    n = max(trusted)
    try: raw, _, _, who = update.fetch_signed(n)
    except update.Refused as e: return ["cells-%d: %s" % (n, e)], []
    if seal.sha(raw) != trusted[n]: return ["cells-%d on GitHub is not the release.json trusted_releases.json lists" % n], []
    return [], ["cells-%d is out and signed by release key %s" % (n, who[:FINGERPRINT])]

def main(argv):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.append(root)             # after site-packages: the installed stemseal (pip install .) is read first
    from stemseal import update
    def load(name):
        try:
            with open(os.path.join(update.PKG, name), encoding="utf-8") as f: return json.load(f)
        except (OSError, ValueError): return None
    with open(os.path.join(root, "pyproject.toml"), encoding="utf-8") as f: py = f.read()
    problems, lines = check(load("release_keys.json"), load("trusted_releases.json"), os.path.join(root, "tests"), py)
    if "--online" in argv and not problems:
        p, l = check_online(); problems += p; lines += l
    for l in lines: print(l)
    for p in problems: print("not ready: " + p)
    return 1 if problems else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
