#!/usr/bin/env python3
"""Build a compact, read-only projection of the finalized publication inputs."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path


EMBEDDING = Path("datasets_embeddings/3_datasets_embedding_preparation/2_publication_dataset")
LANDSCAPE = Path("sciencebase_author_article_landscape/2_casc_author_article_landscape"
                 "/outputs/1_latest_casc_publication_dataset")
NAMESPACES = ("orcid", "openalex_id", "semantic_scholar_id", "scopus_id")
AWARD_SOURCE = ("project_start_date", "project_end_date",
                "project_start_year", "project_end_year")


def records(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        yield from csv.DictReader(file)


def index_unique(path, field):
    index = {}
    for row in records(path):
        key = row[field]
        if not key or key in index:
            raise ValueError(f"{path.name}: blank or duplicate {field}: {key!r}")
        index[key] = row
    return index


def file_hash(path, *, omit_bom=False):
    with path.open("rb") as file:
        if omit_bom and file.read(3) != b"\xef\xbb\xbf":
            file.seek(0)
        return hashlib.file_digest(file, "sha256").hexdigest()


def flag(value):
    normalized = value.strip().lower()
    if normalized in ("1", "true"):
        return "true"
    if normalized in ("0", "false"):
        return "false"
    if not normalized:
        return None
    raise ValueError(f"Unrecognized binary flag: {value!r}")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write_csv(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(fields)
        writer.writerows(rows)


def project(root, out):
    sources = {
        "publication": EMBEDDING / "publication_embedding_input.csv",
        "occurrence": EMBEDDING / "publication_occurrence_bridge.csv",
        "publication_audit": EMBEDDING / "publication_dataset_audit.json",
        "identity": LANDSCAPE / "4_casc_author_article_landscape.csv",
        "award": LANDSCAPE / "4_author_publication_project_bridge.csv",
    }
    paths = {name: root / path for name, path in sources.items()}
    digests = {name: file_hash(path) for name, path in paths.items()}
    prior = json.loads(paths["publication_audit"].read_text())
    audit_digests = {}
    for name in ("publication", "occurrence"):
        audit_digests[name] = file_hash(paths[name], omit_bom=True)
        require(audit_digests[name] == prior["output_checksums"][paths[name].name],
                f"{paths[name].name} does not match the final review's recorded hash")

    publications = {}
    for row in records(paths["publication"]):
        key = row["article_id"]
        require(key and key not in publications, f"Invalid article key {key!r}")
        publications[key] = tuple(row[c] for c in
            ("doi", "article_title", "publication_year", "article_journal"))

    occurrences = index_unique(paths["occurrence"], "occurrence_id")
    person_names = {}
    authorship = []
    identifiers = []
    identity_rows = set()
    occurrence_year_differences = 0
    for row in records(paths["identity"]):
        oid = row["occurrence_id"]
        require(oid and oid not in identity_rows, f"Invalid source occurrence {oid!r}")
        identity_rows.add(oid)
        if oid not in occurrences:
            continue
        canonical = occurrences[oid]
        doi, _, year, _ = publications[canonical["article_id"]]
        require(canonical["doi"] == doi, f"Article DOI disagrees for {oid}")
        occurrence_year_differences += canonical["year"] != year
        for col in ("author_id", "publication_id", "source_id", "position", "author"):
            require(row[col] == canonical[col], f"{col} disagrees for {oid}")
        aid = canonical["author_id"]
        require(aid and doi and canonical["publication_id"], f"Missing key for {oid}")
        direct = flag(canonical["direct_funding"])
        require(direct is not None and direct == flag(row["direct_funding"]),
                f"Direct funding disagrees for {oid}")
        person_names.setdefault(aid, Counter())[row["author"]] += 1
        evidence = json.dumps({
            "source_doi": canonical["source_doi_before_correction"],
            "doi_resolution_method": canonical["doi_resolution_method"],
            "landscape_csv_row": canonical["landscape_csv_row"],
            "source_occurrence_year": canonical["year"],
            "funding_evidence_method": row["funding_evidence_method"],
            "identity_match_method": row["combined_identity_match_method"],
        }, ensure_ascii=False, sort_keys=True)
        authorship.append((oid, aid, canonical["article_id"], canonical["publication_id"],
                           row["source_id"], row["author"], row["position"], direct,
                           flag(row["affiliation_used"]), row["author_affiliation"],
                           row["identity_evidence_method"], evidence))
        for namespace in NAMESPACES:
            value = row[namespace].strip()
            if value:
                identifiers.append((oid, namespace, value))
    require(set(occurrences) <= identity_rows, "Some retained occurrences have no identity source")
    require(len(authorship) == prior["counts"]["retained_author_article_occurrences"],
            "Unexpected retained occurrence count")
    require(len(publications) == prior["counts"]["embedding_articles"],
            "Unexpected retained article count")

    award_keys = set()
    award_records = []
    source_award_rows = excluded_award_rows = 0
    for row in records(paths["award"]):
        source_award_rows += 1
        oid = row["occurrence_id"]
        if oid not in occurrences:
            excluded_award_rows += 1
            continue
        canonical = occurrences[oid]
        for col in ("author_id", "publication_id"):
            require(row[col] == canonical[col], f"Award {col} disagrees for {oid}")
        aid = row["project_id"]
        require(aid, f"Award ID blank for {oid}")
        award_keys.add(aid)
        award_records.append((oid, aid, row["casc_region"], row["funding_agency"],
                              row["sciencebase_item_id"], row["sciencebase_parent_id"],
                              row["approved_product_id"], row["project_title"],
                              *(row[c] for c in AWARD_SOURCE),
                              *(flag(row[c]) for c in ("is_pi", "is_co_pi", "is_listed_author")),
                              row["role_evidence_method"], row["funding_evidence_method"]))
    unique_award_records = list(dict.fromkeys(award_records))
    duplicate_award_rows = len(award_records) - len(unique_award_records)

    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "publication.csv", ("article_id", "doi", "title", "year", "journal"),
              ((key, *data) for key, data in publications.items()))
    write_csv(out / "researcher.csv", ("author_id", "display_name"),
              ((key, min(names, key=lambda name: (-names[name], name)))
               for key, names in sorted(person_names.items())))
    write_csv(out / "authorship.csv",
              ("occurrence_id", "author_id", "article_id", "source_publication_id", "source_id",
               "byline_name", "position", "direct_funding", "affiliation_used", "affiliation",
               "identity_method", "provenance"), authorship)
    write_csv(out / "identifier.csv", ("occurrence_id", "namespace", "identifier"), identifiers)
    write_csv(out / "award.csv", ("project_id",), ((aid,) for aid in sorted(award_keys)))
    write_csv(out / "award_evidence.csv",
              ("occurrence_id", "project_id", "region", "funding_agency", "item_id",
               "parent_id", "approved_product_id", "project_title", *AWARD_SOURCE,
               "is_pi", "is_co_pi", "is_listed_author", "role_method", "funding_method"),
              unique_award_records)
    manifest = {
        "sources": {name: {"path": str(path), "sha256": digests[name]}
                    for name, path in sources.items()},
        "final_review_hashes_excluding_utf8_bom": audit_digests,
        "input_projections": {path.name: file_hash(path) for path in sorted(out.glob("*.csv"))},
        "counts": {
            "publications": len(publications), "authorships": len(authorship),
            "researcher_keys": len(person_names), "identifier_observations": len(identifiers),
            "source_identity_rows": len(identity_rows),
            "excluded_identity_rows": len(identity_rows) - len(authorship),
            "source_occurrence_year_differs_from_publication": occurrence_year_differences,
            "source_award_evidence_rows": source_award_rows,
            "excluded_award_evidence_rows": excluded_award_rows,
            "duplicate_award_evidence_rows": duplicate_award_rows,
            "retained_award_evidence_rows": len(unique_award_records),
            "projects_in_retained_evidence": len(award_keys),
        },
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest["counts"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--journal-root", type=Path,
                        default=Path.home() / "Desktop" / "Journal CSVs")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "inputs")
    args = parser.parse_args()
    project(args.journal_root, args.out)
