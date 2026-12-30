"""Turns "Chat run" issues into community results.

    python scripts/community_intake.py            handle every open run issue

The issue text is untrusted. It is read through the API, parsed as data and
checked by the same validator as a pull request. The result is committed with the
person who opened the issue as author, so GitHub credits them.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.community_ci import (LEADERBOARD, REPO, clean, gh, listing,  # noqa: E402
                                  quiet_hours, say)

LABEL = "chat-run"
MAX_RUNS_PER_PERSON = 10
FOUND = {"I know someone who works on it": "knows_maintainer", "Someone invited me": "invited",
         "I found it myself": "found_it"}
RESULTS = ROOT / "community" / "results"
SETS = ROOT / "community" / "answers"
FIELDS = {
    "share": "Share", "app": "Chat app", "model": "Model name shown in the app",
    "code": "Answer code", "r1": "Prompt 1, first reply", "r2": "Prompt 2, first reply",
    "r3": "Prompt 1, second reply (new chat)", "r4": "Prompt 2, second reply (new chat)",
    "university": "University", "company": "Company",
    "found": "How did you come to this project?", "why": "What made you want to run this?", "ok": "Before you submit",
}


def parse_form(body: str) -> dict[str, str]:
    """Split a rendered issue form into its fields. Unknown text is ignored."""
    body = (body or "").replace("\r\n", "\n")
    names = {v: k for k, v in FIELDS.items()}
    out = {k: "" for k in FIELDS}
    current, seen = None, set()
    for line in body.split("\n"):
        key = names.get(line[4:].strip()) if line.startswith("### ") else None
        if key and key not in seen:
            current = key
            seen.add(key)
            continue
        if current:
            out[current] += line + "\n"
    for k, v in out.items():
        v = v.strip()
        out[k] = "" if v == "_No response_" else v
    return out


def is_run(issue: dict) -> bool:
    """A filled-in run form. GitHub drops the label when an outsider's assistant opens the issue by API."""
    if "pull_request" in issue:
        return False
    if any(label["name"] == LABEL for label in issue.get("labels", [])):
        return True
    heads = {line[4:].strip() for line in (issue.get("body") or "").splitlines() if line.startswith("### ")}
    return FIELDS["ok"] in heads and bool(heads & {FIELDS["code"], FIELDS["r1"]})


def one_line(text: str, limit: int) -> str:
    text = "".join(c if c.isprintable() else " " for c in text)
    return re.sub(r"\s+", " ", text).strip()[:limit]


# the model and app fields allow only plain characters, so drop anything else
def plain(text: str, limit: int) -> str:
    return one_line(re.sub(r"[^\w .,&()'/+:\-]", " ", text), limit)


