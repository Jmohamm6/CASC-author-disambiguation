CREATE SCHEMA casc_identity;
SET search_path = casc_identity, public;

CREATE TABLE researcher (
    author_id text PRIMARY KEY CHECK (author_id <> ''),
    display_name text NOT NULL
);

CREATE TABLE publication (
    article_id text PRIMARY KEY CHECK (article_id <> ''),
    doi text UNIQUE NOT NULL CHECK (doi ~ '^10\.[0-9]+/[^[:space:]]+$' AND doi = lower(doi)),
    title text NOT NULL,
    year smallint NOT NULL CHECK (year BETWEEN 2005 AND 2024),
    journal text
);

CREATE TABLE authorship (
    occurrence_id text PRIMARY KEY CHECK (occurrence_id <> ''),
    author_id text NOT NULL REFERENCES researcher,
    article_id text NOT NULL REFERENCES publication,
    source_publication_id text NOT NULL,
    source_id text,
    byline_name text NOT NULL,
    position smallint CHECK (position > 0),
    direct_funding boolean NOT NULL,
    affiliation_used boolean,
    affiliation text,
    identity_method text,
    provenance jsonb NOT NULL CHECK (jsonb_typeof(provenance) = 'object')
);

CREATE INDEX ON authorship (article_id);
CREATE INDEX ON authorship (author_id);

CREATE TABLE identifier_observation (
    occurrence_id text NOT NULL REFERENCES authorship,
    namespace text NOT NULL CHECK (namespace IN
        ('orcid', 'openalex_id', 'semantic_scholar_id', 'scopus_id')),
    identifier text NOT NULL CHECK (identifier <> ''),
    PRIMARY KEY (occurrence_id, namespace, identifier)
);

CREATE TABLE award (
    project_id text PRIMARY KEY CHECK (project_id <> '')
);

CREATE TABLE award_evidence (
    evidence_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    occurrence_id text NOT NULL REFERENCES authorship,
    project_id text NOT NULL REFERENCES award,
    region text,
    funding_agency text,
    item_id text,
    parent_id text,
    approved_product_id text,
    project_title text,
    -- Source lexemes are preserved: partial years are not full dates.
    project_start_date text,
    project_end_date text,
    project_start_year smallint,
    project_end_year smallint,
    is_pi boolean,
    is_co_pi boolean,
    is_listed_author boolean,
    role_method text,
    funding_method text
);

CREATE INDEX ON award_evidence (occurrence_id, project_id);

CREATE VIEW researcher_identifier AS
SELECT DISTINCT a.author_id, i.namespace, i.identifier
FROM authorship a JOIN identifier_observation i USING (occurrence_id);

CREATE VIEW authorship_award AS
SELECT DISTINCT occurrence_id, project_id FROM award_evidence;

CREATE VIEW publication_award AS
SELECT DISTINCT a.article_id, w.project_id
FROM authorship a JOIN authorship_award w USING (occurrence_id);

CREATE VIEW researcher_award AS
SELECT DISTINCT a.author_id, w.project_id
FROM authorship a JOIN authorship_award w USING (occurrence_id);

CREATE VIEW byline_name_key AS
SELECT DISTINCT author_id,
       btrim(regexp_replace(lower(byline_name), '[^[:alnum:]]+', ' ', 'g')) AS name_key
FROM authorship;
