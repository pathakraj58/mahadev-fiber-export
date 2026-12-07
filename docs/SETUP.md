# First-time setup

## Recommended pilot
Use n8n Cloud first to avoid maintaining Docker, a server, HTTPS and backups on your Windows laptop.

1. Create an account at https://n8n.io/.
2. Create a managed PostgreSQL database (Supabase or Neon are options).
3. Run `database/schema.sql` in the database SQL editor.
4. In n8n, create credentials for OpenAI, Anthropic, xAI and PostgreSQL.
5. For xAI, use an HTTP Request node and store its Bearer token as a credential; never hard-code it in workflow JSON.
6. Import `n8n/lead-intake-starter.json`.
7. Test with dummy data before activating.
8. Build the remaining workflows in `n8n/WORKFLOW_PLAN.md`.

## API keys
- OpenAI: https://platform.openai.com/api-keys
- Anthropic: https://console.anthropic.com/settings/keys
- xAI: https://console.x.ai/
- Google Gemini: https://aistudio.google.com/apikey
- Kimi (Moonshot AI): https://platform.kimi.ai/
- Perplexity: https://console.perplexity.ai/ (API key and billing are under the API settings)

For the AI Command Centre dashboard, set these as server environment variables (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `MOONSHOT_API_KEY`, `XAI_API_KEY`, `PERPLEXITY_API_KEY`) in `.env` locally or in Vercel Environment Variables. See `docs/AI_COMMAND_CENTRE.md`.

API billing is separate from consumer chat subscriptions. Check pricing and set usage limits before production.

## Security
Use authenticated webhooks, SSL database connections, least-privilege database credentials, backups and sanitized error logs. Keep keys in n8n Credentials. Do not auto-send outreach. Require human approval for company verification, buyer-seller matches and every external message.
