\set ON_ERROR_STOP on
SET search_path = casc_identity, public;

\echo === Database and grain checks ===
SELECT current_setting('server_version') AS postgres_version,
       datctype AS name_locale
FROM pg_database WHERE datname = current_database();
SELECT (SELECT count(*) FROM researcher) AS researchers,
       (SELECT count(*) FROM publication) AS articles,
       (SELECT count(*) FROM authorship) AS occurrences,
       (SELECT count(DISTINCT (author_id, article_id)) FROM authorship)
         AS researcher_article_pairs,
       (SELECT count(DISTINCT lower(btrim(journal))) FROM publication) AS journal_labels,
       (SELECT count(DISTINCT author_id) FROM authorship WHERE direct_funding)
         AS researchers_with_direct_occurrence,
       (SELECT count(*) FROM award) AS projects,
       (SELECT count(*) FROM award_evidence) AS award_evidence_rows,
       (SELECT count(*) FROM authorship_award) AS occurrence_awards,
       (SELECT count(*) FROM publication_award) AS paper_awards,
       (SELECT count(*) FROM researcher_award) AS researcher_awards;

\echo === Identifier and affiliation coverage ===
SELECT namespace, count(DISTINCT author_id) AS researcher_keys,
       count(DISTINCT identifier) AS identifier_strings
FROM researcher_identifier GROUP BY namespace ORDER BY namespace;
WITH coverage AS (
    SELECT a.author_id,
           bool_or(a.affiliation_used IS TRUE AND a.affiliation IS NOT NULL)
               AS flagged_affiliation,
           bool_or(i.occurrence_id IS NOT NULL) AS any_identifier
    FROM authorship a LEFT JOIN identifier_observation i USING (occurrence_id)
    GROUP BY a.author_id
)
SELECT count(*) FILTER (WHERE any_identifier) AS with_recorded_id,
       count(*) FILTER (WHERE NOT any_identifier AND flagged_affiliation)
           AS affiliation_only,
       count(*) FILTER (WHERE NOT any_identifier AND NOT flagged_affiliation)
           AS neither_in_projection
FROM coverage;
WITH conflict AS (
    SELECT namespace, identifier, count(*) AS keys
    FROM researcher_identifier GROUP BY namespace, identifier HAVING count(*) > 1
), multiplicity AS (
    SELECT namespace, author_id, count(*) AS ids
    FROM researcher_identifier GROUP BY namespace, author_id HAVING count(*) > 1
)
SELECT n.namespace, count(DISTINCT c.identifier) AS ids_shared_across_researcher_keys,
       count(DISTINCT m.author_id) AS researcher_keys_with_multiple_ids
FROM (SELECT DISTINCT namespace FROM researcher_identifier) n
LEFT JOIN conflict c USING (namespace)
LEFT JOIN multiplicity m USING (namespace)
GROUP BY n.namespace ORDER BY n.namespace;

\echo === Constructed failure: normalized-name clusters counted as researchers ===
WITH funded AS (SELECT DISTINCT author_id FROM authorship WHERE direct_funding)
SELECT count(DISTINCT name_key) AS misleading_name_count
FROM byline_name_key JOIN funded USING (author_id)
WHERE name_key <> '';
SELECT count(*) AS corrected_researcher_keys
FROM researcher r
WHERE EXISTS (
    SELECT 1 FROM authorship a WHERE a.author_id = r.author_id AND a.direct_funding
);
WITH funded AS (SELECT DISTINCT author_id FROM authorship WHERE direct_funding),
    pairs AS (
        SELECT author_id, name_key FROM byline_name_key JOIN funded USING (author_id)
        WHERE name_key <> ''
    )
SELECT (SELECT count(*) FROM (SELECT name_key FROM pairs GROUP BY name_key
                             HAVING count(*) > 1) shared) AS shared_name_keys,
       (SELECT count(*) FROM (SELECT author_id FROM pairs GROUP BY author_id
                             HAVING count(*) > 1) split) AS keys_with_name_variants,
       (SELECT count(*) FROM funded f WHERE NOT EXISTS
            (SELECT 1 FROM pairs p WHERE p.author_id = f.author_id)) AS keys_without_name;

\echo === Secondary audit: joined rows are not distinct papers ===
SELECT count(*) AS misleading_joined_count
FROM authorship a LEFT JOIN authorship_award w USING (occurrence_id)
WHERE a.direct_funding;
SELECT count(*) AS direct_occurrences,
       count(DISTINCT article_id) AS funded_articles
FROM authorship WHERE direct_funding;
SELECT count(*) AS matched_award_papers,
       count(*) FILTER (WHERE NOT EXISTS (
           SELECT 1 FROM authorship a
           WHERE a.article_id = p.article_id AND a.direct_funding
       )) AS award_papers_without_a_direct_flag
FROM (SELECT DISTINCT article_id FROM publication_award) p;
SELECT count(*) AS direct_occurrences_without_award,
       count(DISTINCT article_id) AS affected_articles
FROM authorship a
WHERE direct_funding
AND NOT EXISTS (SELECT 1 FROM authorship_award w WHERE w.occurrence_id = a.occurrence_id);
SELECT p.doi, count(DISTINCT a.occurrence_id) AS direct_occurrences,
       count(DISTINCT w.project_id) AS projects, count(*) AS joined_rows
FROM authorship a JOIN publication p USING (article_id)
LEFT JOIN authorship_award w USING (occurrence_id)
WHERE a.direct_funding
GROUP BY p.doi
HAVING count(DISTINCT w.project_id) > 1 AND count(*) > count(DISTINCT a.occurrence_id)
ORDER BY joined_rows DESC, p.doi LIMIT 1;
