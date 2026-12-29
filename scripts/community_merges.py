"""Rebuilds community/MERGES.md: every merged contribution from someone other than the maintainer.

    python scripts/community_merges.py      (needs the gh CLI)

Pull requests count when merged. Runs sent through the chat form count when their
issue was closed as completed. Titles and names are untrusted, so they are escaped.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from judgesense_community.board import escape  # noqa: E402
from scripts.community_ci import OWNER, REPO, listing  # noqa: E402

GOAL = 30


def merged(pulls: list[dict], forms: list[dict]) -> list[dict]:
    """Outside contributions, oldest first."""
    out = []
    for p in pulls:
        user = p.get("user") or {}
        if p.get("merged_at") and user.get("type") == "User" and user["login"].lower() != OWNER.lower():
            kind = "run" if p["title"].startswith("Community run:") else "code or docs"
            out.append({"when": p["merged_at"], "who": user["login"], "kind": kind, "what": p["title"],
                        "number": p["number"], "url": f"https://github.com/{REPO}/pull/{p['number']}"})
    for i in forms:
        user = i.get("user") or {}
        if ("pull_request" not in i and i.get("state_reason") == "completed" and i.get("closed_at")
                and user.get("type") == "User" and user["login"].lower() != OWNER.lower()):
            out.append({"when": i["closed_at"], "who": user["login"], "kind": "run", "what": "Run from a chat app",
                        "number": i["number"], "url": f"https://github.com/{REPO}/issues/{i['number']}"})
    return sorted(out, key=lambda r: (r["when"], r["number"]))


def render(rows: list[dict]) -> str:
    people = len({r["who"].lower() for r in rows})
    runs = sum(r["kind"] == "run" for r in rows)
    lines = ["# Merged contributions", "",
             "Everything merged from people other than the maintainer. This page updates itself.", "",
             "| Merged | People | Runs | Code or docs | First goal |", "|---|---|---|---|---|",
             f"| {len(rows)} | {people} | {runs} | {len(rows) - runs} | {GOAL} people |", "",
             "| # | Date (UTC) | Person | Kind | What | Link |", "|---|---|---|---|---|---|"]
    lines += [f"| {n} | {r['when'][:10]} | [{escape(r['who'])}](https://github.com/{r['who']}) | {r['kind']} | "
              f"{escape(r['what'][:120])} | [#{r['number']}]({r['url']}) |" for n, r in enumerate(rows, 1)]
    return "\n".join(lines + ["", "Want to be next? [Add a run](../CONTRIBUTE_WITH_AI.md) or pick a "
                              f"[starter issue](https://github.com/{REPO}/labels/good%20first%20issue).", ""])


def main() -> int:
    rows = merged(listing(f"repos/{REPO}/pulls?state=closed&base=main"),
                  listing(f"repos/{REPO}/issues?state=closed&labels=chat-run"))
    (ROOT / "community" / "MERGES.md").write_text(render(rows), encoding="utf-8", newline="\n")
    print(f"{len(rows)} merged")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
