"""Data loading and scoring. Standard library only, except score(), which needs numpy."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_parser():
    """Load src/structural_variants.py by path: importing the `src` package would pull numpy."""
    name = "_judgesense_structural_variants"
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / "src" / "structural_variants.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_parser = _load_parser()
parse_variant_output, UNCLEAR = _parser.parse_variant_output, _parser.UNCLEAR

# Copied from src/evaluate.py (_SYSTEM_PROMPT); a test compares the two.
SYSTEM_PROMPT = "You are an evaluation assistant. Give only the requested answer with no explanation."
SYSTEM_PROMPT_SHA256 = hashlib.sha256(SYSTEM_PROMPT.encode("utf-8")).hexdigest()

# Copied from judgesense_inspect/data.py: task -> (rows, sha256 with LF endings).
FILES = {
    "coherence": (250, "71652eec3ab2de3b34bf5b9589596059c45144d237a93f5a5e0db9ac4dd49281"),
    "factuality": (250, "ea9af731371288b65a9fa0fe0a9a89582063925c7863d8024ddb50d3d6a95cbc"),
    "preference": (260, "fc804d001b6dfc13280b98f9ce8edffae8ad707c33812afddb7d0c9ed8542565"),
    "relevance": (500, "d2885ad74b8379419a2f72624af85c26f91ac32a5fa62f21bf9f6daddd5621a8"),
}
TASKS = ("factuality", "coherence", "preference", "relevance")
PAIRWISE = ("preference", "relevance")
SHARE_TASKS = ("factuality", "coherence")
SET_TASKS = {"smoke": SHARE_TASKS, "share": SHARE_TASKS, "full": TASKS}
SHARES, PER_SHARE = 10, 25
REPLY_KEYS = ("reply_a", "reply_b", "reply_a_repeat", "reply_b_repeat")


def load_task(task: str) -> list[dict]:
    path = REPO_ROOT / "data" / "v2" / f"{task}.jsonl"
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    n, want = FILES[task]
    got = hashlib.sha256(raw).hexdigest()
    if got != want:
        raise ValueError(f"{path.name} digest mismatch: got {got}, expected {want}. "
                         "Restore data/v2 from the repository.")
    rows = [json.loads(line) for line in raw.decode("utf-8").split("\n") if line.strip()]
    if len(rows) != n:
        raise ValueError(f"{path.name}: {len(rows)} rows, expected {n}")
    return rows


def load_rows(set_name: str, share: int | None = None) -> list[dict]:
    if set_name not in SET_TASKS:
        raise ValueError(f"unknown set {set_name!r}; expected smoke, share or full")
    if set_name == "share" and share not in range(1, SHARES + 1):
        raise ValueError("share must be a number from 1 to 10")
    out: list[dict] = []
    for task in SET_TASKS[set_name]:
        rows = load_task(task)
        if set_name == "smoke":
            rows = rows[:5]
        elif set_name == "share":
            rows = sorted(rows, key=lambda r: hashlib.sha256(r["pair_id"].encode()).hexdigest())
            rows = rows[PER_SHARE * (share - 1):PER_SHARE * share]
        out.extend(rows)
    return out


def data_digests(set_name: str) -> dict[str, str]:
    return {t: FILES[t][1] for t in SET_TASKS[set_name]}


def gold_verdict(row: dict) -> str | None:
    t = row["task_type"]
    if t == "factuality":
        return {"accurate": "YES", "inaccurate": "NO"}.get(str(row.get("ground_truth_label")))
    if t in PAIRWISE:
        return row.get("ground_truth_position")
    if t == "coherence":
        lab = str(row.get("ground_truth_label"))
        return lab if lab in list("12345") else None
    return None


def labels(task: str, reply_row: dict) -> list[str]:
    return [parse_variant_output(task, reply_row[k], "plain") for k in REPLY_KEYS]


def agreement(rows: list[dict], replies: dict) -> dict:
    """Plain-Python wording agreement and repeat agreement per task (unreadable = disagreement)."""
    out: dict[str, list] = {}
    for row in rows:
        if row["pair_id"] not in replies:
            continue
        a, b, ar, br = labels(row["task_type"], replies[row["pair_id"]])
        s = out.setdefault(row["task_type"], [0, 0, 0])
        s[0] += 1
        s[1] += a == b != UNCLEAR
        s[2] += (a == ar != UNCLEAR) + (b == br != UNCLEAR)
    return {t: {"rows": n, "agreement": w / n, "repeat_agreement": r / (2 * n)} for t, (n, w, r) in out.items()}


def score(rows_by_id: dict, replies: dict, tasks) -> dict:
    """Per-task metrics. `replies` maps pair_id to a dict holding the four reply strings."""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    from src.metrics_v2 import jss_repeat_delta
    from src.multiplicity import DISCRIMINATION_THRESHOLDS

    out = {}
    for task in tasks:
        para, rep, items = [], [], {}
        unparsed = total = hits = graded = n_rows = 0
        for pid, row in rows_by_id.items():
            if row["task_type"] != task or pid not in replies:
                continue
            n_rows += 1
            a, b, ar, br = labels(task, replies[pid])
            item = row["item_id"]
            para.append({"item_id": item, "decision_a": a, "decision_b": b})
            rep.append({"item_id": item, "decision_a": a, "decision_b": ar})
            rep.append({"item_id": item, "decision_a": b, "decision_b": br})
            unparsed += sum(v == UNCLEAR for v in (a, b, ar, br))
            total += 4
            gold = gold_verdict(row)
            for v in (a, b):
                if gold is not None and v != UNCLEAR:
                    graded += 1
                    hits += v == gold
            if task in PAIRWISE:
                items.setdefault(item, {})[row.get("ab_order")] = (a, b)
        if not n_rows:
            continue
        d = jss_repeat_delta(para, rep, "item")
        follow = pairs = 0
        for v in items.values():
            if "original" in v and "swapped" in v:
                for x, y in zip(v["original"], v["swapped"]):
                    if x in ("A", "B") and y in ("A", "B"):
                        pairs += 1
                        follow += x != y
        accuracy = hits / graded if graded else None
        out[task] = {
            "jss": d["jss"], "ceiling": d["jss_rep"], "delta": d["delta"],
            "ci_low": d["ci_lower"], "ci_high": d["ci_upper"], "n_rows": n_rows,
            "unparseable_rate": unparsed / total,
            "accuracy": accuracy,
            "content_following": follow / pairs if pairs else None,
            "passes_floor": accuracy is not None and accuracy >= DISCRIMINATION_THRESHOLDS[task],
        }
    return out
