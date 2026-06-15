# Product Agent — Reference

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| POST | `/ask` | Full response JSON |
| POST | `/ask/stream` | SSE: logs → text chunks → metadata |

### Response shape (`POST /ask`)

```json
{
  "response": "...",
  "source": "gfk",
  "affiliate_links": [],
  "has_reviews": true,
  "latency_ms": 1234
}
```

## Environment variables

| Group | Variables |
|-------|-----------|
| LLM | `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` |
| Ollie | `OLLIE_BASE_URL`, `OLLIE_API_KEY`, `OLLIE_TENANT`, `OLLIE_AGENT` |
| Exa | `EXA_API_KEY` |
| EPREL | `EPREL_API_URL`, `VECTORSTORE_API_KEY`, `MOCK_EPREL_FOUND` |
| GFK | `GFK_DB_URL`, `MOCK_GFK_FOUND` |
| Affiliates | `AFFILIATES_DB_URL`, `AFFILIATES_TIMEOUT` |
| Timeouts | `OLLIE_TIMEOUT`, `VECTORSTORE_TIMEOUT`, `EXA_TIMEOUT` |
| Observability | `LANGSMITH_PROJECT`, `LANGSMITH_API_KEY` |

## Timeouts (defaults)

| Variable | Default |
|----------|---------|
| `OLLIE_TIMEOUT` | 2s |
| `VECTORSTORE_TIMEOUT` | 3s |
| `EXA_TIMEOUT` | 3s |
| `AFFILIATES_TIMEOUT` | 2s |

## Affiliates lookup

Runtime search order: exact EAN → `product_name` similarity (pg_trgm).

Schema: `app/services/affiliates_schema.sql`

Ingest: `scripts/ingest_affiliates.py` from `data/affiliates/` (JSON, CSV, XLSX, ZIP).

## EPREL contract (future vector API)

```
POST {EPREL_API_URL}
Authorization: Bearer {VECTORSTORE_API_KEY}
Body: { "query": "...", "limit": 5 }
Response: { "found": true, "products": [{ "name": "...", "energy_class": "A" }] }
```

## GFK

SQL templates: `app/services/gfk_queries.sql` — adjust table/column names to real schema.

## Docker

```bash
cd product-agent
docker build -t product-agent .
docker run -p 8040:8040 --env-file .env product-agent
```

## Prompt templates

### Response generator (`app/prompts/response_generator.py`)

- Present specs when available
- Show affiliate links as purchase options
- Summarize reviews (pros/cons)
- Be transparent when data is limited (fallback path)
- PT-PT, concise but informative

### Comparison / reviews synthesis (`app/prompts/agent_system.py`)

- `COMPARISON_SYNTHESIS_PROMPT` — objective comparison, pros/cons, recommendation
- `REVIEWS_SYNTHESIS_PROMPT` — summarize Exa reviews, note limited data
