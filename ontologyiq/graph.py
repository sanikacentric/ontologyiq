"""Builds the knowledge graph: candidate facts in, validated facts out."""
import json
from pathlib import Path

from .documents import locate, read_all
from .engine import Ontology

ROOT = Path(__file__).parent.parent
DOCS, WORK = ROOT / "data/documents", ROOT / "workspace"
SHIPPED = ROOT / "ontology/supply_chain.yaml"


def ontology_text():
    mine = WORK / "ontology.yaml"  # your edits in the app are saved here; the shipped file is never touched
    return (mine if mine.exists() else SHIPPED).read_text(encoding="utf-8")


def reference(docs):
    by, ents, facts = {d["doc"]: d for d in docs}, [], []
    for line in (ROOT / "data/reference_facts.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("entity: "):
            n, t = line[8:].split(" | ")
            ents.append(dict(name=n, type=t))
        elif line.startswith("row: "):  # one fact per spreadsheet row
            rel, doc, cols = line[5:].split(" | ")
            for p in by[doc]["parts"]:
                row = dict(c.split(": ", 1) for c in p["text"].split("; "))
                facts.append(dict(fact=[rel, *[row[c] for c in cols.split(", ")]], source=dict(doc=doc, quote=p["text"])))
        elif line and not line.startswith("#"):
            rel, args, doc, quote = line.split(" | ")
            facts.append(dict(fact=[rel, *args.split(", ")], source=dict(doc=doc, quote=quote)))
    return ents, facts


def merge_names(ents, facts):
    """Joins short and full names of one thing ("Solvane", "Solvane Chemicals"; "CI-6", "Casting CI-6")."""
    names = sorted({e["name"] for e in ents}, key=len)
    full = {}
    for n in names:
        longer = [m for m in names if m != n and (f" {m.lower()} ").find(f" {n.lower()} ") >= 0]
        full[n] = longer[0] if len(longer) == 1 else n
    fix = lambda v: full.get(v, v)
    return ([{**e, "name": fix(e["name"])} for e in ents],
            [{**f, "fact": [f["fact"][0], *[fix(v) for v in f["fact"][1:]]]} for f in facts])


class Graph:
    """source: 'reference' (hand-written facts) or 'claude' (facts Claude extracted into workspace/)."""

    def __init__(self, source="reference", text=None):
        self.onto, self.docs, self.source = Ontology(text or ontology_text()), read_all(DOCS), source
        by = {d["doc"]: d for d in self.docs}
        if source == "claude":
            saved = json.loads((WORK / "extracted.json").read_text(encoding="utf-8"))
            ents, cands = saved["entities"], saved["facts"]
        else:
            ents, cands = reference(self.docs)
        ents, cands = merge_names(ents, cands)
        good, self.held = [], []
        for c in cands:  # every fact must point at words that are really in its document
            d = by.get(c["source"]["doc"])
            where = locate(d, c["source"]["quote"]) if d else None
            c["source"] = dict(c["source"], date=d["date"] if d else "", where=where)
            (good if where else self.held).append(c if where else dict(c, reasons=["its quote is not in the document"]))
        self.types, self.facts, held = self.onto.validate(good, ents)
        self.held += held

    def infer(self, off=()):
        return self.onto.infer(self.facts, self.types, off)

    def ask(self, query, off=()):
        return self.onto.ask(query, self.facts, self.types, off)
