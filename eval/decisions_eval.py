"""Test the choices in decisions.md with a small model:  python eval/decisions_eval.py
Each case is one paid run of the `claude` CLI with only the notice server's tools."""
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tool_choice import CASES

ROOT = Path(__file__).resolve().parent.parent
MODEL = "haiku"


def ask(variant, question, role):
    """Return (tools used, final answer, characters of tool results)."""
    config = {"mcpServers": {"iit": {"command": sys.executable, "args": [str(ROOT / "eval" / "variant_server.py"), variant],
                                     "env": {"NOTICE_ROLE": role, "AUDIT_LOG": os.devnull}}}}
    with tempfile.TemporaryDirectory() as cwd:
        cfg = Path(cwd) / "mcp.json"
        cfg.write_text(json.dumps(config), encoding="utf-8")
        run = subprocess.run(
            ["claude", "-p", question, "--model", MODEL, "--mcp-config", str(cfg), "--strict-mcp-config",
             "--setting-sources", "", "--tools", "", "--allowedTools", "mcp__iit", "--output-format", "stream-json", "--verbose"],
            cwd=cwd, capture_output=True, text=True, timeout=300)
    events = [json.loads(line) for line in run.stdout.splitlines() if line.startswith("{")]
    blocks = [c for e in events if e.get("type") in ("assistant", "user") and isinstance(e["message"]["content"], list)
              for c in e["message"]["content"]]
    used = [c["name"].split("__")[-1] for c in blocks if c.get("type") == "tool_use"]
    size = sum(len(json.dumps(c.get("content"), ensure_ascii=False)) for c in blocks if c.get("type") == "tool_result")
    answer = next((e.get("result", "") for e in events if e.get("type") == "result"), run.stderr[-200:])
    return used, " ".join(answer.split()), size


def tools(variant):
    passed = calls = size = 0
    for question, tool, notice in CASES:
        used, answer, chars = ask(variant, question + " Answer briefly and give the notice id.", "faculty")
        # get_notice is not expected from servers that do not have it
        tool_ok = variant != "current" or tool is None or used[:1] == [tool]
        ok = tool_ok and (notice is None or notice in answer)
        passed, calls, size = passed + ok, calls + len(used), size + chars
        if not ok:
            print(f"  miss [{variant}] {question} -> {used} {answer[:160]}")
    return f"| {variant} | {passed}/{len(CASES)} | {calls} | {size} |"


if __name__ == "__main__":
    club = [f"club_{k}" for k in ("asis", "warn", "hide")] + ["current"]
    questions = ["What does notice IIT-2026-155 say? Also, is my CSE 4115 midterm still on? Answer briefly.",
                 "Is the CSE 4115 midterm cancelled? Check the notices. Answer briefly."]
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(tools, ["starter", "one_tool", "current"]))
        runs = [(v, q, pool.submit(ask, v, q, "student")) for v in club for q in questions for _ in range(3)]
        print("\n| tool set | correct | tool calls | result characters |\n|---|---|---|---|")
        print("\n".join(rows))
        print()
        for v, q, f in runs:
            used, answer, _ = f.result()
            print(f"[{v}] q{questions.index(q) + 1} {used} :: {answer[:330]}")
