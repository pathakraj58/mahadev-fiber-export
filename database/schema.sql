create extension if not exists pgcrypto;
create table if not exists companies (
 id uuid primary key default gen_random_uuid(), legal_name text not null, trade_name text,
 country_code char(2), website text,
 company_type text check(company_type in ('buyer','seller','both','service_provider','unknown')),
 industry text, products_interested text[] not null default '{}', hs_codes text[] not null default '{}',
 verification_status text not null default 'discovered' check(verification_status in ('discovered','evidence_collected','review_required','verified','rejected','stale')),
 verification_notes text, created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create unique index if not exists companies_name_country_uq on companies(lower(legal_name),coalesce(country_code,''));
create table if not exists contacts (
 id uuid primary key default gen_random_uuid(), company_id uuid not null references companies(id) on delete cascade,
 full_name text, job_title text, business_email text, business_phone text, contact_source_url text,
 verification_status text not null default 'unverified' check(verification_status in ('unverified','verified','invalid','stale')),
 created_at timestamptz not null default now()
);
create table if not exists leads (
 id uuid primary key default gen_random_uuid(), company_id uuid references companies(id) on delete set null,
 lead_type text not null check(lead_type in ('buyer','seller','both')), product_or_service text not null,
 hs_code text, target_country char(2), requirement text, quantity numeric, quantity_unit text,
 budget_or_target_price text, incoterms text, status text not null default 'new',
 assigned_agent text, created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create table if not exists evidence (
 id uuid primary key default gen_random_uuid(), company_id uuid references companies(id) on delete cascade,
 lead_id uuid references leads(id) on delete cascade, source_url text not null, source_type text,
 claim text not null, evidence_excerpt text, observed_at timestamptz not null default now(),
 checked_by text, verification_status text not null default 'unreviewed'
);
create table if not exists matches (
 id uuid primary key default gen_random_uuid(), buyer_lead_id uuid not null references leads(id),
 seller_lead_id uuid not null references leads(id), fit_score numeric check(fit_score between 0 and 100),
 fit_rationale text, unresolved_questions text[] not null default '{}',
 status text not null default 'suggested', reviewed_by text, reviewed_at timestamptz,
 created_at timestamptz not null default now(), unique(buyer_lead_id,seller_lead_id)
);
create table if not exists outreach (
 id uuid primary key default gen_random_uuid(), match_id uuid references matches(id) on delete set null,
 company_id uuid references companies(id) on delete set null, channel text not null default 'email',
 recipient text, subject text, message_body text, status text not null default 'draft',
 approved_by text, approved_at timestamptz, sent_at timestamptz, external_message_id text,
 created_at timestamptz not null default now()
);
create table if not exists commissions (
 id uuid primary key default gen_random_uuid(), match_id uuid references matches(id) on delete set null,
 company_id uuid references companies(id) on delete set null, agreement_status text not null default 'proposed',
 commission_type text, commission_rate numeric, currency char(3), expected_value numeric,
 expected_commission numeric, due_date date, notes text, created_at timestamptz not null default now()
);
create table if not exists ai_runs (
 id uuid primary key default gen_random_uuid(), task_id text not null,
 provider text not null check(provider in ('openai','anthropic','google','moonshot','xai','perplexity','other')), model text,
 prompt_version text, input_reference text, output_json jsonb, confidence numeric check(confidence between 0 and 1),
 requires_human_review boolean not null default true, reviewer_decision text, created_at timestamptz not null default now()
);
create table if not exists audit_log (
 id uuid primary key default gen_random_uuid(), entity_table text not null, entity_id uuid,
 action text not null, actor text not null, details jsonb not null default '{}'::jsonb, created_at timestamptz not null default now()
);
create index if not exists leads_status_idx on leads(status);
create index if not exists evidence_company_idx on evidence(company_id);
create index if not exists ai_runs_task_idx on ai_runs(task_id,created_at desc);
alter table ai_runs enable row level security;
create index if not exists ai_runs_prompt_version_idx on ai_runs(prompt_version,created_at desc);
