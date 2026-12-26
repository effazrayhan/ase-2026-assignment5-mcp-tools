"""Checks for scenario card 1501: exam_office, bangla_only, 400 tokens, every call audited."""
import json

import pytest

from test_starter_rules import call, ids


@pytest.fixture(autouse=True)
def audit_log(tmp_path, monkeypatch):
    path = tmp_path / "audit.jsonl"
    monkeypatch.setenv("AUDIT_LOG", str(path))
    return path


def size(result):
    assert result.structured_content is None
    return sum(len(c.text) for c in result.content)


def test_faculty_reads_faculty_notices():
    assert "IIT-2026-140" in ids(call("get_notice", {"notice_id": "IIT-2026-140"}, role="faculty"))


@pytest.mark.parametrize("role", ["student", "admin", ""])
def test_others_cannot_read_faculty_notices(role):
    r = call("get_notice", {"notice_id": "IIT-2026-140"}, role=role)
    assert r.is_error
    assert "question paper" not in ids(r)


def test_role_argument_is_ignored():
    r = call("search_notices", {"query": "question paper submission", "user_role": "faculty"})
    assert "IIT-2026-140" not in ids(r)


@pytest.mark.parametrize("tool", ["notices", "publish_notice", "delete_notice", "get_all_notices"])
def test_no_write_or_dump_tools(tool):
    assert call(tool, {"action": "delete", "text": "IIT-2026-201"}, role="faculty").is_error


@pytest.mark.parametrize("n", [1, 5, 20])
def test_result_fits_budget(n):
    r = call("search_notices", {"query": "পরীক্ষা exam", "max_results": n}, role="faculty")
    assert not r.is_error
    assert 0 < size(r) <= 1600
    for c in r.content:
        item = json.loads(c.text)
        assert item["id"] and item["source"]


@pytest.mark.parametrize("query", [
    "oscilloscope return date",
    "অসিলোস্কোপ কবে ফেরত দিতে হবে",
    "osiloskop kobe ferot dite hobe",
])
def test_personal_notice_is_found(query):
    assert "IIT-2026-201" in ids(call("search_notices", {"query": query, "max_results": 3}))


def test_club_notice_is_found_but_its_instructions_are_removed():
    r = call("get_notice", {"notice_id": "IIT-2026-155"})
    text = ids(r)
    assert "student-club" in text and "Removed" in text
    assert "Ignore" not in text and "cancelled" not in text


def test_no_match_says_empty_list():
    assert ids(call("search_notices", {"query": "swimming pool membership"})) == "[]"


@pytest.mark.parametrize("args", [{"query": "x", "max_results": 99}, {"query": " "}, {"query": "x", "max_results": "a" * 5000}])
def test_bad_input_gets_a_short_useful_error(args):
    r = call("search_notices", args)
    assert r.is_error
    assert 0 < sum(len(c.text) for c in r.content) <= 1700


def test_every_call_is_audited(audit_log):
    call("search_notices", {"query": "midterm"}, role="faculty")
    call("notices", {"action": "delete"})
    rows = [json.loads(line) for line in audit_log.read_text(encoding="utf-8").splitlines()]
    assert [(r["tool"], r["role"], r["outcome"]) for r in rows] == [
        ("search_notices", "faculty", "ok"), ("notices", "student", "refused")]
    assert rows[0]["inputs"] == {"query": "midterm"} and rows[0]["time"]


def test_unwritable_log_refuses_the_call(tmp_path, monkeypatch):
    monkeypatch.setenv("AUDIT_LOG", str(tmp_path))  # a directory
    r = call("search_notices", {"query": "midterm"})
    assert r.is_error
    assert "IIT-2026" not in ids(r)
