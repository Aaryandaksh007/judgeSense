"""Open a pull request with a finished run, using the gh CLI."""

from __future__ import annotations

import base64
import json
import re
import subprocess
from pathlib import Path

from . import core
from .board import escape
from .validate import load_replies, load_submission, validate_dir

OWNER = "rohithreddybc"
REPO = f"{OWNER}/judgeSense"
UPLOAD_URL = f"https://github.com/{REPO}/upload/main/community/results"
EMAIL_NOTE = ("To have \"email confirmed\" shown next to your affiliation, email rohithreddybc@gmail.com from your "
              "university or company address with your GitHub name.")
AGREEMENT = ("I have the right to submit this run, and it can be published under CC BY 4.0. I agree that my GitHub "
             "name and any affiliation I entered are shown publicly. To be removed from the current pages, I can "
             "open an issue or email rohithreddybc@gmail.com. Git history and copies may remain.")
HELP = ("The GitHub CLI is needed. Install it from https://cli.github.com and run `gh auth login`.\n"
        f"Or upload your run folder in the browser: {UPLOAD_URL}")


class SubmitError(RuntimeError):
    pass


def gh_runner(args: list[str], stdin: str | None = None) -> tuple[int, str, str]:
    p = subprocess.run(args, input=stdin, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=300)
    return p.returncode, p.stdout, p.stderr


def summary(path) -> str:
    """Plain-Python agreement table (no numpy needed)."""
    sub = load_submission(path)
    rows = core.load_rows(sub["set"], sub["share"])
    stats = core.agreement(rows, {r["pair_id"]: r for r in load_replies(path)})
    lines = [f"{'task':<11} {'rows':>5} {'agreement':>10} {'repeat agreement':>17}"]
    lines += [f"{t:<11} {s['rows']:>5} {s['agreement']:>10.1%} {s['repeat_agreement']:>17.1%}"
              for t, s in stats.items()]
    return "\n".join(lines)


def body(sub: dict) -> str:
    judge = sub["model"] + (f" via {sub['app']}" if sub["app"] else " (local)")
    fields = (("Judge", judge), ("Share", sub["share"] if sub["set"] == "share" else "full set"),
              ("Person", sub["github"]), ("University", sub["university"] or "not given"),
              ("Company", sub["company"] or "not given"), ("AI help used", sub["ai_assistance"]))
    return "\n".join(f"- {k}: {escape(v)}" for k, v in fields) + f"\n\n{AGREEMENT}"


def submit(path, yes: bool = False, runner=gh_runner, ask=input, out=print) -> str | None:
    path = Path(path).resolve()
    errors = validate_dir(path, existing_root=path.parent)
    if errors:
        raise SubmitError("This run cannot be submitted:\n- " + "\n- ".join(errors))
    sub = load_submission(path)
    out(summary(path))
    out(f"By submitting you confirm: {AGREEMENT}")
    if not yes and ask(f"Open a public pull request with {sub['id']}? [y/N] ").strip().lower() != "y":
        out("Nothing was sent.")
        return None

    def gh(*args, stdin=None, check=True):
        try:
            code, stdout, stderr = runner(["gh", *args], stdin)
        except FileNotFoundError:
            raise SubmitError(HELP) from None
        if check and code != 0:
            raise SubmitError(f"`gh {' '.join(args[:3])}` failed: {stderr.strip()[:500]}")
        return code, stdout.strip(), stderr

    if gh("auth", "status", check=False)[0] != 0:
        raise SubmitError(HELP)
    me = gh("api", "user", "--jq", ".login")[1]
    if me.lower() != sub["github"].lower():
        raise SubmitError(f"gh is logged in as {me} but this run belongs to {sub['github']}")
    target = REPO
    if me.lower() != OWNER.lower():
        gh("repo", "fork", REPO, "--clone=false")
        target = f"{me}/judgeSense"
        gh("repo", "sync", target)
    branch = f"community/{sub['id']}"
    sha = gh("api", f"repos/{target}/git/ref/heads/main", "--jq", ".object.sha")[1]
    code, _, err = gh("api", "-X", "POST", f"repos/{target}/git/refs", "--input", "-",
                      stdin=json.dumps({"ref": f"refs/heads/{branch}", "sha": sha}), check=False)
    if code != 0 and "already exists" not in err:
        raise SubmitError(f"could not create the branch: {err.strip()[:500]}")
    for name in ("submission.json", "replies.jsonl"):
        api = f"repos/{target}/contents/community/results/{sub['id']}/{name}"
        data = (path / name).read_bytes().replace(b"\r\n", b"\n")
        content = {"message": f"Add community run {sub['id']}: {name}", "branch": branch,
                   "content": base64.b64encode(data).decode("ascii")}
        code, old, _ = gh("api", f"{api}?ref={branch}", "--jq", ".sha", check=False)
        if code == 0 and old:
            content["sha"] = old
        gh("api", "-X", "PUT", api, "--input", "-", stdin=json.dumps(content))
    code, url, err = gh("pr", "create", "--repo", REPO, "--head", f"{me}:{branch}",
                        "--title", f"Community run: {sub['id']}", "--body", body(sub), check=False)
    if code != 0:
        found = re.search(r"https://github\.com/\S+/pull/\d+", err)
        if "already exists" not in err or not found:
            raise SubmitError(f"could not open the pull request: {err.strip()[:500]}")
        url = found.group(0)  # a corrected run updates the open pull request
    out(url)
    out(EMAIL_NOTE)
    return url
