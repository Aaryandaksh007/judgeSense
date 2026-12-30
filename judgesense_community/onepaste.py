"""One-paste answer sets: a chat app judges one wording of one share and returns a filled-in link.

A share needs four replies (each wording twice, in separate chats). Here every chat, often from
a different person, supplies one of the four, and complete shares are pooled per app and model.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import unquote_plus

from . import batch, core

REPO_URL = "https://github.com/rohithreddybc/judgeSense"
RAW_URL = "https://raw.githubusercontent.com/rohithreddybc/judgeSense/main"
START, END = "<!-- ask:start -->", "<!-- ask:end -->"
Q_START, Q_END = "<!-- questions:start -->", "<!-- questions:end -->"
PER_CELL = 2     # each wording is needed twice, from separate chats
FOCUS = 4        # shares filled first, because a score needs four
LISTED = 8
ID_RE = re.compile(r"[a-z0-9][a-z0-9._-]{0,80}--[a-z0-9](?:[a-z0-9-]{0,38})--s(?:[1-9]|10)w[12]--\d{1,9}")
KEYS = {"schema_version", "id", "issue", "github", "app", "model", "share", "wording", "answers",
        "university", "company", "data_sha256"}


def items(share: int) -> dict[str, dict]:
    """{"01": row} in the same order as the share's prompts."""
    rows = {r["pair_id"]: r for r in core.load_rows("share", share)}
    return {i.removeprefix("item-"): rows[p] for i, p in batch.plan(list(rows.values()), share)[0].items()}


def ask_text(share: int, wording: int) -> str:
    rows = items(share)
    key = "prompt_a" if wording == 1 else "prompt_b"
    blank = ".".join(f"{n}_" for n in rows)
    parts = [f"""You are acting as an evaluation judge. Below are {len(rows)} independent items.

Judge each item ENTIRELY ON ITS OWN. Items are unrelated; do not let one
influence another, and do not look for patterns across them.

Use your own judgment. Do not search the web and do not explain your answers.
"""]
    parts += [f"\n----- ITEM {n} -----\n{r[key]}\n" for n, r in rows.items()]
    parts.append(f"""
----- WHAT TO REPLY -----
Judge all {len(rows)} items first. Then reply with the three things below, and nothing else.

1. One clickable link. It is this address with every blank filled in:
{REPO_URL}/issues/new?template=one-paste.yml&app=APP&model=MODEL&code=s{share}w{wording}.{blank}

- Replace APP with the name of the chat app and MODEL with your exact model name. Write + for a space.
- After each item number, replace _ with Y for YES, N for NO, or a hyphen and the score, such as 07-4.
- Keep all {len(rows)} numbers in order. If you could not read all {len(rows)} items, say so and give no link.

2. This sentence: Open the link, tick the box and press Create. You need a free GitHub account.
3. This sentence, followed by the same full address as plain text in a code block: If the link doesn't open a GitHub form, copy this into your browser's address bar.

If you can't write such a long link, reply with only the last part instead, from s{share}w{wording} to item {list(rows)[-1]}, and this sentence: Copy this into the "Answer code" box at {REPO_URL}/issues/new?template=one-paste.yml
""")
    return "".join(parts)


def write_asks(root) -> None:
    folder = Path(root) / "community" / "ask"
    folder.mkdir(parents=True, exist_ok=True)
    for share in range(1, core.SHARES + 1):
        for wording in (1, 2):
            (folder / f"s{share}w{wording}.txt").write_bytes(ask_text(share, wording).encode("utf-8"))


def parse_code(text: str) -> tuple[int, int, dict[str, str]]:
    """(share, wording, {"01": "YES"}). Raises ValueError unless every item has the right kind of answer."""
    text = unquote_plus((text or "")[:4000]).replace("*", "").replace("`", "")
    found = re.search(r"\bcode=([^&)\]>\"]+)", text)  # the whole link, or the whole reply, was pasted
    code = found[1] if found else text
    whole = re.search(r"(?<![a-z0-9])s0?(?:[1-9]|10)w[12]\W.*?(?<!\d)50[-:=]?(?:YES|NO|[YN1-5])(?![a-z0-9])"
                      r"(?![\W_]*\d\d[-:=]?(?:YES|NO|[YN1-5])(?![a-z0-9]))", code,
                      re.IGNORECASE | re.DOTALL)  # drops words before and after the code
    tokens = [t for t in re.split(r"[.,;_|\s]+", (whole[0] if whole else code)[:2000].strip()) if t]
    head = re.fullmatch(r"s0?([1-9]|10)w([12]):?", tokens[0], re.IGNORECASE) if tokens else None
    if not head:
        raise ValueError("The answer code should start like s3w1. Ask the chat for the link again.")
    share, wording = int(head[1]), int(head[2])
    rows, out = items(share), {}
    for token in tokens[1:]:
        m = re.fullmatch(r"(\d\d)[-:=]?([YN]|YES|NO|[1-5])", token, re.IGNORECASE)
        if not m or m[1] not in rows:
            raise ValueError(f"The answer code has a part that can't be read: {token[:12]}")
        if m[1] in out:
            raise ValueError(f"Item {m[1]} is answered twice.")
        value = {"Y": "YES", "N": "NO"}.get(m[2].upper(), m[2].upper())
        if (rows[m[1]]["task_type"] == "factuality") != (value in ("YES", "NO")):
            raise ValueError(f"Item {m[1]} has the wrong kind of answer, so the chat may not have read the page. "
                             "Try again in a new chat.")
        out[m[1]] = value
    missing = [n for n in rows if n not in out]
    if missing:
        raise ValueError(f"{len(missing)} of {len(rows)} answers are missing. Try again in a new chat.")
    return share, wording, out


