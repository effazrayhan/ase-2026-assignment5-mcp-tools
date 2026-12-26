"""Compare the retrieval choices on eval/questions.jsonl:  python eval/compare.py
Needs requirements-dense.txt for the dense and hybrid rows."""
import itertools
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("NOTICE_ROLE", "faculty")

import server  # noqa: E402  (same cleaned notices and word list the server uses)
from retrieval.metrics import load_queries  # noqa: E402
from retrieval.search import Retriever, load_config  # noqa: E402

QUESTIONS = load_queries(str(ROOT / "eval" / "questions.jsonl"))


def score(retriever, expand):
    hit = {}
    for q in QUESTIONS:
        text = server.expand(q["query"]) if expand else q["query"]
        ids = [h["doc_id"] for h in retriever.search(text, q["user_role"], k=5)]
        for k in (1, 3, 5):
            ok = (not ids) if not q["relevant"] else q["relevant"][0] in ids[:k]
            hit.setdefault((q["slice"], k), []).append(ok)
    return {key: sum(v) for key, v in hit.items()}


rows = []
for kind, tok, chunk in itertools.product(("bm25", "dense", "hybrid"), ("words", "stem", "ngrams"), ("whole", "heading")):
    if kind == "dense" and tok != "stem":
        continue  # embeddings do not use the tokenizer
    r = Retriever(load_config(overrides={"retriever": kind, "tokenizer": tok, "chunker": chunk}), server.NOTICES)
    for expand in (False, True):
        s = score(r, expand)
        total = [sum(s[(lang, k)] for lang in ("en", "bn", "banglish")) for k in (1, 3, 5)]
        rows.append((total[1], total[0], total[2], kind, "-" if kind == "dense" else tok, chunk, "yes" if expand else "no",
                     *(s[(lang, 3)] for lang in ("en", "bn", "banglish")), s[("none", 3)]))

rows.sort(reverse=True)
out = ["| retriever | tokenizer | chunks | word list | hit@1 /36 | hit@3 /36 | hit@5 /36 | en@3 /12 | bn@3 /12 | banglish@3 /12 | no-answer /4 |",
       "|---|---|---|---|---|---|---|---|---|---|---|"]
out += [f"| {k} | {t} | {c} | {w} | {h1} | {h3} | {h5} | {en} | {bn} | {bl} | {none} |"
        for h3, h1, h5, k, t, c, w, en, bn, bl, none in rows]
(ROOT / "eval" / "results.md").write_text("\n".join(out) + "\n", encoding="utf-8")
print("\n".join(out))
