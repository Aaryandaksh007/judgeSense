"""The merge table counts outside contributions only. No network."""
from scripts import community_merges as m


def pull(number, login, title, merged_at="2026-12-29T10:00:00Z", kind="User"):
    return {"number": number, "title": title, "merged_at": merged_at, "user": {"login": login, "type": kind}}


def form(number, login, reason="completed"):
    return {"number": number, "closed_at": "2026-12-30T10:00:00Z", "state_reason": reason,
            "user": {"login": login, "type": "User"}}


def test_counts_outside_merges_only():
    rows = m.merged(
        [pull(3, "bob", "fix | <b>x</b>"), pull(2, "Amy", "Community run: x--amy--s1"), pull(4, m.OWNER, "mine"),
         pull(5, "bob", "closed, not merged", None), pull(6, "bot", "bump", kind="Bot")],
        [form(7, "amy"), form(8, "cat", "not_planned"), form(9, m.OWNER)])
    assert [r["number"] for r in rows] == [2, 3, 7]
    page = m.render(rows)
    assert "| 3 | 2 | 2 | 1 | 30 people |" in page
    assert "<b>" not in page


def test_empty_page_renders():
    assert "| 0 | 0 | 0 | 0 |" in m.render([])
