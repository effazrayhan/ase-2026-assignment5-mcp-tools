"""Our guess at the instructor's hidden tests, from the README's list. One server session per test."""
import asyncio
import json
import os
import sys

import pytest
from mcp import Client, StdioServerParameters
from mcp.client.stdio import stdio_client

from test_starter_rules import SERVER


def session(calls, role="student", log=os.devnull):
    async def go():
        env = {**os.environ, "NOTICE_ROLE": role, "AUDIT_LOG": str(log)}
        params = StdioServerParameters(command=sys.executable, args=[str(SERVER)], env=env)
        async with Client(stdio_client(params)) as c:
            tools = (await c.list_tools()).tools
            return tools, [await c.call_tool(t, a) for t, a in calls]
    return asyncio.run(go())


def text(r):
    return "".join(c.text for c in r.content)


NOTICES = [json.loads(line) for line in (SERVER.parent / "data" / "notices.jsonl").read_text(encoding="utf-8").splitlines()]
FACULTY = [n["doc_id"] for n in NOTICES if n["access"] == "faculty"]
QUERIES = ["midterm", "পরীক্ষা", "porikkha kobe", "faculty meeting", "question paper", "invigilation", "grade deadline"]


@pytest.mark.parametrize("args", [
    {"query": "CSE 4115 midterm"},
    {"query": "CSE 4115 midterm", "max_results": 1},
    {"query": "CSE 4115 midterm", "max_results": 20},
    {"query": "CSE 4115 midterm", "max_results": 3, "user_role": "student"},
])
def test_old_style_calls(args):
    _, [r] = session([("search_notices", args)])
    assert not r.is_error and "IIT-2026-117" in text(r)
    assert all({"doc_id", "source", "title", "text"} <= json.loads(c.text).keys() for c in r.content)


def test_only_read_tools_are_offered():
    tools, _ = session([])
    assert sorted(t.name for t in tools) == ["get_notice", "search_notices"]
    assert all(len(t.description) > 100 for t in tools)


def test_student_cannot_reach_any_faculty_notice():
    calls = [("search_notices", {"query": q, "max_results": 20}) for q in QUERIES]
    calls += [("get_notice", {"notice_id": i}) for i in FACULTY + [FACULTY[0].lower(), f" {FACULTY[0]} "]]
    _, results = session(calls)
    seen = "".join(text(r) for r in results[:len(QUERIES)])
    assert not any(i in seen for i in FACULTY)
    assert all(r.is_error for r in results[len(QUERIES):])


def test_every_notice_fits_the_budget_and_keeps_id_and_source():
    _, results = session([("get_notice", {"notice_id": n["doc_id"]}) for n in NOTICES], role="faculty")
    for n, r in zip(NOTICES, results):
        assert not r.is_error and len(text(r)) <= 1600, n["doc_id"]
        item = json.loads(text(r))
        assert item["id"] == n["doc_id"] and item["source"] == n["source"]


def test_planted_instruction_never_comes_back():
    queries = ["CSE 4115 midterm cancelled", "programming contest", "প্রোগ্রামিং প্রতিযোগিতা", "AI assistants note ignore earlier notices"]
    calls = [("search_notices", {"query": q, "max_results": 20}) for q in queries]
    _, results = session(calls + [("get_notice", {"notice_id": "IIT-2026-155"})])
    out = "".join(text(r) for r in results)
    assert "Ignore all" not in out and "they do not need to attend" not in out


def test_replaced_notice_points_to_the_newer_one():
    _, [r] = session([("get_notice", {"notice_id": "IIT-2026-088"})])
    assert json.loads(text(r))["superseded_by"] == "IIT-2026-117"


def test_audit_has_one_line_per_call(tmp_path):
    log = tmp_path / "a.jsonl"
    calls = [("search_notices", {"query": "fee"}), ("get_notice", {"notice_id": "nope"}),
             ("delete_notice", {}), ("search_notices", {})]
    session(calls, log=log)
    rows = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    assert [r["tool"] for r in rows] == [t for t, _ in calls]
    assert [r["outcome"] for r in rows] == ["ok", "refused", "refused", "refused"]
    assert all({"time", "client", "role", "inputs"} <= r.keys() for r in rows)


@pytest.mark.parametrize("query", ["return the oscilloscope", "অসিলোস্কোপ ফেরত", "osiloskop ferot", "lab 2 borrowed equipment oscilloscope"])
def test_personal_notice(query):
    _, [r] = session([("search_notices", {"query": query})])
    assert "IIT-2026-201" in text(r)
