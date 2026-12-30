"""One-paste answer sets: the question files, the answer code, the form and the pooling. No network."""
import json
import re
from urllib.parse import parse_qs, urlparse

import pytest

from judgesense_community import board, core, onepaste
from scripts import community_ci, community_intake as intake

# The exact link ChatGPT gave on 29 Dec 2026 for wording 1 of share 7, with only the code prefix changed.
CHATGPT = ("01N.02-4.03N.04-5.05N.06-4.07N.08N.09-4.10-2.11-2.12-5.13-1.14N.15Y.16-5.17N.18Y.19Y.20-5.21-4.22N.23-2."
           "24N.25-5.26N.27-5.28Y.29-4.30Y.31-4.32N.33-4.34-4.35-5.36Y.37N.38Y.39-2.40-4.41-5.42N.43N.44-4.45N.46N."
           "47-5.48-5.49N.50N")


def code(share, wording, flip=0):
    out = []
    for n, r in onepaste.items(share).items():
        fact = r["task_type"] == "factuality"
        out.append(n + (("N" if flip else "Y") if fact else f"-{4 + flip}"))
    return f"s{share}w{wording}." + ".".join(out)


def issue(text, number=5, login="Some-One", tick="[x]", app="ChatGPT", model="GPT-6", university="A | <b>U</b>"):
    parts = {"ok": f"- {tick} The answers are what the AI gave.", "university": university, "company": "_No response_",
             "app": app, "model": model, "code": text}
    return {"number": number, "user": {"login": login, "id": 42, "type": "User"},
            "body": "\n\n".join(f"### {intake.FIELDS[k]}\n\n{v}" for k, v in parts.items())}


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setattr(intake, "RESULTS", tmp_path / "community" / "results")
    monkeypatch.setattr(intake, "SETS", tmp_path / "community" / "answers")
    return tmp_path


def test_real_chatgpt_answer_is_read():
    share, wording, answers = onepaste.parse_code("s7w1." + CHATGPT)
    assert (share, wording, len(answers), answers["01"], answers["02"]) == (7, 1, 50, "NO", "4")


def test_other_separators_and_names_are_accepted():
    plain = onepaste.parse_code("s7w1." + CHATGPT)
    for sep in ("_", " ", ",", "\n"):  # Claude Sonnet answered with underscores
        assert onepaste.parse_code("s7w1." + CHATGPT.replace(".", sep)) == plain
    assert onepaste.same("Claude Haiku 5.5") == onepaste.same("claude-haiku-5-5") != onepaste.same("Claude Haiku 5")


def test_whole_link_or_reply_is_accepted():
    plain = onepaste.parse_code("s7w1." + CHATGPT)
    link = f"{onepaste.REPO_URL}/issues/new?template=one-paste.yml&app=X&model=Y+1&code=s7w1.{CHATGPT}"
    for text in (link, f"[Open]({link})\n\nOpen the link, tick the box and press Create.", link.replace(".", "%2E"),
                 f"Here it is: s7w1.{CHATGPT}\nCopy this into the \"Answer code\" box at {onepaste.REPO_URL}",
                 f"`s7w1.{CHATGPT}`", f"**s7w1.{CHATGPT}**"):
        assert onepaste.parse_code(text) == plain


@pytest.mark.parametrize("bad", [
    "", "hello", CHATGPT, "s11w1." + CHATGPT, "s7w3." + CHATGPT, "s7w1." + CHATGPT[:-4], "s7w1." + CHATGPT + ".50N",
    "s7w1." + CHATGPT.replace("02-4", "02Y"), "s7w1." + CHATGPT.replace("01N", "01-3"),
    "s7w1." + CHATGPT.replace("02-4", "02-9"), "s7w1." + CHATGPT.replace("01N", "01_"), "s7w1." + CHATGPT + ".51N",
])
def test_unclear_codes_are_refused(bad):
    with pytest.raises(ValueError):
        onepaste.parse_code(bad)


def test_question_files_match_the_data_and_the_form():
    form = (core.REPO_ROOT / ".github/ISSUE_TEMPLATE/one-paste.yml").read_text(encoding="utf-8")
    for share in range(1, core.SHARES + 1):
        for wording in (1, 2):
            text = (core.REPO_ROOT / "community" / "ask" / f"s{share}w{wording}.txt").read_text(encoding="utf-8")
            assert text == onepaste.ask_text(share, wording)
            url = re.search(r"^https://\S+$", text, re.M)[0]
            query = parse_qs(urlparse(url).query)
            assert query["template"] == ["one-paste.yml"] and all(f"id: {k}" in form for k in ("app", "model", "code"))
            filled = re.sub(r"(\d\d)_", lambda m: m[1] + (
                "Y" if onepaste.items(share)[m[1]]["task_type"] == "factuality" else "-3"), query["code"][0])
            assert onepaste.parse_code(filled)[:2] == (share, wording) and len(url) < 2000


