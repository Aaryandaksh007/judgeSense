"""The browser form: a filled-in issue becomes a valid result. No network."""
import json

import pytest

from judgesense_community import apps, batch, core
from scripts import community_intake as intake


def reply(share, arm):
    ids = batch.plan(core.load_rows("share", share), share)[0]
    tasks = {r["pair_id"]: r["task_type"] for r in core.load_rows("share", share)}
    return "\n".join(json.dumps({"id": i, "answer": "YES" if tasks[p] == "factuality" else str(3 + arm % 2)})
                     for i, p in ids.items())


def issue(share="2", model="GPT test", university="Universität | <b>Köln</b> @team", tick="[x]", replies=None,
          login="Some-One"):
    r = replies or [reply(int(share) if int(share) <= 10 else 1, n) for n in range(4)]
    parts = {"share": share, "app": "ChatGPT", "model": model, "r1": r[0], "r2": r[1], "r3": r[2], "r4": r[3],
             "university": university, "company": "_No response_", "found": "Someone invited me",
             "why": "I grade essays | with <LLMs>", "ok": f"- {tick} The replies are exact."}
    body = "\n\n".join(f"### {intake.FIELDS[k]}\n\n" + (f"```text\n{v}\n```" if k in ("r1", "r2", "r3", "r4") else v)
                       for k, v in parts.items())
    return {"number": 5, "body": body, "user": {"login": login, "id": 42, "type": "User"}}


@pytest.fixture
def results(tmp_path, monkeypatch):
    monkeypatch.setattr(intake, "RESULTS", tmp_path / "results")
    return tmp_path / "results"


def test_form_becomes_result(results):
    name, errors = intake.handle(issue())
    assert errors == [] and name == "gpt-test--some-one--s2"
    sub = json.loads((results / name / "submission.json").read_text(encoding="utf-8"))
    assert (sub["github"], sub["mode"], sub["app"], sub["company"]) == ("Some-One", "manual", "ChatGPT", "")
    assert sub["university"] == "Universität | <b>Köln</b> @team"
    assert sub["found_via"] == "invited" and sub["notes"] == "I grade essays with LLMs"
    assert intake.handle(issue())[1]  # a second identical form is refused


@pytest.mark.parametrize("bad", [
    issue(share="11"), issue(tick="[ ]"), issue(replies=["", "", "", ""]), issue(model=""),
    issue(replies=[reply(3, 0)[:300]] * 4), {**issue(), "body": None},
])
def test_bad_forms_are_refused_without_writing(results, bad):
    assert intake.handle(bad)[1]
    assert not results.exists() or not any(results.iterdir())


def test_model_name_cannot_leave_the_results_folder(results):
    name, errors = intake.handle(issue(model="../../../evil"))
    assert "/" not in name and ".." not in name.split("--")[0][:2]
    assert errors or (results / name).resolve().parent == results.resolve()


def test_main_holds_and_publishes(results, monkeypatch):
    said, ran = [], []
    monkeypatch.setattr(intake, "listing", lambda p: [issue()])
    monkeypatch.setattr(intake, "say", lambda n, b: said.append(b))
    monkeypatch.setattr(intake, "gh", lambda *a, **k: ran.append(("gh", *a)))
    monkeypatch.setattr(intake, "git", lambda *a: ran.append(a))
    monkeypatch.setattr(intake, "quiet_hours", lambda: True)
    intake.main()
    assert not ran and not any(results.iterdir()) and "17:00" in said[-1]
    monkeypatch.setattr(intake, "quiet_hours", lambda: False)
    intake.main()
    assert any("--author=Some-One <42+Some-One@users.noreply.github.com>" in a for a in ran[1])
    assert ("push", "origin", "HEAD:main") in ran and "Added" in said[-1]


def test_order_ignores_claimed_start_time(tmp_path):
    from judgesense_community import board
    (tmp_path / "community").mkdir()
    run = lambda i, t: {"sub": {"id": i, "started_at": t}}
    honest = run("honest", "2026-12-29T00:00:00Z")
    assert board._arrival(tmp_path, [honest]) == [honest]
    late = run("late", "2000-01-01T00:00:00Z")
    assert [r["sub"]["id"] for r in board._arrival(tmp_path, [late, honest])] == ["honest", "late"]


@pytest.mark.parametrize("typed,share", [("3", "3"), ("03", "3"), ("Share 3", "3"), ("share-10", "10"), (" 10 ", "10")])
def test_typed_share_numbers(results, typed, share):
    form = issue(share=share)
    form["body"] = form["body"].replace(f"### Share\n\n{share}\n", f"### Share\n\n{typed}\n")
    name, errors = intake.handle(form)
    assert errors == [] and name.endswith(f"--s{share}")


@pytest.mark.parametrize("typed", ["", "0", "11", "1 or 2", "three", "3.5", "-", "1/2"])
def test_unclear_share_numbers_are_refused(results, typed):
    form = issue()
    form["body"] = form["body"].replace("### Share\n\n2\n", f"### Share\n\n{typed}\n")
    assert intake.handle(form)[1]


def test_prompt_page_has_every_share():
    page = (core.REPO_ROOT / "community" / "prompts" / "README.md").read_text(encoding="utf-8")
    for k in range(1, core.SHARES + 1):
        for n in (1, 2):
            assert f"(share-{k:02d}/prompt-{n}.txt)" in page
            assert (core.REPO_ROOT / "community" / "prompts" / f"share-{k:02d}" / f"prompt-{n}.txt").is_file()
        assert f"&share={k})" in page


def test_run_is_found_without_its_label():
    """An assistant that opens the issue by API can't set the label, so the form itself decides."""
    assert intake.is_run(issue())
    code = {"body": "### Before you submit\n\n- [x] Yes\n\n### Answer code\n\ns1w1.01Y", "labels": []}
    assert intake.is_run(code) and not intake.is_run({**code, "pull_request": {}})
    assert intake.is_run({"body": None, "labels": [{"name": "chat-run"}]})
    for body in (None, "What does ### Answer code mean?", "### Answer code\n\ns1w1", "### Before you submit\n\nhi"):
        assert not intake.is_run({"body": body, "labels": []})
