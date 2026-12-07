# Architecture

Lead source / manual form / CSV → n8n intake → validate and deduplicate → PostgreSQL → specialist AI research → human verification → buyer/seller matching → human approval → outreach draft → human approval → send and track replies → commission pipeline.

## Roles
- OpenAI: coordinator, normalization, structured summaries and match ranking.
- Claude: RFQ/document extraction, specification comparison and commercial-risk review.
- Grok: supplementary public company and market research through xAI API.
- Gemini and Kimi: additional independent answers for comparison and peer review.
- Perplexity: web-grounded research with citations (Agent API) and ranked web search (Search API).
- AI Command Centre: FastAPI routes under `/api/v1/ai` plus `public/dashboard/`; fans prompts out to providers in parallel, anonymised peer review, results logged to `ai_runs`.
- PostgreSQL: authoritative CRM data and audit history.
- Human: final verification, match and outreach decisions.

Store source URL, source type, retrieval timestamp, evidence excerpt, provider/model, prompt version, run ID and reviewer decision. A model confidence score is not independent verification.
