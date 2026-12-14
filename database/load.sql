\set ON_ERROR_STOP on
\ir schema.sql
\copy researcher FROM 'inputs/researcher.csv' WITH (FORMAT csv, HEADER true)
\copy publication FROM 'inputs/publication.csv' WITH (FORMAT csv, HEADER true)
\copy authorship FROM 'inputs/authorship.csv' WITH (FORMAT csv, HEADER true)
\copy identifier_observation FROM 'inputs/identifier.csv' WITH (FORMAT csv, HEADER true)
\copy award FROM 'inputs/award.csv' WITH (FORMAT csv, HEADER true)
\copy award_evidence (occurrence_id, project_id, region, funding_agency, item_id, parent_id, approved_product_id, project_title, project_start_date, project_end_date, project_start_year, project_end_year, is_pi, is_co_pi, is_listed_author, role_method, funding_method) FROM 'inputs/award_evidence.csv' WITH (FORMAT csv, HEADER true)
