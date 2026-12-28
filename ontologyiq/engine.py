"""The ontology at work: checks facts against it, then runs its rules and keeps the proofs.

A fact is a tuple: (relation, arg1, arg2, ...). Rules are positive conditions ("if"), exceptions
("unless") and one conclusion ("then"). Exceptions are only tested once everything they depend on
is final, so the order of the rules in the file never changes the result.
"""
import datetime as dt
import re
from collections import defaultdict

import yaml

ATOM = re.compile(r"^\s*(\w+)\((.*)\)\s*$")
TEST = re.compile(r"^\s*(\S+)\s*(<|>|!=)\s*(\S+)\s*$")


class OntologyError(ValueError):
    pass


def parse_atom(text):
    m = ATOM.match(text)
    if m:
        return (m[1], *[a.strip() for a in m[2].split(",")])
    m = TEST.match(text)
    if m:
        return (m[2], m[1], m[3])
    raise OntologyError(f"cannot read condition: {text!r}")


def is_var(x):
    return isinstance(x, str) and x.startswith("?")


class Ontology:
    def __init__(self, text):
        try:
            d = yaml.safe_load(text)
        except yaml.YAMLError as e:
            raise OntologyError(f"not valid YAML: {e}")
        if not isinstance(d, dict):
            raise OntologyError("the file is empty")
        for key in ("classes", "relations", "rules"):
            if not isinstance(d.get(key), dict):
                raise OntologyError(f"missing section: {key}")
        self.text, self.name, self.today = text, d.get("name", "ontology"), str(d.get("today") or dt.date.today())
        self.parents = {c: ([] if p is None else p if isinstance(p, list) else [p]) for c, p in d["classes"].items()}
        for c, ps in self.parents.items():
            for p in ps:
                if p not in self.parents:
                    raise OntologyError(f"class {c} has an unknown parent: {p}")
        self.above = {c: self._ancestors(c) for c in self.parents}
        self.disjoint = d.get("disjoint") or []
        self.relations = d["relations"]
        for r, spec in self.relations.items():
            for a in spec["args"]:
                if a not in self.parents and a not in ("number", "date", "class") and "|" not in a:
                    raise OntologyError(f"relation {r} uses an unknown class: {a}")
        self.says = {r: s.get("says") for r, s in self.relations.items()} | (d.get("derived") or {})
        self.rules = {}
        heads = {parse_atom(c["then"])[0] for r in d["rules"].values() for c in r["clauses"]}
        known = set(self.relations) | heads | {"type", "subclass", "<", ">", "!="}
        for rid, r in d["rules"].items():
            clauses = []
            for c in r["clauses"]:
                pos, neg, head = [parse_atom(a) for a in c["if"]], [parse_atom(a) for a in c.get("unless") or []], parse_atom(c["then"])
                for a in pos + neg:
                    if a[0] not in known:
                        raise OntologyError(f"rule {rid} uses an unknown relation: {a[0]}")
                    if a[0] in self.relations and len(a) - 1 != len(self.relations[a[0]]["args"]):
                        raise OntologyError(f"rule {rid}: {a[0]} takes {len(self.relations[a[0]]['args'])} arguments")
                if head[0] in self.relations:
                    raise OntologyError(f"rule {rid} may not conclude {head[0]}: that relation comes from documents")
                bound = {x for a in pos if a[0] not in "<>!=" for x in a[1:] if is_var(x)}
                loose = {x for a in [head, *neg, *pos] for x in a[1:] if is_var(x)} - bound
                if loose:
                    raise OntologyError(f"rule {rid} never binds {', '.join(sorted(loose))}")
                clauses.append((pos, neg, head))
            self.rules[rid] = dict(id=rid, title=r.get("title", rid), why=r.get("why", ""), exception=bool(r.get("exception")), clauses=clauses)
        self._layers([(rid, *c) for rid, r in self.rules.items() for c in r["clauses"]])  # fails early on circular exceptions

    def _ancestors(self, c, path=()):
        if c in path:
            raise OntologyError(f"class hierarchy loops at {c}")
        out = set()
        for p in self.parents[c]:
            out |= {p} | self._ancestors(p, (*path, c))
        return out

    def is_a(self, cls, wanted):
        return cls == wanted or wanted in self.above.get(cls, ())

    def class_named(self, text):
        """Matches 'persistent fluorinated substances' to PersistentFluorinatedSubstance."""
        key = lambda s: re.sub(r"[^a-z]", "", s.lower()).rstrip("s")
        return next((c for c in self.parents if key(c) == key(text)), None)

    def say(self, fact):
        t = self.says.get(fact[0])
        words = [re.sub(r"(?<=[a-z])(?=[A-Z])", " ", a).lower() if a in self.parents else a for a in map(str, fact[1:])]
        return t.format(*words) if t else f"{fact[0]}({', '.join(words)})"

    # ---- domain constraints ---------------------------------------------------------------
    def check(self, fact, types):
        """Reasons why one fact breaks the ontology. An empty list means it is allowed."""
        spec = self.relations.get(fact[0])
        if not spec:
            return [f"the ontology has no relation called {fact[0]}"]
        if len(fact) - 1 != len(spec["args"]):
            return [f"{fact[0]} takes {len(spec['args'])} values, got {len(fact) - 1}"]
        bad = []
        for v, want in zip(fact[1:], spec["args"]):
            if want == "number":
                try:
                    if float(v) < spec.get("min", float("-inf")):
                        bad.append(f"{v} is below the minimum of {spec['min']}")
                except (TypeError, ValueError):
                    bad.append(f"{v!r} is not a number")
            elif want == "date":
                try:
                    dt.date.fromisoformat(str(v))
                except ValueError:
                    bad.append(f"{v!r} is not a date (YYYY-MM-DD)")
            elif want == "class":
                if v not in self.parents:
                    bad.append(f"{v!r} is not a class in the ontology")
            elif "|" in want:
                if v not in want.split("|"):
                    bad.append(f"{v!r} is not one of {want.replace('|', ', ')}")
            elif v not in types:
                bad.append(f"{v} has no known type, expected {want}")
            elif not self.is_a(types[v], want):
                bad.append(f"{v} is a {types[v]}, but {fact[0]} needs a {want} there")
        if spec.get("acyclic") and fact[1] == fact[2]:
            bad.append(f"{fact[1]} cannot contain itself")
        return bad

    def validate(self, candidates, entities):
        """Splits candidate facts into accepted and held. Returns (types, accepted, held).

        entities: [{name, type}]; candidates: [{fact: [...], source: {doc, date, where, quote}}]
        """
        held, seen = [], defaultdict(set)
        for e in entities:
            (seen[e["name"]].add(e["type"]) if e["type"] in self.parents else
             held.append(dict(fact=["type", e["name"], e["type"]], source=e.get("source"), reasons=[f"unknown class {e['type']}"])))
        types = {}
        for n, cs in seen.items():
            narrow = [c for c in cs if not any(c in self.above[o] for o in cs)]  # keep the most specific
            clash = next(((a, b) for a in narrow for b in narrow if a < b and self._disjoint(a, b)), None)
            if clash:
                held.append(dict(fact=["type", n, " / ".join(sorted(clash))], source=None, reasons=[f"{n} cannot be both {clash[0]} and {clash[1]}"]))
            else:
                types[n] = sorted(narrow)[0]
        ok, one = {}, {}
        for c in candidates:
            f = tuple(self._clean(c["fact"]))
            why = self.check(f, types)
            if not why and self.relations[f[0]].get("acyclic") and self._reaches(f[2], f[1], f[0], ok):
                why = [f"this would make {f[1]} contain itself through its own parts"]
            if why:
                held.append(dict(fact=list(f), source=c["source"], reasons=why))
                continue
            if self.relations[f[0]].get("one"):
                old = one.get(f[:2])
                if old and old != f:
                    new_d, old_d = c["source"].get("date") or "", ok[old][0].get("date") or ""
                    loser, src, winner = (old, ok[old][0], f) if new_d > old_d else (f, c["source"], old)
                    held.append(dict(fact=list(loser), source=src, reasons=[f"only one value is allowed; a newer source says {winner[-1]}" if new_d != old_d
                                                                            else f"conflicts with {winner[-1]} from a source of the same date"]))
                    if loser is f or loser == f:
                        continue
                    del ok[old]
                one[f[:2]] = f
            ok.setdefault(f, []).append(c["source"])
        return types, ok, held

    def _clean(self, f):
        spec = self.relations.get(f[0], {}).get("args", [])
        out = [f[0]]
        for v, want in zip(f[1:], [*spec, *[""] * len(f)]):
            if want == "number":
                try:
                    v = float(v)
                    v = int(v) if v == int(v) else v
                except (TypeError, ValueError):
                    pass
            elif want == "class":
                v = self.class_named(str(v)) or v
            out.append(v)
        return out

    def _disjoint(self, a, b):
        up = lambda c: {c} | self.above[c]
        return any(x != y and x in up(a) and y in up(b) for g in self.disjoint for x in g for y in g)

    @staticmethod
    def _reaches(a, b, rel, facts):
        todo, seen = [a], set()
        while todo:
            x = todo.pop()
            if x == b:
                return True
            if x not in seen:
                seen.add(x)
                todo += [f[2] for f in facts if f[0] == rel and f[1] == x]
        return False

    # ---- rules ----------------------------------------------------------------------------
    @staticmethod
    def _layers(clauses):
        heads = {c[3][0] for c in clauses}
        level = dict.fromkeys(heads, 0)
        for _ in range(len(heads) + 1):
            moved = False
            for _rid, pos, neg, head in clauses:
                need = max([level[a[0]] for a in pos if a[0] in heads] + [level[a[0]] + 1 for a in neg if a[0] in heads] + [0])
                if need > level[head[0]]:
                    level[head[0]], moved = need, True
            if not moved:
                return [[c for c in clauses if level[c[3][0]] == n] for n in range(max(level.values(), default=0) + 1)]
        raise OntologyError("rules depend on their own exceptions in a circle")

    def infer(self, facts, types, off=(), extra=()):
        """Runs the rules to a fixed point. Returns {derived fact: (rule id, [facts used], [absent facts])}."""
        base = set(facts) | {("type", n, c) for n, c in types.items()}
        base |= {("type", n, a) for n, c in types.items() for a in self.above[c] if a in ("Product", "Assembly", "Material")}
        base |= {("subclass", c, p) for c, ps in self.parents.items() for p in ps}
        index = defaultdict(set)
        for f in base:
            index[f[0]].add(f)
        proofs = {}
        clauses = [(rid, *c) for rid, r in self.rules.items() if rid not in off for c in r["clauses"]] + list(extra)
        for layer in self._layers(clauses):
            grew = True
            while grew:
                grew = False
                for rid, pos, neg, head in layer:
                    for env, used in list(self._match(pos, {}, [], index)):
                        new = self._fill(head, env)
                        if new in proofs or new in base:
                            continue
                        absent = [self._fill(a, env) for a in neg]
                        if any(self._present(a, index) for a in absent):
                            continue
                        proofs[new] = (rid, used, absent)
                        index[new[0]].add(new)
                        grew = True
        return proofs

    @staticmethod
    def _present(a, index):
        return a in index[a[0]] or "*" in a and any(all(x in ("*", y) for x, y in zip(a, f)) for f in index[a[0]])

    def _fill(self, atom, env):
        return (atom[0], *[env[x] if is_var(x) else self.today if x == "@today" else x for x in atom[1:]])

    def _match(self, atoms, env, used, index):
        if not atoms:
            yield env, used
            return
        a, rest = atoms[0], atoms[1:]
        if a[0] in ("<", ">", "!="):
            x, y = self._fill(a, env)[1:]
            if x < y if a[0] == "<" else x > y if a[0] == ">" else x != y:
                yield from self._match(rest, env, used, index)
            return
        for f in sorted(index[a[0]], key=str):  # sorted, so the same proof is found every time
            if len(f) != len(a):
                continue
            e = dict(env)
            for p, v in zip(a[1:], f[1:]):
                if is_var(p):
                    if e.setdefault(p, v) != v:
                        break
                elif p != "*" and str(p) != str(v):
                    break
            else:
                yield from self._match(rest, e, [*used, f], index)

    def ask(self, query, facts, types, off=()):
        """query: {select: '?x' or None, if: [...], unless: [...]}. Returns (answers, proofs)."""
        head = ("answer", *([query["select"]] if query.get("select") else []))
        extra = [("question", [parse_atom(a) for a in query["if"]], [parse_atom(a) for a in query.get("unless") or []], head)]
        proofs = self.infer(facts, types, off, extra)
        hits = {f: p for f, p in proofs.items() if f[0] == "answer"}
        if not query.get("select"):
            return (["yes"] if hits else ["no"]), hits
        return sorted(str(f[1]) for f in hits), hits


def explain(fact, proofs, facts, onto, depth=0):
    """The full reason for a fact as a tree, down to the documents."""
    node = dict(fact=list(fact), says=onto.say(fact))
    if fact in proofs and depth < 12:
        rid, used, absent = proofs[fact]
        node["rule"] = rid
        node["because"] = [explain(u, proofs, facts, onto, depth + 1) for u in used]
        node["and_not"] = [onto.say(a) for a in absent]
    elif fact in facts:
        node["sources"] = facts[fact]
    else:
        node["ontology"] = True
    return node


def leaves(node):
    if "because" not in node:
        return [node]
    return [x for b in node["because"] for x in leaves(b)]
