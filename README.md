# Mahadev Fiber AI Command Center

Human-approved AI workflow system for Mahadev Fiber's global B2B intermediary business.

## Architecture
- n8n orchestrates workflows and agent handoffs.
- PostgreSQL stores companies, contacts, leads, evidence, matches, outreach and commissions.
- OpenAI coordinates tasks; Claude reviews documents and RFQs; Grok contributes supplementary market/company research through xAI API.
- AI Command Centre: one dashboard to send a prompt to ChatGPT, Claude, Gemini, Kimi, Grok and Perplexity, compare answers side by side, run AI peer review, and use Perplexity web research and search. See `docs/AI_COMMAND_CENTRE.md`.
- FastAPI backend deployable to Vercel; PostgreSQL on Supabase.
- A human approves verification, matches, outreach and commercial commitments.

**Important:** ChatGPT, Claude, Gemini, Kimi, Grok and Perplexity consumer subscriptions do not automatically include API usage. Each API is billed separately, pay as you go.

## Pilot setup
1. Create an n8n account: https://n8n.io/
2. Create a managed PostgreSQL database (Supabase or Neon are options).
3. Run `database/schema.sql` in its SQL editor.
4. Add OpenAI, Anthropic, xAI and PostgreSQL credentials inside n8n Credentials.
5. Follow `docs/SETUP.md` and `n8n/WORKFLOW_PLAN.md`.
6. Import `n8n/lead-intake-starter.json` and test with dummy data.

## Safeguards
- Never invent companies, contacts, shipment history, prices or trade records.
- Retain source URLs, evidence and retrieval dates.
- AI output is a recommendation, not proof of verification.
- Require human approval before sending messages or making commercial commitments.
- Never commit API keys, passwords or populated environment files.

## Files
- `database/schema.sql` — initial CRM schema
- `database/migrations/002_ai_providers.sql` — adds Gemini, Kimi and Perplexity to `ai_runs`
- `docs/AI_COMMAND_CENTRE.md` — multi-provider dashboard, Perplexity setup, Vercel/Supabase and costs
- `public/dashboard/` — dashboard frontend (no API keys)
- `src/mahadev_fiber/ai/` — provider adapters, compare/review/research/search API
- `app.py`, `vercel.json` — Vercel entrypoint and config
- `docs/SETUP.md` — account and credential setup
- `docs/ARCHITECTURE.md` — system design
- `n8n/WORKFLOW_PLAN.md` — automation roadmap
- `n8n/lead-intake-starter.json` — importable intake workflow
- `prompts/AGENT_ROLES.md` — specialist role prompts
- `.env.example` — variable names only

Status: backend and AI Command Centre are implemented and tested with mocked providers; no third-party account, API key, database or live workflow is connected yet.
