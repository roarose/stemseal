# -*- coding: utf-8 -*-
"""Cell-request report, read-only: what came in through GitHub issues, how fast it was answered and shipped,
and how often each cell release was taken. It reads the public GitHub API only; nothing comes from users' machines.

  python tools/demand_report.py [--since 2026-12-18] [--owner roarose] [--json]

GITHUB_TOKEN (optional) raises the API rate limit. The owner's own issues are not counted as outside requests.

What it shows:
  requests      cell-request issues by outside accounts (label cell-request, or a title starting "cell request")
  by state      open / accepted / needs-info / exists / declined / shipped (closed with none of the other labels)
  first answer  days from the issue to the first comment by the owner
  shipped in    days from the issue to its closing, for shipped requests
  repeat        outside accounts with two or more requests (one sign of a place that came back)
  releases      per cells-N tag: downloads of release.json.sig, which `stemseal update` fetches each time it takes
                that release (a count of fetches, bots and CI included, not of people)
  gate          stage 1 gate of the roadmap: 5 outside requests and 2 places that came back within 6 weeks of --since
"""
import json, os, sys, urllib.request
from datetime import datetime, timedelta

REPO = "roarose/stemseal"
API = "https://api.github.com/repos/" + REPO
LABELS = ("accepted", "needs-info", "exists", "declined")


def get(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "stemseal-demand-report"})
    if os.environ.get("GITHUB_TOKEN"): req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    with urllib.request.urlopen(req, timeout=30) as r: return json.loads(r.read().decode("utf-8"))


def pages(url):
    out, n = [], 1
    while True:
        page = get("%s%sper_page=100&page=%d" % (url, "&" if "?" in url else "?", n))
        out += page
        if len(page) < 100: return out
        n += 1


def when(s): return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ")
def days(a, b): return round((when(b) - when(a)).total_seconds() / 86400, 1)


def is_request(i):
    names = {l["name"] for l in i.get("labels", [])}
    return "pull_request" not in i and ("cell-request" in names or i["title"].lower().startswith("cell request"))


def state(i):
    names = {l["name"] for l in i.get("labels", [])}
    for l in ("declined", "exists", "needs-info"):
        if l in names: return l
    if i["state"] == "closed": return "shipped"
    return "accepted" if "accepted" in names else "open"


def report(since, owner):
    issues = [i for i in pages(API + "/issues?state=all&since=%sT00:00:00Z" % since) if is_request(i) and i["created_at"][:10] >= since]
    outside = [i for i in issues if i["user"]["login"].lower() != owner.lower()]
    rows = []
    for i in outside:
        first = None
        if i.get("comments"):
            for c in pages(i["comments_url"]):
                if c["user"]["login"].lower() == owner.lower(): first = c["created_at"]; break
        st = state(i)
        rows.append({"number": i["number"], "by": i["user"]["login"], "title": i["title"][:80], "state": st, "created": i["created_at"][:10],
                     "first_answer_days": days(i["created_at"], first) if first else None,
                     "shipped_days": days(i["created_at"], i["closed_at"]) if st == "shipped" and i.get("closed_at") else None})
    per = {}
    for r in rows: per[r["by"]] = per.get(r["by"], 0) + 1
    releases = []
    for rel in pages(API + "/releases"):
        if rel["tag_name"].startswith("cells-") and not rel.get("draft"):
            sig = [a["download_count"] for a in rel.get("assets", []) if a["name"] == "release.json.sig"]
            releases.append({"tag": rel["tag_name"], "published": (rel.get("published_at") or "")[:10], "sig_downloads": sig[0] if sig else 0})
    deadline = (datetime.strptime(since, "%Y-%m-%d") + timedelta(weeks=6)).strftime("%Y-%m-%d")
    repeat = sorted(a for a, n in per.items() if n >= 2)
    return {"since": since, "gate_deadline": deadline, "requests": len(rows),
            "by_state": {s: sum(1 for r in rows if r["state"] == s) for s in ("open", "accepted") + LABELS[1:] + ("shipped",)},
            "repeat_accounts": repeat, "rows": rows, "releases": releases,
            "gate": {"outside_requests": "%d/5" % len(rows), "repeat_places_seen_here": "%d/2" % len(repeat),
                     "note": "places that came back also count when a requester says in an issue that a cell helped; read those by hand"}}


def main(argv):
    since, owner = "2026-12-18", "roarose"
    if "--since" in argv: since = argv[argv.index("--since") + 1]
    if "--owner" in argv: owner = argv[argv.index("--owner") + 1]
    r = report(since, owner)
    if "--json" in argv: print(json.dumps(r, ensure_ascii=False, indent=1)); return 0
    print("Cell requests since %s (gate deadline %s)" % (r["since"], r["gate_deadline"]))
    print("outside requests: %d   by state: %s" % (r["requests"], ", ".join("%s %d" % kv for kv in r["by_state"].items())))
    for x in r["rows"]:
        print("  #%d %-10s %s by %s  first answer %s d, shipped %s d  %s" % (x["number"], x["state"], x["created"], x["by"],
              x["first_answer_days"] if x["first_answer_days"] is not None else "-", x["shipped_days"] if x["shipped_days"] is not None else "-", x["title"]))
    print("accounts with 2+ requests: %s" % (", ".join(r["repeat_accounts"]) or "-"))
    for x in r["releases"]: print("  %s (%s): release.json.sig fetched %d times" % (x["tag"], x["published"], x["sig_downloads"]))
    print("gate: outside requests %s, came back %s (%s)" % (r["gate"]["outside_requests"], r["gate"]["repeat_places_seen_here"], r["gate"]["note"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