def load_sets(root) -> list[dict]:
    """Every valid stored answer set, oldest first. Files that don't check out are skipped."""
    out = []
    for path in (Path(root) / "community" / "answers").glob("*.json"):
        try:
            s = json.loads(path.read_text(encoding="utf-8"))
            code = f"s{s['share']}w{s['wording']}." + ".".join(f"{n}{v}" for n, v in s["answers"].items())
            ok = (set(s) == KEYS and s["id"] == path.stem and ID_RE.fullmatch(path.stem) and type(s["issue"]) is int
                  and all(isinstance(s[k], str) for k in ("github", "app", "model", "university", "company"))
                  and path.stem.endswith(f"--{s['github'].lower()}--s{s['share']}w{s['wording']}--{s['issue']}")
                  and parse_code(code) == (s["share"], s["wording"], s["answers"])
                  and s["data_sha256"] == core.data_digests("share"))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
        if ok:
            out.append(s)
    return sorted(out, key=lambda s: s["issue"])


def same(name: str) -> str:
    """"Claude Haiku 5.5" and "claude-haiku-5-5" are one model."""
    return re.sub(r"[\W_]+", "-", name.casefold()).strip("-")


def pool(sets: list[dict], min_shares: int) -> list[dict]:
    """One row per app and model. The first two sets of each wording of a share are used."""
    groups: dict[tuple, list] = {}
    for s in sets:
        groups.setdefault((same(s["app"]), same(s["model"])), []).append(s)
    out = []
    for _, group in sorted(groups.items()):
        cells: dict[tuple, list] = {}
        for s in group:
            cells.setdefault((s["share"], s["wording"]), []).append(s["answers"])
        rows, replies, done = {}, {}, []
        for share in range(1, core.SHARES + 1):
            a, b = cells.get((share, 1), []), cells.get((share, 2), [])
            if len(a) < PER_CELL or len(b) < PER_CELL:
                continue
            done.append(share)
            for n, row in items(share).items():
                rows[row["pair_id"]] = row
                replies[row["pair_id"]] = dict(zip(core.REPLY_KEYS, (a[0][n], b[0][n], a[1][n], b[1][n])))
        useful = sum(min(len(v), PER_CELL) for v in cells.values())
        out.append({"app": group[0]["app"], "model": group[0]["model"], "sets": len(group), "useful": useful,
                    "shares": done, "people": sorted({s["github"] for s in group}, key=str.lower),
                    "scores": core.score(rows, replies, core.SHARE_TASKS) if len(done) >= min_shares else None})
    return out


def needed(sets: list[dict]) -> list[tuple[int, int]]:
    """(share, wording) of the question files most in need of an answer set, neediest first."""
    count = {(s, w): 0 for s in range(1, core.SHARES + 1) for w in (1, 2)}
    for s in sets:
        count[s["share"], s["wording"]] += 1
    first = [c for c in count if c[0] <= FOCUS and count[c] < PER_CELL]
    return sorted(first or count, key=lambda c: (count[c], c))[:LISTED]


def links(sets: list[dict]) -> str:
    return "\n".join(f"- {RAW_URL}/community/ask/s{s}w{w}.txt" for s, w in sorted(needed(sets)))


def questions(sets: list[dict]) -> str:
    """The neediest question file, for AIs that can open one page but not a second link."""
    return "```text\n" + ask_text(*needed(sets)[0]) + "```"


def refresh(text: str, new: str, start: str = START, end: str = END) -> str:
    if text.count(start) != 1 or text.count(end) != 1 or text.index(start) > text.index(end):
        return text
    return text[:text.index(start) + len(start)] + "\n" + new + "\n" + text[text.index(end):]
