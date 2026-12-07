-- Migration 002: allow all AI Command Centre providers in ai_runs.
-- Safe to run more than once in the Supabase SQL editor or psql.
-- Adds google (Gemini), moonshot (Kimi) and perplexity alongside openai, anthropic and xai.
alter table ai_runs drop constraint if exists ai_runs_provider_check;
alter table ai_runs add constraint ai_runs_provider_check
  check (provider in ('openai','anthropic','google','moonshot','xai','perplexity','other'));

-- Group compare / peer-review / research runs and list them newest first.
create index if not exists ai_runs_prompt_version_idx on ai_runs(prompt_version, created_at desc);

-- Supabase exposes the public schema through its Data API. The backend connects with
-- the database role directly (which bypasses RLS), so enabling RLS with no policies
-- blocks anon/authenticated API access to AI run logs without affecting the backend.
alter table ai_runs enable row level security;
