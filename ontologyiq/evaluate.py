"""Two evaluations. `measure` needs no model. `compare` asks Claude every question in four ways."""
import json
import statistics as st
import time

import yaml

from . import claude
from .documents import Search, locate, passages, squash
from .engine import explain, leaves
from .graph import ROOT, Graph, reference, merge_names

RESULTS = ROOT / "results"
questions = lambda: yaml.safe_load((ROOT / "data/questions.yaml").read_text(encoding="utf-8"))
save = lambda name, d: ((RESULTS).mkdir(exist_ok=True), (RESULTS / name).write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8"))
gold = lambda q: sorted(map(str, q.get("answer") or []))


def needed(q, g):
    """The document passages an answer rests on: every source in the proof, plus the listed ones."""
    out = {tuple(n.split(": ", 1)) for n in q.get("needs", [])}
    if q.get("query"):
        _, hits = g.ask(q["query"])
        for h in hits:
            for leaf in leaves(explain(h, hits | g.infer(), g.facts, g.onto)):
                if leaf.get("sources"):
                    out.add((leaf["sources"][0]["doc"], leaf["sources"][0]["quote"]))
    return out


def measure(dense=False):
    g, qs = Graph(), questions()
    covered = [q for q in qs if q.get("query")]
    t = time.perf_counter()
    for _ in range(50):
        proofs = g.infer()
    ms = (time.perf_counter() - t) * 20
    got = {q["id"]: g.ask(q["query"])[0] for q in covered}
    right = [i for i in got if got[i] == gold(next(q for q in qs if q["id"] == i))]

    ablation = {}
    for rid, rule in g.onto.rules.items():
        p = g.infer([rid])
        now = {q["id"]: g.ask(q["query"], [rid])[0] for q in covered}
        ablation[rid] = dict(title=rule["title"], derived_facts=len(p), wrong=[i for i in now if now[i] != gold(next(q for q in qs if q["id"] == i))])
    exceptions = [r for r, v in g.onto.rules.items() if v["exception"]]
    risk = lambda off: sorted({(f[1], f[3]) for f in g.infer(off) if f[0] == "at_risk"})

    ps = passages(g.docs)
    search, answerable, coverage = Search(ps, dense), [q for q in qs if not q.get("not_stated")], {}
    for k in (3, 6, 9, 12, 20, len(ps)):
        full, share = [], []
        for q in answerable:
            need, shown = needed(q, g), search.top(q["ask"], k)
            hit = sum(any(p["doc"] == d and squash(quote).rstrip(".") in p["text"] for p in shown) for d, quote in need)
            share.append(hit / len(need))
            full.append(hit == len(need))
        kinds = {kind: f"{sum(f for f, q in zip(full, answerable) if q['kind'] == kind)}/{sum(q['kind'] == kind for q in answerable)}" for kind in ("lookup", "multi-hop", "rules")}
        coverage[k] = dict(complete=f"{sum(full)}/{len(full)}", mean_share=round(st.mean(share), 3), by_kind=kinds)

    joined = []
    for f in proofs:
        if f[0] in ("at_risk", "exposed", "restricted", "cert_gap", "false_backup"):
            tree = explain(f, proofs, g.facts, g.onto)
            docs = {l["sources"][0]["doc"] for l in leaves(tree) if l.get("sources")}
            ends = [f[1], f[-1]]
            together = [d["doc"] for d in g.docs if all(any(e in p["text"] for p in d["parts"]) for e in ends)]
            depth = lambda n: 1 + max(map(depth, n["because"])) if "because" in n else 0
            joined.append(dict(says=g.onto.say(f), documents=len(docs), steps=depth(tree), a_document_names_both_ends=together))
    size = {w: st.mean(len(claude.material(w, q["ask"], g, search).split()) for q in qs) for w in claude.WAYS}
    out = dict(note="No model was used. Facts are the hand-written reference facts.", search="keyword + meaning" if dense else "keyword (BM25)",
               documents=len(g.docs), passages=len(ps), entities=len(g.types), stated_facts=len(g.facts), held=[dict(says=g.onto.say(tuple(h["fact"])), reasons=h["reasons"]) for h in g.held],
               derived_facts=len(proofs), inference_ms=round(ms, 2), rules_answer_correctly=f"{len(right)}/{len(covered)}",
               questions_outside_the_ontology=[q["id"] for q in answerable if not q.get("query")], switch_one_rule_off=ablation,
               at_risk=risk([]), at_risk_without_exceptions=risk(exceptions), rag_coverage=coverage, conclusions=joined,
               words_shown_to_claude={k: round(v) for k, v in size.items()})
    save("measured.json", out)
    return out


def same(a, b):
    a, b = a.lower().strip(" ."), b.lower().strip(" .")
    return a == b or f" {b} " in f" {a} " or f" {a} " in f" {b} "


def score(q, reply):
    said = [str(x) for x in reply.get("answer") or []]
    if q.get("not_stated"):
        ok = reply.get("status") == "not_stated" or not said
        return dict(correct=ok, missing=[], wrong=[] if ok else said)
    want = gold(q)
    missing, wrong = [w for w in want if not any(same(s, w) for s in said)], [s for s in said if not any(same(s, w) for w in want)]
    return dict(correct=not missing and not wrong, missing=missing, wrong=wrong)


def extraction_quality(g):
    want = set(tuple(map(str, f)) for f in Graph().facts)
    have = set(tuple(map(str, f)) for f in g.facts)
    hit = len(want & have)
    return dict(correct=hit, extracted=len(have), expected=len(want), precision=round(hit / len(have), 3) if have else None, recall=round(hit / len(want), 3),
                missed=sorted(want - have), extra=sorted(have - want))


def compare(source="claude", k=6, ways=None, dense=False, log=print):
    g = Graph(source)
    search, out = Search(passages(g.docs), dense), dict(model=claude.MODEL, facts=source, passages_for_rag=k, search="keyword + meaning" if dense else "keyword (BM25)", ways={})
    if source == "claude":
        out["extraction"] = extraction_quality(g)
    for way in ways or claude.WAYS:
        rows = []
        for q in questions():
            reply, ms, _ = claude.answer(way, q["ask"], g, search, k)
            rows.append(dict(id=q["id"], kind=q["kind"], ms=ms, reply=reply, **score(q, reply)))
            log(f"{way:9} {q['id']} {'ok' if rows[-1]['correct'] else 'WRONG'} {reply.get('answer')}")
        kinds = list(dict.fromkeys(r["kind"] for r in rows))
        out["ways"][way] = dict(title=claude.WAYS[way], correct=f"{sum(r['correct'] for r in rows)}/{len(rows)}",
                                by_kind={c: f"{sum(r['correct'] for r in rows if r['kind'] == c)}/{sum(r['kind'] == c for r in rows)}" for c in kinds},
                                wrong_values=sum(len(r["wrong"]) for r in rows), missing_values=sum(len(r["missing"]) for r in rows),
                                median_ms=st.median(r["ms"] for r in rows), calls=len(rows), rows=rows)
        save(f"compared_{source}.json", out)
    return out
