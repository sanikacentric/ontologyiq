"""Reads PDF, Excel and text files, cuts them into passages, and finds passages for a question."""
import math
import re
from collections import Counter
from pathlib import Path

import openpyxl
import pypdf

squash = lambda s: re.sub(r"\s+", " ", s).strip()
words = lambda s: re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", s.lower())
STOP = set("a an the is are was of for from to in on at by and or do does which who what how many will be that this it its with as".split())


def read(path):
    """One document: {doc, date, parts: [{where, text}]}. Text keeps the file's own words."""
    path, parts = Path(path), []
    if path.suffix == ".pdf":
        for i, page in enumerate(pypdf.PdfReader(str(path)).pages, 1):
            parts.append(dict(where=f"page {i}", text=squash(page.extract_text())))
    elif path.suffix == ".xlsx":
        for ws in openpyxl.load_workbook(path, read_only=True, data_only=True):
            rows = list(ws.iter_rows(values_only=True))
            for i, r in enumerate(rows[1:], 2):
                parts.append(dict(where=f"{ws.title} row {i}", text="; ".join(f"{h}: {v}" for h, v in zip(rows[0], r) if v is not None)))
    else:
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip():
                parts.append(dict(where=f"line {i}", text=squash(line)))
    whole = " ".join(p["text"] for p in parts)
    m = re.search(r"Date: (\d{4}-\d\d-\d\d)|Counted on: (\d{4}-\d\d-\d\d)", whole)
    return dict(doc=path.name, date=(m[1] or m[2]) if m else "", parts=parts)


def read_all(folder):
    return [read(p) for p in sorted(Path(folder).iterdir()) if p.suffix in (".pdf", ".xlsx", ".txt")]


def locate(doc, quote):
    """Where a quote appears word for word in a document, or None."""
    q = squash(quote).rstrip(".")
    return next((p["where"] for p in doc["parts"] if q and q in p["text"]), None)


def passages(docs, size=70):
    """Passages of about `size` words. A PDF is split at sentences, Excel at rows, text at lines."""
    out = []
    for d in docs:
        units = [s for p in d["parts"] for s in (re.split(r"(?<=[.:]) (?=[A-Z])", p["text"]) if d["doc"].endswith(".pdf") else [p["text"]])]
        buf = []
        for u in units:
            if buf and sum(len(b.split()) for b in buf) + len(u.split()) > size:
                out.append(dict(doc=d["doc"], text=" ".join(buf)))
                buf = []
            buf.append(u)
        if buf:
            out.append(dict(doc=d["doc"], text=" ".join(buf)))
    return out


class Search:
    """BM25 keyword search. If sentence-transformers is installed, meaning-based search can be blended in."""

    def __init__(self, items, dense=False):
        self.items = items
        self.tf = [Counter(w for w in words(i["doc"].replace("_", " ") + " " + i["text"]) if w not in STOP) for i in items]
        self.df = Counter(w for t in self.tf for w in t)
        self.avg = sum(sum(t.values()) for t in self.tf) / len(self.tf)
        self.model = None
        if dense:
            from sentence_transformers import SentenceTransformer
            self.model = SentenceTransformer("all-MiniLM-L6-v2")
            self.vec = self.model.encode([i["text"] for i in items], normalize_embeddings=True)

    def top(self, question, k):
        q, n = [w for w in words(question) if w not in STOP], len(self.items)
        def bm25(t):
            size = sum(t.values())
            return sum(math.log(1 + (n - self.df[w] + .5) / (self.df[w] + .5)) * t[w] * 2.2 / (t[w] + 1.2 * (.25 + .75 * size / self.avg)) for w in q if w in t)
        order = sorted(range(n), key=lambda i: -bm25(self.tf[i]))
        if self.model:  # reciprocal rank fusion of the two orders
            sim = self.vec @ self.model.encode([question], normalize_embeddings=True)[0]
            other = sorted(range(n), key=lambda i: -sim[i])
            rank = {i: 1 / (60 + order.index(i)) + 1 / (60 + other.index(i)) for i in range(n)}
            order = sorted(range(n), key=lambda i: -rank[i])
        return [self.items[i] for i in order[:k]]
