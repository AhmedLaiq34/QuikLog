-- Trigram similarity for finding a shop's products and parties by a different spelling
-- (qwiklog/vocabulary/lookup.py). The reader can already select both tables (migration 001).
-- No trigram index: under row-level security PostgreSQL does not use one, because the trigram
-- operators are not leakproof.
CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA public;