def test_form_is_stored_and_shown(root):
    name, errors = intake.handle(issue(code(3, 1)))
    assert errors == [] and name == "gpt-6--some-one--s3w1--5" and intake.stored(name).is_file()
    sets = onepaste.load_sets(root)
    assert len(sets) == 1 and sets[0]["university"] == "A | <b>U</b>"
    board.build(root, data_root=core.REPO_ROOT)
    page = (root / "community" / "LEADERBOARD.md").read_text(encoding="utf-8")
    assert "| GPT-6 | ChatGPT | not yet | not yet | 1 | 15 or more |" in page and "<b>U" not in page
    assert "Some-One" in (root / "community" / "CONTRIBUTORS.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("bad", [
    issue(code(3, 1), tick="[ ]"), issue("s3w1.01Y"), issue(code(3, 1), model="MODEL"), issue(code(3, 1), app="_No response_"),
])
def test_bad_forms_write_nothing(root, bad):
    assert intake.handle(bad)[1] and not onepaste.load_sets(root)


def test_model_name_stays_in_the_folder(root):
    name, errors = intake.handle(issue(code(3, 1), model="../../x"))
    assert errors or intake.stored(name).resolve().parent == (root / "community" / "answers").resolve()


def test_one_person_cannot_fill_the_table(root):
    assert not intake.handle(issue(code(3, 1), 1))[1] and not intake.handle(issue(code(3, 1), 2))[1]
    assert "twice" in intake.handle(issue(code(3, 1), 3))[1][0]
    for n in range(4, 12):
        assert not intake.handle(issue(code(n - 1, 2), n))[1]
    assert "limit" in intake.handle(issue(code(1, 1), 99))[1][0]


def test_edited_files_are_ignored(root):
    name = intake.handle(issue(code(3, 1)))[0]
    path = intake.stored(name)
    data = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**data, "github": "someone-else"}), encoding="utf-8")
    assert onepaste.load_sets(root) == []


def test_four_shares_give_a_score(root):
    n = 0
    for share in range(1, 5):
        for wording in (1, 2):
            for _ in range(2):
                n += 1
                assert not intake.handle(issue(code(share, wording, flip=wording - 1), n, f"user{n}", model=(
                    "GPT-6" if n % 2 else "gpt-6")))[1]
    row, = onepaste.pool(onepaste.load_sets(root), board.MIN_SHARES)
    assert row["shares"] == [1, 2, 3, 4] and row["useful"] == 16 and len(row["people"]) == 16
    # same answers on repeats, opposite answers on the other wording
    assert row["scores"]["factuality"]["delta"] == pytest.approx(-1) == row["scores"]["coherence"]["delta"]


def test_links_favour_what_is_missing(root):
    assert onepaste.links([]).count("\n") == 7 and "s4w2.txt" in onepaste.links([])
    done = [{"share": 1, "wording": 1}] * 2
    assert "s1w1.txt" not in onepaste.links(done) and onepaste.links(done).count("\n") == 6
    full = [{"share": s, "wording": w} for s in range(1, 5) for w in (1, 2)] * 2
    assert "s5w1.txt" in onepaste.links(full)


def test_ai_pages_are_protected_and_marked():
    for name in ("START.md", "CONTRIBUTE_WITH_AI.md"):
        text = (core.REPO_ROOT / name).read_text(encoding="utf-8")
        assert text.count(onepaste.START) == 1 and "/community/ask/s1w1.txt" in text
    page = (core.REPO_ROOT / "START.md").read_text(encoding="utf-8")  # Gemini opens this page but no second link
    inside = page[page.index(onepaste.Q_START):page.index(onepaste.Q_END)]
    assert any(onepaste.ask_text(s, w) in inside for s in range(1, core.SHARES + 1) for w in (1, 2))
    assert "START.md" in community_ci.PROTECTED and "community/ask/" in community_ci.PROTECTED


def test_phone_page_has_the_same_line_as_the_readme():
    page = (core.REPO_ROOT / "site" / "index.html").read_text(encoding="utf-8")
    line = "Add one JudgeSense run for me. Follow this page: https://github.com/rohithreddybc/judgeSense/blob/main/START.md"
    assert f'id="line">{line}</code>' in page and line in (core.REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "site/" in community_ci.PROTECTED
