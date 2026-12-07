# Database migrations

The baseline schema is database/schema.sql. Apply it manually to a newly provisioned PostgreSQL database using its SQL editor or a secured psql connection. The backend intentionally does not run DDL or apply migrations automatically at startup.

Future schema changes should be added as ordered, immutable SQL migration files in this directory and applied through a reviewed migration process. Do not edit an already-applied migration in place.
