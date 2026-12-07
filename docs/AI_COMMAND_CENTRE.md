# AI Command Centre (multi-provider + Perplexity)

The AI Command Centre is a dashboard and API that sends one prompt to several AI
providers, shows the answers side by side, lets the models peer-review each other, and
adds Perplexity web research and search. It is built into the existing FastAPI backend
and runs locally with uvicorn or as a single Vercel Function.

## Providers

| Dashboard id | Provider | Official API used | Server env var | Default models (first = default) | Web search |
|---|---|---|---|---|---|
| `chatgpt` | OpenAI | Responses API `POST https://api.openai.com/v1/responses` | `OPENAI_API_KEY` | gpt-6.2-sol, gpt-6.2-astra, gpt-6-luna | yes |
| `claude` | Anthropic | Messages API `POST https://api.anthropic.com/v1/messages` | `ANTHROPIC_API_KEY` | claude-sonnet-5-5, claude-opus-5-5, claude-haiku-5-5 | no |
| `gemini` | Google | `POST https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent` | `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) | gemini-3.8-flash, gemini-4-hydrogen, gemini-4-carbon | yes (Google Search grounding) |
| `kimi` | Moonshot AI | Chat Completions `POST https://api.moonshot.ai/v1/chat/completions` | `MOONSHOT_API_KEY` (or `KIMI_API_KEY`) | kimi-k3.1-pro, kimi-k3.1-pro-highspeed, kimi-k3 | no |
| `grok` | xAI | Responses API `POST https://api.x.ai/v1/responses` | `XAI_API_KEY` | grok-4.7, grok-4.3 | yes |
| `perplexity` | Perplexity | Agent API `POST https://api.perplexity.ai/v1/agent`, Search API `POST https://api.perplexity.ai/search` | `PERPLEXITY_API_KEY` | perplexity/sonar, openai/gpt-6.2-sol, anthropic/claude-sonnet-5-5, google/gemini-3.8-flash | yes |

Perplexity's older Sonar Chat Completions endpoint is documented by Perplexity as
legacy and superseded by the Agent API, so this integration uses the Agent API
([Agent API quickstart](https://docs.perplexity.ai/docs/agent-api/quickstart)) and the
Search API ([Search API reference](https://docs.perplexity.ai/api-reference/search-post)).

Model lists change often. Override any list without code changes with a comma-separated
env var: `OPENAI_MODELS`, `ANTHROPIC_MODELS`, `GEMINI_MODELS`, `MOONSHOT_MODELS`,
`XAI_MODELS`, `PERPLEXITY_MODELS`. The first entry becomes the default.

## Features

- **Provider status**: `GET /api/v1/ai/providers` shows which keys are configured.
  `?check=true` validates each key with a free call (model listing, or for Perplexity a
  lookup of a non-existent Agent response) and reports `online`, `invalid_key`,
  `rate_limited`, `unreachable` or `not_configured`. Key values are never returned.
- **Compare**: `POST /api/v1/ai/compare` fans the same prompt out to the selected
  providers in parallel. One provider failing never fails the others.
- **Peer review**: `POST /api/v1/ai/review` gives each reviewer the anonymised answers
  (labelled A, B, C…). By default a reviewer never sees or scores its own provider's
  answer. Reviewers return JSON scores (accuracy, completeness, clarity, evidence,
  overall) and the API builds a scoreboard.
- **Perplexity research**: `POST /api/v1/ai/research` runs a web-grounded Agent API
  request using an effort preset (`fast`, `low`, `medium`, `high`) and returns the answer
  with sources.
- **Perplexity search**: `POST /api/v1/ai/search` returns ranked web results (title,
  URL, snippet, dates) for 1–5 queries, with country, recency, language and domain filters.
- **Audit trail**: when `DATABASE_URL` is set, every compare, review and research run is
  written to `ai_runs` (provider, model, run id, output). Logging failures never break
  the dashboard. Set `AI_PERSIST_RUNS=false` to turn this off.

All `/api/v1/ai/*` routes require the existing `API_TOKEN` bearer token.

## Dashboard

- Local: `make run`, then open http://127.0.0.1:8000/dashboard/
- Vercel: `https://<your-project>.vercel.app/dashboard/`

Enter the `API_TOKEN` value to connect. The browser holds only this token (in
sessionStorage for the tab) and talks only to this backend. Provider API keys never
reach the browser. Answers are rendered as plain text, and source links are restricted
to http/https.

## Security model

- Provider keys are read only from server environment variables (`config.py`), stored as
  `SecretStr`, and never logged or returned.
- No provider key exists in `public/` or any frontend file.
- The dashboard ships with a strict Content-Security-Policy (`vercel.json`).
- Provider error messages are truncated and contain only the vendor's error text.
- Server-side limits: `AI_MAX_PROVIDERS_PER_REQUEST` (default 6),
  `AI_MAX_OUTPUT_TOKENS` (default 2048), `AI_REQUEST_TIMEOUT_SECONDS` (default 90).

## Deploying on Vercel (free Hobby plan works)

1. Import the GitHub repo in Vercel. `vercel.json` sets the framework to FastAPI, and
   Vercel detects `app` in `./app.py`, which loads `src/mahadev_fiber/main.py`.
2. In Project → Settings → Environment Variables add `API_TOKEN` and the provider keys
   you want (for example `PERPLEXITY_API_KEY`). Mark them Sensitive. Only add
   `DATABASE_URL` if you want the audit trail.
3. Deploy. `public/dashboard/` is served from Vercel's CDN and the API runs as one
   Python function.

Deep research (`high` effort) can take longer. Fluid compute defaults allow long
requests; if a request times out, lower the effort or `AI_MAX_OUTPUT_TOKENS`.

## Supabase

- Use the Supabase Postgres connection string as `DATABASE_URL`. For Vercel, prefer the
  pooled connection (Supavisor). The backend disables prepared statements
  (`prepare_threshold=None`), so it also works in transaction pooling mode.
- Existing databases: run `database/migrations/002_ai_providers.sql` once in the Supabase
  SQL editor. It allows the new provider values (`google`, `moonshot`, `perplexity`) in
  `ai_runs` and enables row level security on `ai_runs`, which blocks the public Data API
  without affecting the backend. New databases get this from `database/schema.sql`.

## Costs

The code does not buy anything or create paid infrastructure. Costs only arise when you
add a provider key and send requests. Each provider bills its own API usage, separate
from consumer chat subscriptions (ChatGPT Plus, Claude Pro, Perplexity Pro, etc.).

Perplexity list prices ([pricing](https://docs.perplexity.ai/getting-started/pricing),
[Agent API models](https://docs.perplexity.ai/docs/agent-api/models)):

| Perplexity feature | Price |
|---|---|
| Search API (`web`) | $5 per 1,000 successful requests (one request can carry up to 5 queries) |
| Search API (`fast`) | $1 per 1,000 successful requests |
| Agent API `perplexity/sonar` | $0.25 / 1M input tokens, $2.50 / 1M output tokens |
| Agent API `web_search` tool | $0.0025 per invocation |
| Third-party models through the Agent API | per-token rate of each model |

Rough per-action costs: one Perplexity search is $0.001–$0.005; one compare across six
providers is usually a few cents; a peer review costs about the same as a compare per
reviewer, because each reviewer reads every answer. Higher research effort levels use
more tokens and tool calls.

Ways to control spend: set monthly limits or prepaid credit in each provider console,
add only the keys you need, keep `AI_MAX_OUTPUT_TOKENS` low, use `fast` search, and
choose fewer reviewers. Vercel Hobby and Supabase Free are enough for a pilot.
