"""The two remaining options:  python eval/translate_and_shapes.py  (one paid model run)"""
import json
import subprocess
import tempfile

from compare import QUESTIONS, ROOT, Retriever, load_config, score, server

other = [q for q in QUESTIONS if q["slice"] in ("bn", "banglish") and q["relevant"]]
prompt = ("Translate each search query into short English. Reply with only a JSON array of strings, same order:\n"
          + json.dumps([q["query"] for q in other], ensure_ascii=False))
with tempfile.TemporaryDirectory() as cwd:
    reply = subprocess.run(["claude", "-p", prompt, "--model", "haiku", "--setting-sources", "", "--tools", "",
                            "--strict-mcp-config"], cwd=cwd, capture_output=True, text=True, timeout=300).stdout
english = json.loads(reply[reply.index("["):reply.rindex("]") + 1])
assert len(english) == len(other)
translated = {q["qid"]: e for q, e in zip(other, english)}
originals = {q["qid"]: q["query"] for q in other}

print("| retriever | translated queries: top 1 /36 | top 3 /36 | translated + original: top 1 | top 3 |")
print("|---|---|---|---|---|")
for kind, chunk in (("bm25", "heading"), ("bm25", "whole"), ("dense", "heading")):
    r = Retriever(load_config(overrides={"retriever": kind, "chunker": chunk}), server.NOTICES)
    cells = []
    for join in (False, True):
        for q in other:
            q["query"] = translated[q["qid"]] + (" " + originals[q["qid"]] if join else "")
        s = score(r, False)
        cells += [sum(s[(lang, k)] for lang in ("en", "bn", "banglish")) for k in (1, 3)]
    print(f"| {kind}, {chunk} | " + " | ".join(map(str, cells)) + " |")
for q in other:
    q["query"] = originals[q["qid"]]

# Answer shapes, on every answerable question, asking for 5 and for 20 results.
BUDGET, pack = server.BUDGET, server.pack


def items(q, k):
    hits = server.retriever.search(server.expand(q), "faculty", k=k)
    return [{**server.view(h["doc_id"]), "text": server.BY_ID[h["doc_id"]]["text"]} for h in hits]


def cut_output(q, k):
    return "".join(pack(i) for i in items(q, k))[:BUDGET]


def fixed(q, k, width=150):
    out = []
    for i in items(q, k):
        p = pack({**i, "text": i["text"][:width]})
        if sum(map(len, out)) + len(p) > BUDGET:
            break
        out.append(p)
    return "".join(out)


def shared(q, k):
    server.ROLE = "faculty"
    return "".join(server.search_notices(q, k))


def complete(text):
    """(number of whole JSON records, whether anything was left broken)"""
    dec, i, n = json.JSONDecoder(), 0, 0
    while i < len(text):
        try:
            i, n = dec.raw_decode(text, i)[1], n + 1
        except ValueError:
            return n, True
    return n, False


print("\n| shape | k | average records | average characters | over 1600 | broken record |")
print("|---|---|---|---|---|---|")
asked = [q["query"] for q in QUESTIONS if q["relevant"]]
for name, f in (("cut the output", cut_output), ("fixed 150-character excerpt", fixed), ("shared space", shared)):
    for k in (5, 20):
        outs = [f(q, k) for q in asked]
        done = [complete(o) for o in outs]
        print(f"| {name} | {k} | {sum(n for n, _ in done)/len(done):.1f} | {sum(map(len, outs))/len(outs):.0f} | "
              f"{sum(len(o) > BUDGET for o in outs)} | {sum(b for _, b in done)}/{len(done)} |")
