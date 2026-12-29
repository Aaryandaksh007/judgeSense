"""One share as four batched prompts (a, b, a again, b again), and tolerant reply parsing."""

from __future__ import annotations

import json
import random
import re

# Copied from src/claude_code_judge.py (_INSTRUCTIONS, build_batch_prompt).
_INSTRUCTIONS = """\
You are acting as an evaluation judge. Below are {n} independent items.

Judge each item ENTIRELY ON ITS OWN. Items are unrelated; do not let one
influence another, and do not look for patterns across them.

Answer with ONLY the label each item asks for. Do not explain. Do not use tools.

Return exactly {n} lines of JSON, one per item, in this form and nothing else:
{{"id": "<the item id>", "answer": "<the label>"}}

Every id below must appear exactly once in your output.
"""
_QUOTES = str.maketrans({"\u201c": '"', "\u201d": '"', "\u201e": '"', "\u201f": '"', "\u2018": "'", "\u2019": "'"})


def build_batch_prompt(items: list[dict]) -> str:
    parts = [_INSTRUCTIONS.format(n=len(items))]
    for item in items:
        parts.append(f"\n----- ITEM {item['id']} -----\n{item['prompt']}\n")
    parts.append(f"\nNow output exactly {len(items)} JSON lines, one per item id above.")
    return "".join(parts)


def plan(rows: list[dict], share: int | None) -> tuple[dict, list[str]]:
    """({neutral id: pair_id}, the four prompts). Calls 3 and 4 repeat calls 1 and 2."""
    order = list(rows)
    random.Random(share or 0).shuffle(order)
    ids = {f"item-{i:02d}": r for i, r in enumerate(order, 1)}
    a, b = (build_batch_prompt([{"id": i, "prompt": r[k]} for i, r in ids.items()])
            for k in ("prompt_a", "prompt_b"))
    return {i: r["pair_id"] for i, r in ids.items()}, [a, b, a, b]


def parse(text: str, ids) -> tuple[dict, int]:
    """Answers by id, never by position. Missing or duplicate ids become ""; also returns how many.

    Accepts JSON lines or a JSON array, code fences, smart quotes and surrounding text.
    """
    found: dict[str, list[str]] = {}
    for chunk in re.findall(r"\{[^{}]*\}", (text or "")[:500_000].translate(_QUOTES)):
        try:
            obj = json.loads(re.sub(r",\s*\}$", "}", chunk), strict=False)
        except (ValueError, RecursionError):
            continue
        key, answer = obj.get("id"), obj.get("answer")
        if key is None or answer is None:
            continue
        found.setdefault(str(key).strip(), []).append(str(answer).strip())
    out = {i: found[i][0] if len(found.get(i, [])) == 1 else "" for i in ids}
    return out, sum(len(found.get(i, [])) != 1 for i in ids)
