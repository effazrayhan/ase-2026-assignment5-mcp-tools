"""Follow-up sweeps: hybrid weights, score cut-off, superseded notices:  python eval/sweep.py"""
from compare import QUESTIONS, ROOT, Retriever, load_config, score, server

BASE = {"tokenizer": "stem", "chunker": "heading"}


def row(name, overrides, expand=True):
    r = Retriever(load_config(overrides={**BASE, **overrides}), server.NOTICES)
    s = score(r, expand)
    t = [sum(s[(lang, k)] for lang in ("en", "bn", "banglish")) for k in (1, 3, 5)]
    print(f"| {name} | {t[0]} | {t[1]} | {t[2]} | {s[('none', 3)]} |")
    return r


print("| variant | hit@1 /36 | hit@3 /36 | hit@5 /36 | no-answer /4 |\n|---|---|---|---|---|")
for w in (0.25, 0.5, 1, 2, 4):
    row(f"hybrid, dense weight {w}x", {"retriever": "hybrid", "hybrid.weight_dense": w})
for m in (0.78, 0.80, 0.81, 0.82, 0.83, 0.84):
    row(f"dense, min_score {m}", {"retriever": "dense", "min_score": m})
row("dense, drop_superseded", {"retriever": "dense", "drop_superseded": True})
d = Retriever(load_config(overrides={**BASE, "retriever": "dense"}), server.NOTICES)
for label, group in (("answerable", True), ("no-answer", False)):
    top = [d.search(server.expand(q["query"]), q["user_role"], k=1)[0]["score"] for q in QUESTIONS if bool(q["relevant"]) is group]
    print(f"top score, {label}: {min(top):.3f} to {max(top):.3f}")
print("\ndense misses (top 3):")
for q in QUESTIONS:
    ids = [h["doc_id"][-3:] for h in d.search(server.expand(q["query"]), q["user_role"], k=3)]
    if q["relevant"] and q["relevant"][0][-3:] not in ids:
        print(q["slice"], q["query"], q["relevant"][0][-3:], ids)
