# OntologyIQ

**From Structured Knowledge to Intelligent Reasoning.**

Ontology-driven AI reasoning with Claude, executable domain rules, knowledge graphs, multi-hop inference and
explainable intelligence.

## ▶ [Open the interactive demo](https://sanikacentric.github.io/ontologyiq/)

It runs in your browser. No installation, account or API key.

[![OntologyIQ showing why Grayfield Chemical is at risk](docs/screenshot.png)](https://sanikacentric.github.io/ontologyiq/)

## Why this project

A supplier's plant catches fire. Which customers are affected?

- A fire notice names the plant.
- A supply agreement says which resin is made there.
- A parts list says which seal kit uses that resin, and which pump uses that kit.
- An order book says who bought the pump.

Each document holds one piece, and none states the answer. OntologyIQ explores how an ontology lets an AI agent join
those pieces, work out the conclusion, and show every step behind it.

## What ontology engineering is

Ontology engineering means writing down how a domain works, in a form that both people and software can use.

| Part | What it says | Example here |
|---|---|---|
| Classes | What things are | RX-9 is a fluoropolymer, which is a persistent fluorinated substance |
| Relations | How things connect | A supplier supplies a material |
| Constraints | What is valid | A customer buys a product, not a site |
| Rules | What follows | A pump that includes a stopped material is exposed, unless stock or a backup covers it |

The first three organize knowledge. Rules let an agent reason with it.

## Architecture and workflow

```mermaid
flowchart TD
    D["Documents<br/>PDF, Excel, text"] --> X["Extract facts with Claude<br/>each fact keeps its quote"]
    O["Ontology<br/>classes, relations, constraints, rules"] --> X
    O --> C
    X --> C{"Check each fact"}
    C -->|breaks a constraint| H["Held, with a reason"]
    C -->|valid| G["Knowledge graph"]
    G --> R["Run the rules<br/>until nothing new follows"]
    O --> R
    R --> A["Answers with rules,<br/>facts and source lines"]
```

Claude handles language. Plain code runs the rules, so the same facts always give the same conclusions.

The demo and the measured results use 74 reference facts written by hand from the documents. Extraction with Claude is
built, and its quality has not been scored yet.

| Part | File |
|---|---|
| Ontology | [`ontology/supply_chain.yaml`](ontology/supply_chain.yaml) |
| Checks and rule engine | [`ontologyiq/engine.py`](ontologyiq/engine.py) |
| Building the graph | [`ontologyiq/graph.py`](ontologyiq/graph.py) |
| Reading documents, keyword search | [`ontologyiq/documents.py`](ontologyiq/documents.py) |
| Steps that use Claude | [`ontologyiq/claude.py`](ontologyiq/claude.py) |
| Evaluation | [`ontologyiq/evaluate.py`](ontologyiq/evaluate.py) |
| App and page | [`ontologyiq/app.py`](ontologyiq/app.py), [`ontologyiq/page.html`](ontologyiq/page.html) |

## Use case: a supply chain disruption

Tarnwick Pumps is a fictional manufacturer with 23 synthetic documents. This is how the engine reaches one conclusion:

```mermaid
flowchart LR
    F["Lorvik Fire"] -->|affects| P["Lorvik Plant"]
    S["Solvane Chemicals"] -->|makes RX-9 at| P
    K["Seal Kit SK-4"] -->|contains| M["RX-9"]
    T["TP-300 pump"] -->|contains| K
    S -->|supplies| M
    B["Grayfield Chemical"] -->|buys| T
    F -.->|derived: at risk| B
```

An approved backup supplier exists for RX-9 in this pump. A site visit note shows that it makes the resin at the same
plant, so the ontology reports that the backup would not help.

**Try it in the demo**

1. Switch off **Stock outlasts the outage**. Three more customers appear at risk from the fire.
2. Switch on the **what if**. One more approved backup clears Grayfield Chemical of the fire risk.
3. Click a source line under **Why** to see it in its document.

## Ontology schema and rules

The ontology is one readable YAML file with 17 classes, 14 relations and 11 rules.

```yaml
classes:
  Material: Item
  Fluoropolymer: [Polymer, PersistentFluorinatedSubstance]

relations:
  buys:        {args: [Customer, Product]}
  stock_weeks: {args: [Material, number], one: true, min: 0}   # one value; the newest source wins

rules:
  product_exposed:
    clauses:
      - if: ["includes(?p, ?m)", "type(?p, Product)", "supplies(?s, ?m)", "stopped(?m, ?s, ?d)"]
        unless: ["covered(?m, ?d)", "has_backup(?p, ?m, ?d)"]
        then: "exposed(?p, ?m, ?d)"
```

| Rule | What it works out |
|---|---|
| Parts inside parts | Everything a product includes, at any depth |
| Class inheritance | Every class a thing belongs to |
| A stopped site stops its materials | What a supplier cannot ship during a disruption |
| Stock outlasts the outage | When stock covers the gap (exception) |
| A working approved backup | When a backup covers the gap (exception) |
| Product exposed | Products with an uncovered gap |
| Customer at risk | Customers who buy an exposed product |
| False backup | Backups stopped by the same disruption |
| Restricted sale | Products a regional restriction reaches |
| Certificate gap | Suppliers whose certificate has lapsed |
| Single source | Materials with one supplier and no backup |

## Graph and reasoning

- **Constraints:** value types, one-value-only relations, no loops, allowed ranges and classes that exclude each other. A
  fact is held with a reason if it breaks one, or if its quote is not in its document.
- **Multi-hop inference:** rules build on each other's conclusions until nothing new follows.
- **Exceptions:** an `unless` is tested only after everything it depends on is final, so rule order does not matter.
  Circular exceptions are refused.
- **Explanations:** every derived fact keeps its proof, down to the document line.
- **Switches:** turn rules on and off and see what each one contributes.
- **Ontology editing (local app):** change classes, relations or rules. A broken file is refused with a reason.

## Evaluation status

| Evaluation | Status |
|---|---|
| Rule engine against hand-written answers | ✅ Completed, no model used |
| Contribution of each rule | ✅ Completed, no model used |
| Evidence found by one keyword search | ✅ Completed, no model used |
| Prompt size of each approach | ✅ Completed, no model used |
| Quality of facts extracted by Claude | ⏳ Pending |
| Claude's answers: RAG, graph, graph with rules, all documents | ⏳ Pending |
| Meaning-based search (`--dense`) | ⏳ Pending |

**No Claude accuracy score exists yet, so these results do not say which approach answers best.**

### Completed results

Produced by `python -m ontologyiq measure`. Full output: [`results/measured.json`](results/measured.json).

| Measure | Result |
|---|---|
| Facts derived from 74 stated facts | 100 |
| Hand-written answers matched, for questions the ontology covers | 18 of 18 |
| Answerable questions outside the ontology | 2 of 20 |
| Documents joined for each "customer at risk" conclusion | 4 |

The rules and the questions come from the same policy document. 18 of 18 shows that the engine works as designed. It is
not a comparison with other approaches.

**Questions where one keyword search found every line needed**

| Passages returned (of 27) | Lookup | Multi-hop | Rules |
|---:|---:|---:|---:|
| 6 | 7 of 7 | 0 of 5 | 0 of 8 |
| 12 | 7 of 7 | 1 of 5 | 2 of 8 |
| 20 | 7 of 7 | 3 of 5 | 5 of 8 |

**Covered questions (of 18) that change when one rule is off**

| Rule | Questions |
|---|---:|
| Parts inside parts | 9 |
| A stopped site stops its materials | 4 |
| Stock outlasts the outage; a working approved backup; product exposed | 3 each |
| Customer at risk | 2 |
| Class inheritance; false backup; restricted sale; certificate gap; single source | 1 each |

**Average words sent to Claude per question**

| RAG | Graph | All documents | Graph with rules |
|---:|---:|---:|---:|
| 298 | 756 | 1,247 | 2,205 |

## Install and run

Python 3.10 or later. No database, Docker or API key.

```bash
git clone https://github.com/sanikacentric/ontologyiq.git
cd ontologyiq
pip install -r requirements.txt
python -m ontologyiq app          # then open http://localhost:8765
```

```bash
python -m unittest discover -s tests    # tests
python -m ontologyiq measure            # repeat the completed evaluation
python -m ontologyiq export             # rebuild the demo page in docs/
```

### Run the Claude steps

These need [Claude Code](https://docs.claude.com/en/docs/claude-code/overview), signed in with a Claude plan.

```bash
python -m ontologyiq draft              # Claude drafts an ontology to review       1 call
python -m ontologyiq extract            # Claude extracts facts                    23 calls
python -m ontologyiq app --facts claude # explore the extracted graph
python -m ontologyiq compare            # 24 questions, four approaches            96 calls
```

Calls use your plan's normal limits. The steps stop if an Anthropic API key is set, so nothing is billed to one. Replies
are saved in `results/replies` and reused. Set `ONTOLOGYIQ_MODEL` to change the model (default `sonnet`).

## Current limitations

- **The Claude steps have only been tested with a stand-in program** that returns fixed replies. That checks the code,
  not the quality.
- **The document set is small.** At about 1,250 words, Claude can read all of it at once, which may be the better choice
  at this size.
- **The RAG baseline is one keyword search.** Meaning-based or repeated search could find more. Finding all the evidence
  is also not the same as answering well.
- **One author wrote the documents, questions and rules.** They need an independent review.
- **A missing fact can mislead a rule.** `unless` means "the graph does not show it".
- **The public demo is read-only.** Editing the ontology and asking Claude need the local app.

## Acknowledgments

- [ontology-anything](https://github.com/gogoymh/ontology-anything) by Minhyeong Yu inspired this project with its careful
  work on turning files into facts with clear sources. OntologyIQ is written separately and uses none of its code. It
  explores the step after extraction: rules, inference and explanation.
- [ontology-rag-lab](https://github.com/MinKuanIsHere/ontology-rag-lab), an open comparison of RAG, graph and ontology
  pipelines, informed the evaluation design.
- [Park, Jeon, Lee and Kim (EMNLP 2026)](https://aclanthology.org/2026.emnlp-main.1456.pdf), on ontology-based knowledge
  graphs for industrial standards.
- Built with [pypdf](https://github.com/py-pdf/pypdf), [openpyxl](https://openpyxl.readthedocs.io/),
  [PyYAML](https://pyyaml.org/) and [ReportLab](https://www.reportlab.com/).

Developed with AI assistance (Claude). This is an independent personal project, not affiliated with or endorsed by
Anthropic. All companies, people and data in it are fictional.

## License

[MIT](LICENSE)
