# Vector Conversion Agent

This agent converts a Jira CSV export into Pinecone-ready records.

It is built for the workflow you described:

1. Read Jira rows from CSV
2. Combine meaningful columns into one searchable text block
3. Preview the converted records
4. Optionally export them as JSONL
5. Optionally upsert them into a Pinecone index that uses integrated embedding
6. Optionally query Pinecone again to label likely duplicates and related issues

## What it expects

- A Jira CSV export with columns such as `Issue key`, `Summary`, `Description`, `Resolution`, `Status`, `Priority`, or similar names
- A Pinecone index that already exists
- If you want Pinecone to create the vectors automatically, the index should use **integrated embedding** and its `field_map` should point to `text`

## What it stores per row

For each Jira row, the agent creates:

- `_id`: Jira key or a fallback ID
- `text`: combined issue text used for embedding
- metadata fields when present, such as `status`, `priority`, `labels`, `project`, `assignee`, `created`, `updated`, `url`, and `summary`

Example `text`:

```text
Issue: PRDF-101
Summary: Payment page crashes
Description: Error seen when invoice has a discount code.
Resolution: Fixed null check before invoice recompute.
Status: Done
Priority: High
Labels: payments,frontend
Project: PRDF
Assignee: Alex
```

## Quick start

Inspect the raw CSV headers first:

```bash
python3 /Users/akashlenin/Documents/Codex/2026-06-18/files-mentioned-by-the-user-codex/outputs/vector-conversion-agent/vector_conversion_agent.py \
  --csv /absolute/path/to/jira_export.csv \
  --show-columns
```

Preview the conversion first:

```bash
python3 /Users/akashlenin/Documents/Codex/2026-06-18/files-mentioned-by-the-user-codex/outputs/vector-conversion-agent/vector_conversion_agent.py \
  --csv /absolute/path/to/jira_export.csv
```

If your Jira export uses different header names, override them inline:

```bash
python3 /Users/akashlenin/Documents/Codex/2026-06-18/files-mentioned-by-the-user-codex/outputs/vector-conversion-agent/vector_conversion_agent.py \
  --csv /absolute/path/to/jira_export.csv \
  --map id=Ticket \
  --map summary="Issue Summary" \
  --map description="Issue Details"
```

Or use a JSON mapping file:

```bash
python3 /Users/akashlenin/Documents/Codex/2026-06-18/files-mentioned-by-the-user-codex/outputs/vector-conversion-agent/vector_conversion_agent.py \
  --csv /absolute/path/to/jira_export.csv \
  --column-map-json /Users/akashlenin/Documents/Codex/2026-06-18/files-mentioned-by-the-user-codex/outputs/vector-conversion-agent/jira_column_map.example.json
```

Export the converted records to JSONL:

```bash
python3 /Users/akashlenin/Documents/Codex/2026-06-18/files-mentioned-by-the-user-codex/outputs/vector-conversion-agent/vector_conversion_agent.py \
  --csv /absolute/path/to/jira_export.csv \
  --export-jsonl /absolute/path/to/jira_records.jsonl
```

Upsert directly into Pinecone:

```bash
export PINECONE_API_KEY="your-api-key"
export PINECONE_INDEX_HOST="your-index-host"

python3 /Users/akashlenin/Documents/Codex/2026-06-18/files-mentioned-by-the-user-codex/outputs/vector-conversion-agent/vector_conversion_agent.py \
  --csv /absolute/path/to/jira_export.csv \
  --upsert-pinecone
```

Find likely duplicates and related issues after the records are in Pinecone:

```bash
export PINECONE_API_KEY="your-api-key"
export PINECONE_INDEX_HOST="your-index-host"

python3 /Users/akashlenin/Documents/Codex/2026-06-18/files-mentioned-by-the-user-codex/outputs/vector-conversion-agent/vector_conversion_agent.py \
  --csv /absolute/path/to/jira_export.csv \
  --label-duplicates \
  --duplicates-out /absolute/path/to/jira_duplicate_labels.csv
```

Run upload and duplicate labeling in one go:

```bash
export PINECONE_API_KEY="your-api-key"
export PINECONE_INDEX_HOST="your-index-host"

python3 /Users/akashlenin/Documents/Codex/2026-06-18/files-mentioned-by-the-user-codex/outputs/vector-conversion-agent/vector_conversion_agent.py \
  --csv /absolute/path/to/jira_export.csv \
  --upsert-pinecone \
  --label-duplicates \
  --duplicates-out /absolute/path/to/jira_duplicate_labels.csv
```

## Creating the Pinecone index

This folder also includes a helper for creating an integrated-embedding index:

```bash
export PINECONE_API_KEY="your-api-key"

python3 /Users/akashlenin/Documents/Codex/2026-06-18/files-mentioned-by-the-user-codex/outputs/vector-conversion-agent/create_pinecone_index.py \
  --name jira-semantic-search \
  --cloud aws \
  --region us-east-1 \
  --model llama-text-embed-v2 \
  --text-field text
```

After the index is created, copy its host value into `PINECONE_INDEX_HOST` for the main agent.

## Recommended Pinecone setup

Use a Pinecone index with integrated embedding and set the embedded field to `text`.

That gives you this flow:

`Jira CSV -> agent builds text -> Pinecone converts text into vectors -> search for similar tickets`

