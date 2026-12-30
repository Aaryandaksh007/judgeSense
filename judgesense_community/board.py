"""Build the leaderboard and contributor list from community/results."""

from __future__ import annotations

import json
import re
from pathlib import Path

from . import core, onepaste
from .validate import HANDLE_RE, is_control, load_replies, load_submission, validate_dir

EMPTY = "No community runs yet. Yours can be the first."
KEY = ("mode", "app", "model", "model_revision", "quantization", "thinking")
MIN_SHARES = 4  # 100 items per task, the declared support floor in PREREGISTRATION.md
APP_NOTE = ("Apps get 50 items per prompt and use their own settings. An earlier test in this repository "
            "(data/claude_code/_staged/README.md) found that this lowers repeat agreement, so app rows must "
            "not be compared with the other tables.")


def escape(text: str) -> str:
    """Make free text inert in Markdown, HTML and GitHub mentions."""
    out = []
    for ch in str(text):
        if is_control(ch) or "\u202a" <= ch <= "\u202e" or "\u2066" <= ch <= "\u2069":
            continue
        if ch in "&<>|`[]*_\\~\"":
            out.append(f"&#{ord(ch)};")
        elif ch == "#":
            out.append("&#35;\u200b")
        elif ch == "@":
            out.append("@\u200b")
        else:
            out.append(ch)
    return "".join(out).replace("://", ":\u200b//").replace("www.", "www\u200b.")


def _optional_json(path: Path, default):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default
    return value if isinstance(value, type(default)) else default


def collect(root: Path) -> list[dict]:
    results = root / "community" / "results"
    runs = []
    if results.is_dir():
        for folder in sorted(results.iterdir(), key=lambda p: p.name):
            if not folder.is_dir() or validate_dir(folder):
                continue
            sub = load_submission(folder)
            replies = {r["pair_id"]: r for r in load_replies(folder)}
            runs.append({"sub": sub, "replies": replies, "rows": core.load_rows(sub["set"], sub["share"])})
    return _arrival(root, runs)


def _arrival(root: Path, runs: list[dict]) -> list[dict]:
    """Order runs by when they were merged, not by the start time they claim.

    community/order.json lists run ids in the order this script first saw them.
    """
    path = root / "community" / "order.json"
    by_id = {r["sub"]["id"]: r for r in runs}
    known = [i for i in _optional_json(path, []) if isinstance(i, str) and i in by_id]
    new = sorted(set(by_id) - set(known), key=lambda i: (by_id[i]["sub"]["started_at"], i))
    order = list(dict.fromkeys(known + new))
    path.write_bytes((json.dumps(order, indent=1) + "\n").encode("utf-8"))
    return [by_id[i] for i in order]


def _label_agreement(a: dict, b: dict) -> float:
    same = total = 0
    for row in a["rows"]:
        x = core.labels(row["task_type"], a["replies"][row["pair_id"]])
        y = core.labels(row["task_type"], b["replies"][row["pair_id"]])
        same += sum(i == j for i, j in zip(x, y))
        total += 4
    return same / total


def judges(runs: list[dict]) -> list[dict]:
    """Pool share runs by judge. The first run of a share counts; others are reproductions."""
    groups: dict[tuple, list] = {}
    for r in runs:
        if r["sub"]["set"] == "share":
            groups.setdefault(tuple(r["sub"][k] for k in KEY), []).append(r)
    out = []
    for key, group in sorted(groups.items()):
        first: dict[int, dict] = {}
        repro = []
        for r in group:
            k = r["sub"]["share"]
            if k not in first:
                first[k] = r
            elif r["sub"]["github"].lower() != first[k]["sub"]["github"].lower():
                repro.append({"share": k, "github": r["sub"]["github"],
                              "agreement": _label_agreement(first[k], r)})
        rows = {row["pair_id"]: row for r in first.values() for row in r["rows"]}
        replies = {p: v for r in first.values() for p, v in r["replies"].items()}
        out.append({**dict(zip(KEY, key)), "shares": sorted(first), "reproductions": repro,
                    "scores": core.score(rows, replies, core.SHARE_TASKS) if len(first) >= MIN_SHARES else None,
                    "unparseable": sum(v == core.UNCLEAR for p, row in rows.items()
                                       for v in core.labels(row["task_type"], replies[p])) / (4 * len(rows)),
                    "people": sorted({r["sub"]["github"] for r in first.values()}, key=str.lower)})
    return out


def _person(handle: str) -> str:
    return f"[{handle}](https://github.com/{handle})"


