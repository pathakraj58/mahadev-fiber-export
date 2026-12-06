# Mahadev Fiber AI Command Center

Human-approved AI workflow system for Mahadev Fiber's global B2B intermediary business.

## Architecture
- n8n orchestrates workflows and agent handoffs.
- PostgreSQL stores companies, contacts, leads, evidence, matches, outreach and commissions.
- OpenAI coordinates tasks; Claude reviews documents and RFQs; Grok contributes supplementary market/company research through xAI API.
- A human approves verification, matches, outreach and commercial commitments.

**Important:** ChatGPT, Claude and Grok consumer chat subscriptions do not automatically include API usage.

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
- `docs/SETUP.md` — account and credential setup
- `docs/ARCHITECTURE.md` — system design
- `n8n/WORKFLOW_PLAN.md` — automation roadmap
- `n8n/lead-intake-starter.json` — importable intake workflow
- `prompts/AGENT_ROLES.md` — specialist role prompts
- `.env.example` — variable names only

Status: starter scaffold; no third-party account, API key, database or live workflow is connected yet.
