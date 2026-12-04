"""
Metrics:

- nDCG@k
- Precision@k
- Recall@k

Usage:

python index.py build
python evaluation/ndcg.py
python evaluation/ndcg.py --k 1 5 10 --k1 1.2 --b 0.75
python evaluation/ndcg.py --include-missing (keeps unreachable articles in the scoring)
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Sequence


# Environment Setup
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bm25 import bm25_rank
from index import DEFAULT_INDEX, InvertedIndex, resolve_tokenizer

DEFAULT_CASES = Path(__file__).with_name("test_cases.json")
DEFAULT_KS = (5, 10)

SearchFn = Callable[[str, int], "list[str]"]


@dataclass(frozen=True)
class TestCase:
    query: str
    relevant: Mapping[str, int]


def load_test_cases(path: str | Path = DEFAULT_CASES) -> list[TestCase]:
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    cases = []
    for number, item in enumerate(raw, start=1):
        query, relevant = item.get("query"), item.get("relevant")
        if (
            not isinstance(query, str)
            or not query.strip()
            or not isinstance(relevant, dict)
            or not any(grade > 0 for grade in relevant.values())
        ):
            raise ValueError(
                f"{path}: test case {number} needs a query and at least one "
                "article with a positive grade"
            )
        cases.append(TestCase(query, relevant))
    return cases


# Formulas
def dcg_at_k(gains: Sequence[float], k: int) -> float:
    return sum(gain / math.log2(rank + 1) for rank, gain in enumerate(gains[:k], start=1))


def ndcg_at_k(ranking: Sequence[str], grades: Mapping[str, float], k: int) -> float:
    ideal = dcg_at_k(sorted(grades.values(), reverse=True), k)
    if ideal <= 0:
        raise ValueError("nDCG is undefined without a relevant article")
    return dcg_at_k([grades.get(title, 0) for title in ranking], k) / ideal


def _hits(ranking: Sequence[str], grades: Mapping[str, float], k: int) -> int:
    return sum(1 for title in ranking[:k] if grades.get(title, 0) > 0)


def precision_at_k(ranking: Sequence[str], grades: Mapping[str, float], k: int) -> float:
    return _hits(ranking, grades, k) / k


def recall_at_k(ranking: Sequence[str], grades: Mapping[str, float], k: int) -> float:
    relevant = sum(1 for grade in grades.values() if grade > 0)
    if relevant == 0:
        raise ValueError("Recall is undefined without a relevant article")
    return _hits(ranking, grades, k) / relevant


METRICS = {"nDCG": ndcg_at_k, "P": precision_at_k, "R": recall_at_k}


#Evaulation
def score_case(case: TestCase, ranking: Sequence[str], ks: Sequence[int]) -> dict[str, float]:
    grades = {title.casefold(): grade for title, grade in case.relevant.items()}
    ranked = [title.casefold() for title in ranking]
    return {
        f"{name}@{k}": metric(ranked, grades, k)
        for name, metric in METRICS.items()
        for k in ks
    }


def evaluate(
    cases: Sequence[TestCase], search: SearchFn, ks: Sequence[int]
) -> list[dict[str, float]]:
    depth = max(ks)
    return [score_case(case, search(case.query, depth), ks) for case in cases]


def bm25_search(index: InvertedIndex, k1: float, b: float) -> SearchFn:
    tokenize = resolve_tokenizer(index.metadata.get("tokenizer", "basic"))

    def search(query: str, depth: int) -> list[str]:
        ranked = bm25_rank(tokenize(query), index, k1=k1, b=b, top_k=depth)
        return [index.doc_info(doc_id)["title"] for doc_id, _ in ranked]

    return search


def drop_missing(
    cases: Sequence[TestCase], indexed: set[str]
) -> tuple[list[TestCase], list[str]]:
    kept, skipped = [], []
    for case in cases:
        relevant = {t: g for t, g in case.relevant.items() if t.casefold() in indexed}
        if any(grade > 0 for grade in relevant.values()):
            kept.append(TestCase(case.query, relevant))
        else:
            skipped.append(case.query)
    return kept, skipped


def print_table(cases: Sequence[TestCase], rows: Sequence[dict[str, float]]) -> None:
    columns = list(rows[0])
    width = 44
    header = f"{'Query':<{width}}" + "".join(f"{c:>9}" for c in columns)
    print(header)
    print("-" * len(header))
    for case, row in zip(cases, rows):
        query = case.query if len(case.query) <= width - 2 else case.query[: width - 5] + "..."
        print(f"{query:<{width}}" + "".join(f"{row[c]:9.3f}" for c in columns))
    print("-" * len(header))
    means = {c: sum(row[c] for row in rows) / len(rows) for c in columns}
    label = f"Mean ({len(rows)} queries)"
    print(f"{label:<{width}}" + "".join(f"{means[c]:9.3f}" for c in columns))


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate WikiFind's BM25 search with nDCG@k, Precision@k and Recall@k."
    )
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES, help="Test cases JSON file.")
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX, help="Index saved by index.py build.")
    parser.add_argument("--k", type=int, nargs="+", default=list(DEFAULT_KS), metavar="K",
                        help="Rank cutoffs (default: 5 10).")
    parser.add_argument("--k1", type=float, default=0.9, help="BM25 k1 (default: 0.9).")
    parser.add_argument("--b", type=float, default=1.0, help="BM25 b (default: 1.0).")
    parser.add_argument("--include-missing", action="store_true",
                        help="Count judged articles missing from the index as relevant but unretrieved.")
    args = parser.parse_args(argv)

    ks = sorted(set(args.k))
    if ks[0] < 1:
        parser.error("--k values must be at least 1")
    if not args.index.exists():
        parser.exit(1, f"Index not found at {args.index}. Run python index.py build first.\n")

    index = InvertedIndex.load(args.index)
    cases = load_test_cases(args.cases)

    indexed = {index.doc_info(doc_id)["title"].casefold() for doc_id in index.doc_ids()}
    missing = list(dict.fromkeys(
        title for case in cases for title in case.relevant if title.casefold() not in indexed
    ))

    print(f"Documents: {index.num_docs} | Test cases: {len(cases)} | BM25 k1={args.k1}, b={args.b}")
    if missing:
        effect = (
            "counted as relevant but unretrieved"
            if args.include_missing
            else "excluded (--include-missing counts them)"
        )
        print(f"\n{len(missing)} judged articles are not in the index, {effect}:")
        print("  " + ", ".join(missing))

    if not args.include_missing:
        cases, skipped = drop_missing(cases, indexed)
        if skipped:
            print(f"\nSkipped {len(skipped)} queries with no relevant article in the index:")
            for query in skipped:
                print(f"  {query}")
        if not cases:
            parser.exit(1, "\nNo test case has a relevant article in the index.\n")

    rows = evaluate(cases, bm25_search(index, args.k1, args.b), ks)
    print()
    print_table(cases, rows)


if __name__ == "__main__":
    main()