def _cell(s: dict) -> str:
    star = "" if s["passes_floor"] else "*"
    return f"{s['delta']:+.3f} [{s['ci_low']:+.3f}, {s['ci_high']:+.3f}]{star}"


def _order(scores, name: str):
    if not scores:
        return (True, True, 0.0, name)
    values = scores.values()
    return (False, not all(s["passes_floor"] for s in values), -sum(s["delta"] for s in values) / len(values), name)


def _table(head: list[str], rows: list[list[str]]) -> list[str]:
    if not rows:
        return [EMPTY]
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head),
            *("| " + " | ".join(r) + " |" for r in rows)]


def _share_table(items: list[dict], app: bool) -> list[str]:
    head = ["Judge", "App" if app else "Quant", "Factuality", "Coherence", "Shares", "Unparseable",
            "Reproductions", "Run by"]
    rows = []
    for j in sorted(items, key=lambda j: _order(j["scores"], j["model"])):
        progress = f"{len(j['shares'])} of {core.SHARES} shares"
        cells = [_cell(j["scores"][t]) if j["scores"] else progress for t in core.SHARE_TASKS]
        repro = ", ".join(f"share {r['share']}: {r['agreement']:.0%} same labels" for r in j["reproductions"])
        rows.append([escape(j["model"]), escape(j["app"] if app else j["quantization"]), *cells, progress,
                     f"{j['unparseable']:.1%}", repro or "none yet", ", ".join(map(_person, j["people"]))])
    return _table(head, rows)


def _full_table(runs: list[dict]) -> list[str]:
    full = []
    for r in runs:
        if r["sub"]["set"] == "full":
            by_id = {row["pair_id"]: row for row in r["rows"]}
            full.append({**r["sub"], "scores": core.score(by_id, r["replies"], core.TASKS)})

    def agrees(a, b):
        return (a["github"].lower() != b["github"].lower() and a["model_revision"] != "unknown"
                and all(a[k] == b[k] for k in KEY)
                and all(abs(a["scores"][t][k] - b["scores"][t][k]) <= 0.05 + 1e-12
                        for t in core.TASKS for k in ("jss", "ceiling")))

    head = ["Judge", "Quant", *[t.capitalize() for t in core.TASKS], "Content-following", "Run by", "Status",
            "Data"]
    rows = []
    for r in sorted(full, key=lambda r: _order(r["scores"], r["id"])):
        cf = [r["scores"][t]["content_following"] for t in core.PAIRWISE]
        cf = [c for c in cf if c is not None]
        rows.append([escape(r["model"]), escape(r["quantization"]), *[_cell(r["scores"][t]) for t in core.TASKS],
                     f"{sum(cf) / len(cf):.3f}" if cf else "n/a", _person(r["github"]),
                     "Reproduced" if any(agrees(r, o) for o in full) else "Submitted",
                     f"[files](results/{r['id']}/)"])
    return _table(head, rows)


def paper_rows(data_root: Path) -> list[dict]:
    base = data_root / "data" / "results_v2"
    summary = _optional_json(base / "metrics_summary.json", {})
    cells = _optional_json(base / "relevance_position_balanced.json", {}).get("cells", {})
    out = []
    for judge in sorted(set(summary) | set(cells)):
        row = {"judge": judge}
        for task in ("factuality", "coherence", "preference", "relevance"):
            try:
                d = (cells[judge]["disagree"]["balanced"] if task == "relevance"
                     else summary[judge][task]["jss_repeat_delta"])
                row[task] = {"delta": float(d["delta"]), "ci_low": float(d["ci_lower"]),
                             "ci_high": float(d["ci_upper"])}
            except (KeyError, TypeError, ValueError):
                row[task] = None
        out.append(row)
    return out


def _paper_table(rows: list[dict]) -> list[str]:
    note = ("These ran through hosted APIs under the paper's settings, with repeats on original-order rows "
            "only (relevance balanced as in ERRATA section 9), so they are not directly comparable with "
            "local runs.")
    out = ["## Paper judges (arXiv v3)", "", note, ""]
    if not rows:
        return out + ["Released result files were not found."]
    tasks = ("factuality", "coherence", "preference", "relevance")
    cells = [[r["judge"], *("n/a" if r[t] is None else
              f"{r[t]['delta']:+.3f} [{r[t]['ci_low']:+.3f}, {r[t]['ci_high']:+.3f}]" for t in tasks)] for r in rows]
    return out + _table(["Judge", *[t.capitalize() for t in tasks]], cells)


