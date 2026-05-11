-- Runs automatically on first container start
CREATE EXTENSION IF NOT EXISTS pgcrypto;          -- gen_random_uuid()
CREATE EXTENSION IF NOT EXISTS pg_stat_statements; -- query analytics

GRANT ALL PRIVILEGES ON DATABASE askdc TO askdc;

-- Production-safe defaults
ALTER DATABASE askdc SET timezone TO 'UTC';
ALTER DATABASE askdc SET statement_timeout TO '30000';              -- 30s
ALTER DATABASE askdc SET idle_in_transaction_session_timeout TO '60000'; -- 1min
