# CASC researcher identity audit

`../report.txt` is the LaTeX report. This folder is a self-contained reproduction of the
course's constructed SQL failure and correction on the retained CASC publication
landscape. The CSVs are a **local projection** of existing records, not a new
author-disambiguation run or a replacement for the journal JSON and SQLite checkpoint.
The projection contains author names, publication metadata, affiliations and identifiers.
An external distribution can include the report, code and aggregate results without the
person-level CSVs.

- `inputs/manifest.json`: source checksums, projection checksums, row and selection counts.
- `prepare_inputs.py`: reads source exports and rebuilds the six projected CSVs. Python
  3.11+; no external dependencies. Run `python3 prepare_inputs.py --journal-root "/path/to/Journal CSVs"`.
- `schema.sql`, `load.sql`, `audit.sql`: creates the schema, loads the CSVs in a single
  transaction when invoked as below, and runs the audit.
- `audit_results.txt` is the captured PostgreSQL output; `projection_verification.json`
  independently checks the core counts using the CSVs and their hashes.
- `historical_evidence/` preserves the earlier journal-corpus summary and checkpoint
  alignment audit for lineage only. Their counts do not define this import.

## Rerun the queries

On the original machine the isolated container is named
`casc-author-disambiguation-audit`, database `casc_authors`. When it is running:

```sh
docker exec -w /tmp/identity-audit casc-author-disambiguation-audit \
  psql -X -P pager=off -U postgres -d casc_authors -f audit.sql
python3 verify_projection.py
```

## Rebuild in a fresh container

From this directory, choose an unused, audit-only container name and use it in
all commands. This local demonstration binds no host ports and disables
container networking; trust authentication is not a production configuration.

```sh
docker run -d --name casc-author-audit-rebuild --network none \
  -e POSTGRES_HOST_AUTH_METHOD=trust -e POSTGRES_DB=casc_authors imresamu/postgis:16-3.4
docker exec casc-author-audit-rebuild pg_isready -U postgres -d casc_authors
# Continue after the server reports "accepting connections".
docker exec casc-author-audit-rebuild mkdir -p /tmp/identity-audit
docker cp . casc-author-audit-rebuild:/tmp/identity-audit
docker exec -w /tmp/identity-audit casc-author-audit-rebuild \
  psql -X -v ON_ERROR_STOP=1 --single-transaction -U postgres -d casc_authors -f load.sql
docker exec -w /tmp/identity-audit casc-author-audit-rebuild \
  psql -X -P pager=off -U postgres -d casc_authors -f audit.sql
```

The recorded run used PostgreSQL 16.4 and database character classification
`en_US.utf8`. The audit's constructed name-normalization rule depends on the
database locale; another locale can change that diagnostic baseline. The actual
load does not match by name or modify existing source files.
