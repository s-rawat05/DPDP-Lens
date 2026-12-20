"""Deterministic lexical relevance over clauses.

* `bm25`: length-normalised BM25 in [0, 1) - ranks short, specific clauses above long ones that
  merely mention the same words.
* `coverage`: IDF-weighted share of the query's content words found in a clause - used by Ask Lens
  to refuse questions the Act/Rules do not talk about.

The small expansion table maps everyday words to vocabulary the official text uses ("user" ->
"Data Principal"); it adds no legal content.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from app.ask.textnorm import word_tokens

STOPWORDS = frozenset("""
a an the of to in on at by for from with without into onto about as and or nor but if then than
is are was were be been being am do does did done doing have has had having will would shall should
can could may might must need needs i me my mine we us our ours you your yours he she it its they
them their this that these those there here what which who whom whose when where why how any all
some each every such other own same so too very just also not no yes only please tell explain say
says said under per via within upon whether s t get gets got make makes made give gives given
after before during while one ones someone something thing things ok okay want wants like
""".split())

IRREGULAR = {
    "children": "child", "parental": "parent", "withdrawal": "withdraw", "withdrawn": "withdraw",
    "withdrew": "withdraw", "erasure": "erase", "deletion": "delete", "notification": "notify",
    "notified": "notify", "penalties": "penalty", "data": "data", "kids": "kid", "minors": "minor",
}

# everyday word -> words used in the official text (stemmed when the module loads)
_RAW_EXPANSIONS = {
    "user": ["principal"], "customer": ["principal"], "individual": ["principal"], "people": ["principal"],
    "participant": ["principal"], "applicant": ["principal"], "student": ["child", "principal"],
    "company": ["fiduciary"], "organisation": ["fiduciary"], "organization": ["fiduciary"],
    "business": ["fiduciary"], "college": ["fiduciary", "educational"], "school": ["educational"],
    "minor": ["child"], "kid": ["child"], "age": ["child", "adult"],
    "delete": ["erase"], "remove": ["erase"], "retain": ["retention", "erase"], "keep": ["retention", "erase"],
    "store": ["retention"], "revoke": ["withdraw"], "cancel": ["withdraw"], "leak": ["breach"],
    "hack": ["breach"], "complain": ["complaint", "grievance"], "complaint": ["grievance"],
    "grievance": ["complaint"], "fine": ["penalty"], "punish": ["penalty"], "penalty": ["crore"],
    "privacy": ["notice", "consent"], "policy": ["notice"], "dpo": ["officer"], "parent": ["guardian"],
    "guardian": ["parent"], "timeline": ["period", "days"], "deadline": ["period", "days"],
    "respond": ["responding"], "reply": ["respond"], "abroad": ["outside"], "foreign": ["outside"],
    "hindi": ["language", "eighth"], "translation": ["language"], "language": ["eighth"],
    "safety": ["safety", "security"], "secure": ["security", "safeguards"], "protect": ["safeguards"],
    "paper": ["non-digital", "digitised"], "offline": ["non-digital"], "form": ["collected"],
    "start": ["force"], "begin": ["force"], "effective": ["force"], "long": ["period"],
    "duration": ["period"], "ads": ["advertising", "advertisement"], "advert": ["advertising", "advertisement"],
    "marketing": ["advertising"], "track": ["tracking", "monitoring"],
}

K1 = 1.2
B = 0.75
EXPANSION_WEIGHT = 0.8


def stem(word: str) -> str:
    w = IRREGULAR.get(word, word)
    if len(w) <= 4 or w.isdigit():
        return w
    for suffix, repl in (("ies", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("s", "")):
        if w.endswith(suffix) and not w.endswith("ss") and len(w) - len(suffix) >= 3:
            w = w[: -len(suffix)] + repl
            break
    if w.endswith("e") and len(w) > 4:
        w = w[:-1]
    return w


def terms(text: str) -> list[str]:
    """Stemmed content words, in order."""
    return [stem(t) for t in word_tokens(text) if t not in STOPWORDS and len(t) > 1]


EXPANSIONS: dict[str, tuple[str, ...]] = {}
for _k, _vs in _RAW_EXPANSIONS.items():
    for _key in {stem(t) for t in word_tokens(_k)}:
        EXPANSIONS[_key] = tuple(dict.fromkeys(s for v in _vs for s in terms(v) if s != _key))


@dataclass(frozen=True)
class LexicalIndex:
    tfs: tuple[Counter[str], ...]
    lengths: tuple[int, ...]
    avg_len: float
    idf: dict[str, float]
    unknown_idf: float  # weight of words that never occur in the clauses (corpus-average IDF)

    @classmethod
    def build(cls, docs: Sequence[str]) -> LexicalIndex:
        tfs = tuple(Counter(terms(d)) for d in docs)
        df: Counter[str] = Counter()
        for tf in tfs:
            df.update(tf.keys())
        n = len(docs)
        idf = {t: math.log((n + 1) / (c + 0.5)) for t, c in df.items()}
        lengths = tuple(sum(tf.values()) for tf in tfs)
        unknown = sum(idf.values()) / len(idf) if idf else 1.0
        return cls(tfs, lengths, (sum(lengths) / n) if n else 1.0, idf, unknown)

    def weight(self, term: str) -> float:
        return self.idf.get(term, self.unknown_idf)

    def _tf(self, term: str, doc: int) -> float:
        tf = self.tfs[doc]
        best_exp = max((tf.get(x, 0) for x in EXPANSIONS.get(term, ())), default=0)
        return tf.get(term, 0) + EXPANSION_WEIGHT * best_exp

    def coverage(self, query_terms: Iterable[str], doc: int) -> float:
        """Share of the query's IDF mass found in clause `doc` (0..1)."""
        q = list(dict.fromkeys(query_terms))
        total = sum(self.weight(t) for t in q)
        if total <= 0:
            return 0.0
        return sum(self.weight(t) for t in q if self._tf(t, doc) > 0) / total

    def bm25(self, query_terms: Iterable[str], doc: int) -> float:
        """BM25 normalised by its maximum for this query (0..1)."""
        q = list(dict.fromkeys(query_terms))
        total = sum(self.weight(t) for t in q)
        if total <= 0:
            return 0.0
        norm = K1 * (1 - B + B * self.lengths[doc] / self.avg_len)
        score = 0.0
        for t in q:
            tf = self._tf(t, doc)
            if tf > 0:
                score += self.weight(t) * tf / (tf + norm)
        return score / total
