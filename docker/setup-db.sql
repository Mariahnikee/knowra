-- Creates the application role and databases. Run once, as a PostgreSQL administrator,
-- with KNOWRA_DB_PASSWORD set in psql's environment.
\set ON_ERROR_STOP on
\getenv db_password KNOWRA_DB_PASSWORD

CREATE ROLE knowra LOGIN PASSWORD :'db_password';
CREATE DATABASE knowra OWNER knowra;
CREATE DATABASE knowra_test OWNER knowra;

-- Only an administrator can enable pgvector, so the application role never needs to be one.
\connect knowra
CREATE EXTENSION IF NOT EXISTS vector;
\connect knowra_test
CREATE EXTENSION IF NOT EXISTS vector;
