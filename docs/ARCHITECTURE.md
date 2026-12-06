# Architecture

Lead source / manual form / CSV → n8n intake → validate and deduplicate → PostgreSQL → specialist AI research → human verification → buyer/seller matching → human approval → outreach draft → human approval → send and track replies → commission pipeline.

## Roles
- OpenAI: coordinator, normalization, structured summaries and match ranking.
- Claude: RFQ/document extraction, specification comparison and commercial-risk review.
- Grok: supplementary public company and market research through xAI API.
- PostgreSQL: authoritative CRM data and audit history.
- Human: final verification, match and outreach decisions.

Store source URL, source type, retrieval timestamp, evidence excerpt, provider/model, prompt version, run ID and reviewer decision. A model confidence score is not independent verification.