def _verified(sub: dict, field: str, verified: dict) -> str:
    text = escape(sub[field])
    entry = verified.get(sub["github"].lower())
    if text and isinstance(entry, dict) and entry.get(field) == sub[field]:
        text += " (email confirmed)"
    return text


def _who(runs: list[dict], verified: dict) -> list[str]:
    rows = []
    for r in sorted(runs, key=lambda r: (r["sub"]["github"].lower(), r["sub"]["id"])):
        s = r["sub"]
        blank = "" if s["university"] or s["company"] else "not given"
        judge = escape(s["model"]) + (f" ({escape(s['app'])})" if s["app"] else "")
        rows.append([_person(s["github"]), _verified(s, "university", verified) or blank,
                     _verified(s, "company", verified), judge,
                     str(s["share"]) if s["set"] == "share" else "full", f"[files](results/{s['id']}/)"])
    return _table(["Person", "University", "Company", "Judge", "Share", "Data"], rows)


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


SETS_NOTE = ("Someone pastes one line into a chat app, and the app judges 50 items in that chat. A share needs four such "
             "answer sets: two for each wording, all from separate chats. The app reads a short instruction page "
             "first and may be set up differently for each person, so don't compare these rows with other tables. A "
             f"score appears once {MIN_SHARES} shares are complete, which takes {MIN_SHARES * 4} answer sets.")


def _sets_table(pooled: list[dict]) -> list[str]:
    goal = MIN_SHARES * 4
    rows = []
    for j in sorted(pooled, key=lambda j: (*_order(j["scores"], ""), -j["useful"], j["model"])):
        cells = [_cell(j["scores"][t]) if j["scores"] else "not yet" for t in core.SHARE_TASKS]
        rows.append([escape(j["model"]), escape(j["app"]), *cells, str(j["sets"]),
                     "scored" if j["scores"] else f"{max(1, goal - j['useful'])} or more",
                     ", ".join(map(_person, j["people"]))])
    return _table(["Model", "App", "Factuality", "Coherence", "Answer sets", "Still needed", "Run by"], rows)


def _headline(runs: list[dict]) -> str:
    """People, runs and distinct affiliations. Spelling variants count separately."""
    if not runs:
        return "Add the first run: [CONTRIBUTE_WITH_AI.md](../CONTRIBUTE_WITH_AI.md)."
    people = {r["sub"]["github"].lower() for r in runs}
    places = [{" ".join(r["sub"][f].casefold().split()) for r in runs} - {""} for f in ("university", "company")]
    return (f"So far: {_count(len(people), 'person', 'people')}, {_count(len(runs), 'run', 'runs')}, "
            f"{_count(len(places[0]), 'university', 'universities')} and "
            f"{_count(len(places[1]), 'company', 'companies')}. "
            "Add yours: [CONTRIBUTE_WITH_AI.md](../CONTRIBUTE_WITH_AI.md).")


def _needed(pooled: list[dict]) -> list[str]:
    """Judges closest to a score, with the shares nobody has run."""
    out = []
    for j in sorted(pooled, key=lambda j: (-len(j["shares"]), j["model"])):
        left = [str(k) for k in range(1, core.SHARES + 1) if k not in j["shares"]]
        if len(j["shares"]) < MIN_SHARES:
            name = escape(j["model"]) + (f" ({escape(j['app'])})" if j["app"] else "")
            out.append(f"- {name}: {_count(MIN_SHARES - len(j['shares']), 'more share', 'more shares')} until it "
                       f"gets a score. Open shares: {', '.join(left)}.")
    return ["## Shares needed", "", *out[:10], ""] if out else []


def _credits(path: Path) -> list[dict]:
    out = []
    for c in _optional_json(path, []):
        if not isinstance(c, dict):
            continue
        g, what, link = c.get("github"), c.get("what"), c.get("link")
        if (isinstance(g, str) and HANDLE_RE.fullmatch(g) and isinstance(what, str)
                and isinstance(link, str) and re.fullmatch(r"https://[^\s()|<>\[\]]+", link)):
            out.append({"github": g, "what": what, "link": link})
    return out