def handle_set(issue: dict, form: dict[str, str]) -> tuple[str | None, list[str]]:
    """One-paste form: one answer set from one chat. Writes community/answers/<id>.json only when valid."""
    from judgesense_community import core, onepaste
    from judgesense_community.apps import make_id
    login, number = issue["user"]["login"], int(issue["number"])
    try:
        share, wording, answers = onepaste.parse_code(form["code"])
    except ValueError as exc:
        return None, [str(exc)]
    app, model = plain(form["app"], 40), plain(form["model"], 60)
    if not app or not model or {app, model} & {"APP", "MODEL"}:
        return None, ["Please fill in the chat app and the model name it shows."]
    mine = [s for s in onepaste.load_sets(SETS.parent.parent) if s["github"].lower() == login.lower()]
    if len(mine) >= MAX_RUNS_PER_PERSON:
        return None, [f"You already have {MAX_RUNS_PER_PERSON} answer sets, which is the limit for one person."]
    same = [s for s in mine if (s["share"], s["wording"], onepaste.same(s["app"]), onepaste.same(s["model"]))
            == (share, wording, onepaste.same(app), onepaste.same(model))]
    if len(same) >= onepaste.PER_CELL:
        return None, ["You have already sent this part twice with this model. Paste the line into a new chat to "
                      "get another part."]
    name = f"{make_id(model, login, 'share', share)}w{wording}--{number}"
    if not onepaste.ID_RE.fullmatch(name):
        return None, ["The model name could not be read."]
    SETS.mkdir(parents=True, exist_ok=True)
    (SETS / f"{name}.json").write_bytes((json.dumps({
        "schema_version": 1, "id": name, "issue": number, "github": login, "app": app, "model": model,
        "share": share, "wording": wording, "answers": answers, "university": one_line(form["university"], 150),
        "company": one_line(form["company"], 150), "data_sha256": core.data_digests("share"),
    }, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    return name, []


def stored(name: str) -> Path:
    return SETS / f"{name}.json" if (SETS / f"{name}.json").exists() else RESULTS / name


def handle(issue: dict) -> tuple[str | None, list[str]]:
    """Return (result id, errors). Writes into community/results only when valid."""
    from judgesense_community.apps import build_submission
    from judgesense_community.validate import validate_dir
    login = issue["user"]["login"]
    form = parse_form(issue.get("body") or "")
    if form["code"]:
        if "[x]" not in form["ok"].lower() or "[ ]" in form["ok"]:
            return None, ["Please tick the box under \"Before you submit\"."]
        return handle_set(issue, form)
    # typed or filled in from the link, so "03" and "Share 3" are fine
    share = re.fullmatch(r"(?:share)?[\s#-]*0?([1-9]|10)", form["share"].strip(), re.IGNORECASE)
    if not share:
        return None, ["Please give the share as one number from 1 to 10."]
    if "[x]" not in form["ok"].lower() or "[ ]" in form["ok"]:
        return None, ["Please tick the box under \"Before you submit\"."]
    if sum(1 for p in RESULTS.glob("*--*--*") if p.name.rsplit("--", 2)[1] == login.lower()) >= MAX_RUNS_PER_PERSON:
        return None, [f"You already have {MAX_RUNS_PER_PERSON} runs, which is the limit for one person."]
    with tempfile.TemporaryDirectory() as tmp:
        try:
            folder = build_submission(
                Path(tmp), mode="manual", app=plain(form["app"], 40), model=plain(form["model"], 60),
                share=int(share[1]), github=login,
                university=one_line(form["university"], 150), company=one_line(form["company"], 150),
                found_via=FOUND.get(form["found"], "not_said"), notes=one_line(form["why"], 300),
                replies=[form["r1"], form["r2"], form["r3"], form["r4"]])
        except ValueError as exc:
            return None, [str(exc)]
        except Exception as exc:  # fail closed on anything unexpected
            return None, [f"The form could not be read ({type(exc).__name__})."]
        if (RESULTS / folder.name).exists():
            return folder.name, ["You have already added this share with this model."]
        errors = validate_dir(folder, author=login, existing_root=RESULTS)
        if not errors:
            RESULTS.mkdir(parents=True, exist_ok=True)
            shutil.copytree(folder, RESULTS / folder.name)
        return folder.name, errors


def git(*args: str) -> None:
    subprocess.run(["git", *args], cwd=ROOT, check=True)


def main() -> int:
    issues = [i for i in listing(f"repos/{REPO}/issues?state=open&direction=asc") if is_run(i)]
    done: list[tuple[int, str]] = []
    for issue in issues:
        number, user = issue["number"], issue["user"]
        if user["type"] != "User":
            continue
        name, errors = handle(issue)
        if errors:
            listed = "\n".join(f"- {clean(e)}" for e in errors[:10])
            say(number, f"Thanks for running this. Something needs fixing:\n\n{listed}\n\nEdit the "
                            "issue above and it will be checked again. If it's unclear, reply here.")
            continue
        if quiet_hours():
            path = stored(name)
            path.unlink() if path.is_file() else shutil.rmtree(path)
            say(number, "All checks passed. Thank you! New runs are added after 17:00 New York time "
                            "on weekdays, so yours will appear on the leaderboard then.")
            continue
        git("add", f"community/{stored(name).parent.name}/{stored(name).name}")
        git("-c", "user.name=github-actions[bot]",
            "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
            "commit", "-m", f"Community run: {name} (#{number})",
            f"--author={user['login']} <{user['id']}+{user['login']}@users.noreply.github.com>")
        done.append((number, name))
    if done and quiet_hours():
        print("quiet hours began, so nothing is pushed and the next run starts again")
        return 0
    if done:
        git("push", "origin", "HEAD:main")
    for number, name in done:
        say(number, f"Added. Thank you, your run is going on the [leaderboard]({LEADERBOARD}) and your "
                        f"name in [CONTRIBUTORS.md](https://github.com/{REPO}/blob/main/community/CONTRIBUTORS.md)."
                        "\n\nEach model needs several people before its score can be shown. If you know someone who "
                        "would enjoy this, they can paste this into any AI:\n\n"
                        f"> Add one JudgeSense run for me. Follow this page: https://github.com/{REPO}/blob/main/START.md")
        try:
            gh("api", "-X", "PATCH", f"repos/{REPO}/issues/{number}", "-f", "state=closed",
               "-f", "state_reason=completed")
        except RuntimeError as exc:
            print(f"#{number}: could not close: {exc}")
        print(f"#{number}: added {name}")
    print(f"{len(issues)} open, {len(done)} added")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
