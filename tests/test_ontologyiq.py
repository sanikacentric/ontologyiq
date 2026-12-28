import json
import random
import unittest

import yaml

from ontologyiq import app, claude
from ontologyiq.documents import Search, locate, passages
from ontologyiq.engine import Ontology, OntologyError, explain, leaves
from ontologyiq.evaluate import gold, questions, score
from ontologyiq.graph import SHIPPED, Graph, merge_names

TEXT = SHIPPED.read_text(encoding="utf-8")


class Rules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = Graph(text=TEXT)

    def at_risk(self, off=(), add=None):
        facts = dict(self.g.facts) | ({add: [{}]} if add else {})
        return {(f[1], f[3]) for f in self.g.onto.infer(facts, self.g.types, off) if f[0] == "at_risk"}

    def test_every_covered_question_matches_the_hand_written_answer(self):
        for q in questions():
            if q.get("query"):
                self.assertEqual(self.g.ask(q["query"])[0], gold(q), q["id"])

    def test_false_backup_does_not_protect_but_a_real_one_would(self):
        self.assertIn(("Grayfield Chemical", "Lorvik Fire"), self.at_risk())
        self.assertNotIn(("Grayfield Chemical", "Lorvik Fire"), self.at_risk(add=("approved_for", "Brightpoint Polymers", "RX-9", "TP-300")))

    def test_an_ended_disruption_has_no_effect(self):
        self.assertFalse([f for f in self.g.infer() if "Quayle Flood" in f and f[0] in ("stopped", "exposed", "at_risk")])

    def test_rule_order_does_not_change_the_result(self):
        want, d = set(self.g.infer()), yaml.safe_load(TEXT)
        for seed in range(5):
            items = list(d["rules"].items())
            random.Random(seed).shuffle(items)
            self.assertEqual(set(Ontology(yaml.safe_dump({**d, "rules": dict(items)}, sort_keys=False)).infer(self.g.facts, self.g.types)), want)

    def test_every_proof_ends_in_real_quotes(self):
        docs, proofs = {d["doc"]: d for d in self.g.docs}, self.g.infer()
        for f in proofs:
            for leaf in leaves(explain(f, proofs, self.g.facts, self.g.onto)):
                self.assertTrue(leaf.get("sources") or leaf.get("ontology"), leaf)
                for s in leaf.get("sources", []):
                    self.assertIsNotNone(locate(docs[s["doc"]], s["quote"]))

    def test_every_questions_extra_evidence_is_in_its_document(self):
        docs = {d["doc"]: d for d in self.g.docs}
        for q in questions():
            for n in q.get("needs", []):
                doc, quote = n.split(": ", 1)
                self.assertIsNotNone(locate(docs[doc], quote), n)


class Constraints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = Graph(text=TEXT)

    def test_bad_facts_are_refused(self):
        verdicts = [app.check(self.g, f)["allowed"] for f in app.TRY]
        self.assertEqual(verdicts, [False] * 6 + [True])

    def test_newest_value_wins(self):
        self.assertIn(("stock_weeks", "MA-1", 2), self.g.facts)
        self.assertEqual(self.g.held[0]["fact"], ["stock_weeks", "MA-1", 9])

    def test_disjoint_classes(self):
        types, _, held = self.g.onto.validate([], [dict(name="X", type="Supplier"), dict(name="X", type="Customer")])
        self.assertEqual((types, len(held)), ({}, 1))

    def test_more_specific_class_wins(self):
        self.assertEqual(self.g.onto.validate([], [dict(name="X", type="Material"), dict(name="X", type="Fluoropolymer")])[0], {"X": "Fluoropolymer"})

    def test_broken_ontologies_are_refused(self):
        for old, new in (("Metal: Material", "Metal: Stuff"), ("Organization:\n", "Organization: Supplier\n"), ('then: "is_a(?x, ?d)"}', 'then: "is_a(?x, ?zz)"}'),
                         ('"exposed(?p, ?m, ?d)"], then', '"nonsense(?p, ?m, ?d)"], then'), ('unless: ["has_second_source(?m)"]', 'unless: ["single_sourced(?m, ?s)"]')):
            self.assertIn(old, TEXT)
            with self.assertRaises(OntologyError, msg=new):
                Ontology(TEXT.replace(old, new, 1))


class ClaudeSteps(unittest.TestCase):
    def test_no_call_when_an_api_key_is_set(self):
        import os
        from unittest import mock
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "x"}), mock.patch("subprocess.run") as run:
            with self.assertRaises(claude.ClaudeUnavailable):
                claude.ask("a prompt nobody has asked")
            run.assert_not_called()

    def test_graph_and_ontology_get_the_same_stated_facts(self):
        g = Graph(text=TEXT)
        s = Search(passages(g.docs))
        self.assertTrue(claude.material("ontology", "x", g, s).startswith(claude.material("graph", "x", g, s)))

    def test_scoring(self):
        q = dict(answer=["TP-100", "TP-200"])
        self.assertTrue(score(q, dict(answer=["TP-200", "TP-100"]))["correct"])
        self.assertEqual(score(q, dict(answer=["TP-100", "TP-300"])), dict(correct=False, missing=["TP-200"], wrong=["TP-300"]))
        self.assertFalse(score(dict(not_stated=True), dict(status="answered", answer=["9"]))["correct"])

    def test_short_and_full_names_are_joined(self):
        e, f = merge_names([dict(name="Solvane", type="Supplier"), dict(name="Solvane Chemicals", type="Supplier")], [dict(fact=["supplies", "Solvane", "RX-9"])])
        self.assertEqual((e[0]["name"], f[0]["fact"][1]), ("Solvane Chemicals",) * 2)


if __name__ == "__main__":
    unittest.main()