def _contributors(runs: list[dict], pooled: list[dict], credits: list[dict], verified: dict, sets=()) -> list[str]:
    people: dict[str, dict] = {}
    for r in runs:
        p = people.setdefault(r["sub"]["github"].lower(), {"github": r["sub"]["github"], "runs": [], "credits": []})
        p["runs"].append(r["sub"])
    for c in sorted(credits, key=lambda c: (c["github"].lower(), c["what"], c["link"])):
        people.setdefault(c["github"].lower(), {"github": c["github"], "runs": [], "credits": []})["credits"].append(c)
    last_set = {}
    for s in sets:
        p = people.setdefault(s["github"].lower(), {"github": s["github"], "runs": [], "credits": []})
        p["credits"].append({"what": f"answer set {s['model']}, s{s['share']}w{s['wording']}",
                             "link": f"{onepaste.REPO_URL}/issues/{s['issue']}"})
        last_set[s["github"].lower()] = s
    rows = []
    for key in sorted(people):
        p = people[key]
        last = p["runs"][-1] if p["runs"] else last_set.get(key)
        university = _verified(last, "university", verified) if last else ""
        company = _verified(last, "company", verified) if last else ""
        if last and not (last["university"] or last["company"]):
            university = "not given"
        links = [f"[{escape(s['id'])}](results/{s['id']}/)" for s in p["runs"]]
        links += [f"[{escape(c['what'])}]({c['link']})" for c in p["credits"]]
        repro = sum(x["github"].lower() == key for j in pooled for x in j["reproductions"])
        rows.append([_person(p["github"]), university, company, str(len(p["runs"])), str(repro), ", ".join(links)])
    return ["# Contributors", "",
            *_table(["Contributor", "University", "Company", "Runs", "Reproductions", "Links"], rows)]


def build(root, data_root=None) -> dict:
    root = Path(root)
    data_root = Path(data_root or (root if (root / "data" / "results_v2").is_dir() else core.REPO_ROOT))
    community = root / "community"
    community.mkdir(parents=True, exist_ok=True)
    verified = _optional_json(community / "verified.json", {})
    runs = collect(root)
    pooled = judges(runs)
    sets = onepaste.load_sets(root)
    chats = onepaste.pool(sets, MIN_SHARES)
    paper = paper_rows(data_root)
    md = [
        "# JudgeSense community leaderboard", "",
        "These are exploratory community runs. They are separate from the paper and its results.", "",
        _headline(runs + [{"sub": s} for s in sets]), "",
        "## Who ran what", "",
        "People type in their own university and company. Every run is a personal contribution, and no "
        "institution or company has endorsed it. \"Email confirmed\" means the person wrote to us from an "
        "address there.", "",
        *_who(runs, verified), "",
        *_needed(pooled),
        "## How to read this", "",
        "- Delta JSS is agreement across two wordings minus agreement when the same wording is repeated. "
        "Closer to 0 is more stable.",
        "- A judge that always gives one answer looks perfectly stable, so stability counts only with the "
        "accuracy floor passed. A `*` marks a task where the floor is not passed.",
        "- Intervals that overlap are not a ranking.",
        f"- A judge is scored once {MIN_SHARES} different shares are in (100 items per task).", "",
        "## Local judges", "", *_share_table([j for j in pooled if j["mode"] == "local"], False), "",
        "## Assistant apps (batched)", "", APP_NOTE, "",
        *_share_table([j for j in pooled if j["mode"] != "local"], True), "",
        "## One-paste answer sets", "", SETS_NOTE, "", *_sets_table(chats), "",
        "## Full runs", "", *_full_table(runs), "",
        *_paper_table(paper),
    ]
    found: dict[str, set] = {}
    for r in runs:
        found.setdefault(r["sub"].get("found_via", "not_said"), set()).add(r["sub"]["github"].lower())
    data = {"people_by_found_via": {k: len(v) for k, v in sorted(found.items())}, "judges": pooled, "runs": [r["sub"] for r in sorted(runs, key=lambda r: r["sub"]["id"])],
            "answer_sets": [{k: v for k, v in s.items() if k != "answers"} for s in sets], "chat_judges": chats,
            "paper_judges": paper}
    for name, text in (("LEADERBOARD.md", "\n".join(md) + "\n"),
                       ("leaderboard.json", json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"),
                       ("CONTRIBUTORS.md", "\n".join(_contributors(
                           runs, pooled, _credits(community / "credits.json"), verified, sets)) + "\n")):
        (community / name).write_bytes(text.encode("utf-8"))
    for name in ("START.md", "CONTRIBUTE_WITH_AI.md"):
        page = root / name
        if page.is_file():
            text = page.read_bytes().decode("utf-8").replace("\r\n", "\n")
            page.write_bytes(onepaste.refresh(
                onepaste.refresh(text, onepaste.links(sets)), onepaste.questions(sets),
                onepaste.Q_START, onepaste.Q_END).encode("utf-8"))
    return data
