#!/usr/bin/env python3
"""Cross-check report counts from the saved CSVs without using PostgreSQL."""
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path


def check():
    folder = Path(__file__).resolve().parent / "inputs"
    manifest = json.loads((folder / "manifest.json").read_text())
    for name, expected in manifest["input_projections"].items():
        with (folder / name).open("rb") as f:
            assert hashlib.file_digest(f, "sha256").hexdigest() == expected, name

    def read(name):
        with (folder / (name + ".csv")).open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))

    a = read("authorship")
    p = read("publication")
    r = read("researcher")
    w = read("award_evidence")
    ids = read("identifier")
    a_by_oid = {row["occurrence_id"]: row for row in a}
    direct = [row for row in a if row["direct_funding"] == "true"]
    award_links = defaultdict(set)
    for row in w:
        award_links[row["occurrence_id"]].add(row["project_id"])
    authors_with_id = {a_by_oid[row["occurrence_id"]]["author_id"] for row in ids}
    flagged_affiliation = {row["author_id"] for row in a
                           if row["affiliation_used"] == "true" and row["affiliation"]}
    direct_researchers = {row["author_id"] for row in direct}
    pairs = {(row["author_id"], row["article_id"]) for row in a}
    coverage = Counter()
    for row in r:
        aid = row["author_id"]
        coverage["recorded_identifier" if aid in authors_with_id else
                 "flagged_affiliation_only" if aid in flagged_affiliation else "neither"] += 1
    assert len({row["article_id"] for row in p}) == len({row["doi"] for row in p}) == len(p)
    assert len(a_by_oid) == len(a) == len(pairs)
    assert all(row["direct_funding"] == "true" for row in
               (a_by_oid[oid] for oid in award_links))
    actual = {
        "researcher_keys": len(r),
        "publication_dois": len(p),
        "authorship_rows": len(a),
        "keys_with_direct_occurrence": len(direct_researchers),
        "direct_occurrences": len(direct),
        "articles_with_direct_occurrence": len({row["article_id"] for row in direct}),
        "articles_with_no_direct_occurrence": len(p) - len({row["article_id"] for row in direct}),
        "joined_direct_rows": sum(max(1, len(award_links[row["occurrence_id"]]))
                                  for row in direct),
        "paper_award_links": len({(a_by_oid[row["occurrence_id"]]["article_id"], row["project_id"])
                                 for row in w}),
        **coverage,
    }
    expected = dict(researcher_keys=2505, publication_dois=32984, authorship_rows=48236,
                    keys_with_direct_occurrence=2490, direct_occurrences=4363,
                    articles_with_direct_occurrence=898, articles_with_no_direct_occurrence=32086,
                    joined_direct_rows=4462, paper_award_links=903,
                    recorded_identifier=2383, flagged_affiliation_only=122)
    assert actual == expected, actual
    print(json.dumps({"status": "PASS", "checks": actual}, indent=2))


if __name__ == "__main__":
    check()
