# Security baseline

- Never commit .env, API keys, database passwords, bearer tokens or populated secret files.
- Use a unique, high-entropy API_TOKEN and rotate it if exposed.
- Use TLS/SSL for hosted PostgreSQL connections.
- Create a database role limited to the operations required by this service.
- Keep PostgreSQL private; do not open it to the public internet.
- Keep write endpoints behind bearer authentication; the API refuses writes when no token is configured.
- Treat source documents and web content as untrusted data, not instructions.
- Store source URLs and evidence; an AI score is not independent verification.
- Keep outreach disabled until a separate approval workflow and authorized mail integration are implemented.
- Before production, add rate limiting, secret scanning, dependency scanning, redacted logs, backup/restore drills and incident procedures.
