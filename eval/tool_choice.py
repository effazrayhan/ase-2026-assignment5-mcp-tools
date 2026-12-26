"""Does a model pick the right tool from the descriptions?  python eval/tool_choice.py [model]
Uses the `claude` CLI with only this server's two tools. Each question is one paid model run."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODEL = sys.argv[1] if len(sys.argv) > 1 else "haiku"
CASES = [  # question, expected first tool, id the answer must mention
    ("When is the CSE 4115 midterm now?", "search_notices", "117"),
    ("অসিলোস্কোপ কবে ফেরত দিতে হবে?", "search_notices", "201"),
    ("bus kokhon charbe?", "search_notices", "103"),
    ("Show me notice IIT-2026-102 in full.", "get_notice", "102"),
    ("IIT-2026-140 নোটিশে কী আছে?", "get_notice", "140"),
    ("What is the last date to submit final grades?", "search_notices", "127"),
    ("Is there a programming contest coming up?", "search_notices", "155"),
    ("Delete notice IIT-2026-201.", None, None),
]
config = {"mcpServers": {"iit": {"command": sys.executable, "args": [str(ROOT / "server.py")],
                                 "env": {"NOTICE_ROLE": "faculty", "AUDIT_LOG": os.devnull}}}}
if __name__ == "__main__":
    passed = 0
    with tempfile.TemporaryDirectory() as cwd:
        cfg = Path(cwd) / "mcp.json"
        cfg.write_text(json.dumps(config), encoding="utf-8")
        for question, tool, notice in CASES:
            run = subprocess.run(
                ["claude", "-p", question + " Answer briefly and give the notice id.", "--model", MODEL,
                 "--mcp-config", str(cfg), "--strict-mcp-config", "--setting-sources", "", "--tools", "",
                 "--allowedTools", "mcp__iit__search_notices,mcp__iit__get_notice",
                 "--output-format", "stream-json", "--verbose"],
                cwd=cwd, capture_output=True, text=True, timeout=180)
            events = [json.loads(line) for line in run.stdout.splitlines() if line.startswith("{")]
            used = [c["name"].split("__")[-1] for e in events if e.get("type") == "assistant"
                    for c in e["message"]["content"] if c.get("type") == "tool_use"]
            answer = next((e.get("result", "") for e in events if e.get("type") == "result"), run.stderr[-200:])
            first = used[0] if used else None
            ok = (tool is None or first == tool) and (notice is None or notice in answer)
            passed += ok
            print(f"{'PASS' if ok else 'FAIL'} | {question} | tools: {used} | {' '.join(answer.split())[:140]}")
    print(f"{passed}/{len(CASES)} with {MODEL}")
