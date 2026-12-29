"""Suggest models and shares that nobody has run yet."""

from __future__ import annotations

import http.client
import json
import re
import urllib.request
from pathlib import Path

from . import core
from .apps import make_id
from .validate import load_submission

MODELS = Path(__file__).resolve().parent / "models.json"
PULLS_URL = "https://api.github.com/repos/rohithreddybc/judgeSense/pulls?state=open&per_page=100"


def submissions(root: Path) -> list[dict]:
    out = []
    results = Path(root) / "community" / "results"
    if results.is_dir():
        for folder in sorted(results.iterdir()):
            try:
                out.append(load_submission(folder))
            except (OSError, ValueError):
                continue
    return out


def done_models(root: Path) -> set[str]:
    return {str(s.get("model", "")).lower() for s in submissions(root)
            if s.get("set") != "smoke" and s.get("finished_at")}


def suggest(root: Path = core.REPO_ROOT, models_path: Path = MODELS) -> list[dict]:
    models = json.loads(Path(models_path).read_text(encoding="utf-8"))
    done = done_models(root)
    return sorted((m for m in models if m["model"].lower() not in done),
                  key=lambda m: (m["size_gb"], m["model"]))


def open_titles() -> list[str]:
    """Titles of open pull requests; empty on any network problem."""
    try:
        request = urllib.request.Request(PULLS_URL, headers={"User-Agent": "judgesense-community"})
        with urllib.request.urlopen(request, timeout=8) as r:
            return [str(p["title"]) for p in json.loads(r.read().decode("utf-8"))]
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
        return []


def next_share(judge: dict, github: str = "", root: Path = core.REPO_ROOT, titles=None) -> int:
    """Lowest share of this judge that is neither merged nor in an open pull request.

    `judge` holds any of mode, app, model, model_revision, quantization, thinking.
    An unfinished run by `github` is resumed first. When every share is taken, the
    lowest share this person has not run is returned (a reproduction).
    """
    taken, mine = set(), set()
    for s in submissions(root):
        if s.get("set") != "share" or any(s.get(k) != v for k, v in judge.items()):
            continue
        if str(s.get("github", "")).lower() == github.lower():
            if not s.get("finished_at"):
                return s["share"]
            mine.add(s.get("share"))
        taken.add(s.get("share"))
    slug = re.escape(make_id(judge["model"], "x", "full", None).split("--x--")[0])
    pattern = rf"(?:^|\s){slug}--[a-z0-9]+(?:-[a-z0-9]+)*--s(10|[1-9])(?!\w)"
    for title in open_titles() if titles is None else titles:
        taken.update(int(k) for k in re.findall(pattern, title))
    for pool in (taken, mine):
        for k in range(1, core.SHARES + 1):
            if k not in pool:
                return k
    return 1
