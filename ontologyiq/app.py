"""The local app: one page and a small JSON interface. Standard library only."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import claude
from .documents import Search, passages
from .engine import Ontology, OntologyError, parse_atom
from .evaluate import RESULTS, gold, questions
from .graph import WORK, Graph, ontology_text

PAGE = Path(__file__).parent / "page.html"
WHAT_IF = dict(id="what_if", title="What if Brightpoint were approved for the TP-300?",
               why="Adds one fact that is not in the documents: Brightpoint Polymers is an approved backup for RX-9 in TP-300.",
               fact=("approved_for", "Brightpoint Polymers", "RX-9", "TP-300"))
TRY = [["supplies", "Ostrel Mill", "MA-1"], ["contains", "RX-9", "TP-300"], ["stock_weeks", "RX-2", -4], ["status", "Lorvik Fire", "maybe"],
       ["approved_for", "Brightpoint Polymers", "RX-9", "Norland"], ["owns", "Solvane Chemicals", "Lorvik Plant"], ["approved_for", "Brightpoint Polymers", "RX-9", "TP-300"]]
key = lambda f: "|".join(map(str, f))


def view(g, off=(), what_if=False):
    """Everything the page draws for one setting of the switches."""
    facts = dict(g.facts)
    if what_if:
        facts[WHAT_IF["fact"]] = [dict(doc="what-if switch", where="", quote="Not in the documents. Added by you.")]
    qs = [q for q in questions() if q.get("query")]
    extra = []
    for q in qs:
        head = ("answer", q["id"], *([q["query"]["select"]] if q["query"].get("select") else ["yes"]))
        extra.append(("question", [parse_atom(a) for a in q["query"]["if"]], [parse_atom(a) for a in q["query"].get("unless") or []], head))
    proofs = g.onto.infer(facts, g.types, off, extra)
    return {key(f): dict(fact=list(f), says=g.onto.say(f), rule=rid, used=[key(u) for u in used], absent=[g.onto.say(a).replace("*", "anything") for a in absent])
            for f, (rid, used, absent) in proofs.items()}


def base(g):
    onto = g.onto
    stated = {key(f): dict(fact=list(f), says=onto.say(f), sources=s) for f, s in g.facts.items()}
    stated[key(WHAT_IF["fact"])] = dict(fact=list(WHAT_IF["fact"]), says=onto.say(WHAT_IF["fact"]), what_if=True, sources=[dict(doc="what-if switch", where="", quote="Not in the documents. Added by you.")])
    for n, c in g.types.items():
        for t in {c} | {a for a in onto.above[c] if a in ("Product", "Assembly", "Material")}:
            stated[f"type|{n}|{t}"] = dict(fact=["type", n, t], says=onto.say(("is_a", n, t)), ontology=True)
    for c, ps in onto.parents.items():
        for p in ps:
            stated[f"subclass|{c}|{p}"] = dict(fact=["subclass", c, p], says=f"Ontology: {onto.say(('x', c))[2:-1]} is a kind of {onto.say(('x', p))[2:-1]}", ontology=True)
    load = lambda n: json.loads((RESULTS / n).read_text(encoding="utf-8")) if (RESULTS / n).exists() else None
    return dict(name=onto.name, source=g.source, types=g.types, facts=stated, docs=g.docs, held=[dict(says=onto.say(tuple(h["fact"])), reasons=h["reasons"], source=h["source"]) for h in g.held],
                rules=[{k: r[k] for k in ("id", "title", "why", "exception")} for r in onto.rules.values()], what_if={k: WHAT_IF[k] for k in ("id", "title", "why")},
                classes=onto.parents, disjoint=onto.disjoint, relations={r: dict(args=s["args"], says=s.get("says", ""), one=bool(s.get("one")), acyclic=bool(s.get("acyclic"))) for r, s in onto.relations.items()},
                text=onto.text, questions=[dict(id=q["id"], kind=q["kind"], ask=q["ask"], gold=gold(q), covered=bool(q.get("query")), yesno=bool(q.get("query") and not q["query"].get("select"))) for q in questions()],
                tries=[check(g, f) for f in TRY], measured=load("measured.json"), compared=load("compared_claude.json") or load("compared_reference.json"))


def check(g, fact):
    f = tuple(g.onto._clean(fact))
    why = g.onto.check(f, g.types)
    if not why and g.onto.relations[f[0]].get("acyclic") and g.onto._reaches(f[2], f[1], f[0], g.facts):
        why = [f"this would make {f[1]} contain itself through its own parts"]
    return dict(fact=list(f), says=g.onto.say(f), allowed=not why, reasons=why)


def serve(source, port):
    state = dict(g=Graph(source))

    class Handler(BaseHTTPRequestHandler):
        def send(self, data, code=200, kind="application/json"):
            body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            u = urlparse(self.path)
            if u.path == "/":
                self.send(PAGE.read_bytes(), kind="text/html")
            elif u.path == "/api/base":
                self.send(base(state["g"]))
            elif u.path == "/api/view":
                off = [x for x in parse_qs(u.query).get("off", [""])[0].split(",") if x]
                self.send(view(state["g"], off, "what_if" in parse_qs(u.query)))
            else:
                self.send(dict(error="not found"), 404)

        def do_POST(self):
            if "application/json" not in self.headers.get("Content-Type", ""):
                return self.send(dict(error="JSON only"), 415)
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            try:
                if self.path == "/api/check":
                    return self.send(check(state["g"], d["fact"]))
                if self.path == "/api/ontology":  # save an edited ontology, or go back to the shipped one
                    mine = WORK / "ontology.yaml"
                    if d.get("reset"):
                        mine.unlink(missing_ok=True)
                    else:
                        g = Graph(source, d["text"])  # raises before anything is saved if the file is wrong
                        WORK.mkdir(exist_ok=True)
                        mine.write_text(d["text"], encoding="utf-8")
                    state["g"] = Graph(source)
                    return self.send(dict(ok=True))
                if self.path == "/api/draft":
                    return self.send(claude.draft_ontology())
                if self.path == "/api/ask" and d.get("way") in claude.WAYS and d.get("question", "").strip():
                    g = state["g"]
                    reply, ms, saved = claude.answer(d["way"], d["question"].strip(), g, Search(passages(g.docs)), off=[o for o in d.get("off", []) if o in g.onto.rules])
                    return self.send(dict(reply=reply, ms=ms, saved=saved))
                self.send(dict(error="not found"), 404)
            except (OntologyError, claude.ClaudeUnavailable) as e:
                self.send(dict(error=str(e)), 400)
            except (KeyError, TypeError, IndexError, AttributeError) as e:
                self.send(dict(error=f"could not use that: {e}"), 400)

        def log_message(self, *a):
            pass

    print(f"OntologyIQ is running at http://localhost:{port}  (facts: {source}). Press Ctrl+C to stop.")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


def export(path):
    """One HTML file that works without Python: every combination of switches is worked out in advance."""
    g = Graph()
    ids, seen = [r for r in g.onto.rules] + ["what_if"], {}
    for n in range(1 << len(ids)):
        off = [r for i, r in enumerate(ids[:-1]) if n >> i & 1]
        for k, v in view(g, off, bool(n >> (len(ids) - 1) & 1)).items():
            seen.setdefault((k, json.dumps(v, ensure_ascii=False)), bytearray((1 << len(ids)) // 8))[n // 8] |= 1 << n % 8
    table = [[k, json.loads(v), bits.hex()] for (k, v), bits in seen.items()]
    data = json.dumps(dict(base=base(g), ids=ids, table=table), ensure_ascii=False).replace("</", "<\\/")
    Path(path).parent.mkdir(exist_ok=True)
    Path(path).write_text(PAGE.read_text(encoding="utf-8").replace("/*EMBED*/null", data), encoding="utf-8")
    return len(table), Path(path).stat().st_size
