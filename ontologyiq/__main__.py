import argparse
import json

from . import app, claude, evaluate

p = argparse.ArgumentParser(prog="python -m ontologyiq", description="Ontology-driven reasoning for AI agents")
s = p.add_subparsers(dest="cmd", required=True)
a = s.add_parser("app", help="open the interactive app")
a.add_argument("--facts", choices=["reference", "claude"], default="reference")
a.add_argument("--port", type=int, default=8765)
m = s.add_parser("measure", help="evaluation without any model")
m.add_argument("--dense", action="store_true", help="add meaning-based search (needs sentence-transformers)")
s.add_parser("draft", help="Claude drafts an ontology for you to review")
s.add_parser("extract", help="Claude extracts entities and facts (23 calls)")
c = s.add_parser("compare", help="Claude answers 24 questions in four ways (96 calls)")
c.add_argument("--facts", choices=["reference", "claude"], default="claude")
c.add_argument("--passages", type=int, default=6)
c.add_argument("--dense", action="store_true")
e = s.add_parser("export", help="write a standalone demo page")
e.add_argument("--to", default="docs/index.html")
x = p.parse_args()
try:
    if x.cmd == "app":
        app.serve(x.facts, x.port)
    elif x.cmd == "measure":
        print(json.dumps(evaluate.measure(x.dense), indent=1, ensure_ascii=False))
    elif x.cmd == "draft":
        d = claude.draft_ontology()
        print("Saved workspace/ontology_draft.yaml.", "Problem: " + d["problem"] if d["problem"] else "It loads without errors.", *d["notes"], sep="\n- ")
    elif x.cmd == "extract":
        print(claude.extract())
    elif x.cmd == "compare":
        r = evaluate.compare(x.facts, x.passages, dense=x.dense)
        print(json.dumps({w: {k: v for k, v in d.items() if k != "rows"} for w, d in r["ways"].items()} | {"extraction": {k: v for k, v in r.get("extraction", {}).items() if k not in ("missed", "extra")}}, indent=1))
    elif x.cmd == "export":
        print("variants, bytes:", app.export(x.to))
except claude.ClaudeUnavailable as err:
    raise SystemExit(f"Claude step not run: {err}")
except KeyboardInterrupt:
    pass
