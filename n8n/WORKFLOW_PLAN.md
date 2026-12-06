# n8n workflow plan

1. **Lead intake:** authenticated webhook or CSV → validate buyer/seller, company, product and source URL → deduplicate → persist lead and evidence.
2. **Company research:** xAI/Grok collects public evidence → OpenAI normalizes findings → save evidence and unknowns → human decides verified/rejected.
3. **Document analysis:** Claude extracts facts from RFQs, catalogues, quotations and agreements → OpenAI maps fields → human approves.
4. **Buyer/seller matching:** query qualified leads by product, specification, country and capacity → OpenAI ranks candidates with rationale → human approves/rejects.
5. **Outreach drafting:** generate tailored email draft → save as pending approval. Send only after explicit human approval and email connection.
6. **Reply tracking:** ingest email replies → associate with company/deal → update CRM and propose follow-up.
7. **Daily digest:** summarize new leads, verification queue, matches, replies, overdue follow-ups and commission pipeline.

Use retries, rate limits, error logging, secrets storage and backups. Keep all external sending disabled during the pilot.
