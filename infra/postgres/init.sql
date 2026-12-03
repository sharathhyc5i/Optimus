-- Runs once on first start of the db container (as the superuser).
CREATE DATABASE langfuse OWNER optimus;
CREATE DATABASE optimus_test OWNER optimus;
\c optimus
CREATE EXTENSION IF NOT EXISTS vector;
\c optimus_test
CREATE EXTENSION IF NOT EXISTS vector;