## Search after upload

This folder includes a search helper here:

[search_pinecone.py](/Users/akashlenin/Documents/Codex/2026-06-18/files-mentioned-by-the-user-codex/outputs/vector-conversion-agent/search_pinecone.py)

Search by free text:

```bash
export PINECONE_API_KEY="your-api-key"
export PINECONE_INDEX_HOST="your-index-host"

python3 /Users/akashlenin/Documents/Codex/2026-06-18/files-mentioned-by-the-user-codex/outputs/vector-conversion-agent/search_pinecone.py \
  --query-text "Login fails after password reset for SSO users" \
  --top-k 5
```

Search by an existing Jira key already in Pinecone:

```bash
python3 /Users/akashlenin/Documents/Codex/2026-06-18/files-mentioned-by-the-user-codex/outputs/vector-conversion-agent/search_pinecone.py \
  --query-id PRDF-1931 \
  --top-k 5
```

Search with a metadata filter:

```bash
python3 /Users/akashlenin/Documents/Codex/2026-06-18/files-mentioned-by-the-user-codex/outputs/vector-conversion-agent/search_pinecone.py \
  --query-text "invoice discount code causes crash" \
  --top-k 5 \
  --filter-json '{"status":"Done"}'
```

For duplicate labeling, the flow becomes:

`Jira CSV -> upload to Pinecone -> query each issue against the index -> label likely pairs`

## Duplicate labeling logic

The agent uses Pinecone similarity scores to produce simple labels:

- `possible_duplicate` for scores at or above `0.92`
- `related_issue` for scores at or above `0.82`

You can tune these with:

- `--duplicate-threshold`
- `--related-threshold`
- `--top-k`

This is intended as a triage aid, not a final truth source. You will usually want a human review loop before changing ticket labels automatically.

## Notes

- This agent uses a simple CSV reader, so it does not need `pandas`
- It skips rows that do not produce any usable text
- For duplicate detection, `Summary + Description + Resolution` usually gives better results than summary alone
- If your Jira export uses different column names, the agent tries to auto-detect common variations
- The example mapping file is here: [jira_column_map.example.json](/Users/akashlenin/Documents/Codex/2026-06-18/files-mentioned-by-the-user-codex/outputs/vector-conversion-agent/jira_column_map.example.json)
- The index helper is here: [create_pinecone_index.py](/Users/akashlenin/Documents/Codex/2026-06-18/files-mentioned-by-the-user-codex/outputs/vector-conversion-agent/create_pinecone_index.py)

## Installing the Pinecone SDK

Only needed if you plan to upsert to Pinecone:

```bash
pip install -r /Users/akashlenin/Documents/Codex/2026-06-18/files-mentioned-by-the-user-codex/outputs/vector-conversion-agent/requirements.txt
```

## Supabase REST sync

This folder also includes a REST helper for Supabase:

[supabase_rest_sync.py](/Users/akashlenin/Documents/Codex/2026-06-18/files-mentioned-by-the-user-codex/outputs/vector-conversion-agent/supabase_rest_sync.py)

Use it to fetch from or write to a table like `voc_dashboard.voc_tb_1`.

```bash
export SUPABASE_URL="https://your-project.supabase.co"
export SUPABASE_SERVICE_ROLE_KEY="your-service-role-key"

python3 /Users/akashlenin/Documents/Codex/2026-06-18/files-mentioned-by-the-user-codex/outputs/vector-conversion-agent/supabase_rest_sync.py \
  --mode upsert \
  --schema voc_dashboard \
  --table voc_tb_1 \
  --csv /absolute/path/to/voc_export.csv \
  --on-conflict jira_ticket_number
```

Fetch rows back from the table:

```bash
python3 /Users/akashlenin/Documents/Codex/2026-06-18/files-mentioned-by-the-user-codex/outputs/vector-conversion-agent/supabase_rest_sync.py \
  --mode fetch \
  --schema voc_dashboard \
  --table voc_tb_1 \
  --limit 10
```

## VOC Dashboard Webapp

The `webapp/` directory contains a Next.js app that gives you a browser-based UI for the VOC tracker.

Stack: Next.js 14 (App Router) + TypeScript + Tailwind CSS + Supabase JS client.

### Local development

```bash
cd webapp
cp .env.local.example .env.local
# Fill in your Supabase URL and anon key in .env.local

npm install
npm run dev
```

Open http://localhost:3000.

### Environment variables

Set these in `.env.local` for local dev, or in Railway's dashboard for production:

- `NEXT_PUBLIC_SUPABASE_URL` — your Supabase project URL (e.g. `https://abc123.supabase.co`)
- `NEXT_PUBLIC_SUPABASE_ANON_KEY` — the anon/public key from Supabase project settings

### Deploying to Railway

1. Push this repo to GitHub
2. In Railway, create a new project from the GitHub repo
3. Set the root directory to `webapp`
4. Add the two env vars above in Railway's Variables tab
5. Railway auto-detects Next.js and deploys

The `railway.json` in `webapp/` configures the build and start commands.

### Supabase table setup

The webapp reads from and writes to `voc_dashboard.voc_tb_1`. Make sure this table exists in your Supabase project. The SQL from the previous session creates the schema and table with all 20 VOC columns plus `id`, `created_at`, and `updated_at`.
