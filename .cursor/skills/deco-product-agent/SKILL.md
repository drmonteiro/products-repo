---
name: deco-product-agent
description: >-
  Develop, debug, and extend the DECO Proteste Product Agent (Python FastAPI +
  LangGraph). Use when working on product-agent/, product search routing, Ollie,
  EPREL, GFK, Exa, affiliates, /ask endpoints, or Portuguese product assistant
  behaviour.
---

# DECO Product Agent

Specialized assistant for the **Produtos** repo (`product-agent/`). Respond in Portuguese (PT-PT) when simulating user-facing behaviour.

## Architecture (V2)

Two layers:

| Layer | Path | Role |
|-------|------|------|
| 1 | `app/agent/` | Haiku LLM + 3 tools → routes user intent |
| 2 | `app/graph/` | LangGraph fallback chain → Sonnet final response |

```
POST /ask → Layer 1 (Haiku + tools)
              ├─ pesquisar_produto → LangGraph → Sonnet
              ├─ comparar_produtos → 2× LangGraph → Sonnet comparison
              ├─ pesquisar_reviews → Exa → Sonnet summary
              └─ direct answer (general questions, no tool)
```

### Layer 1 — Tool routing

From `app/prompts/agent_system.py`:

- **pesquisar_produto**: one specific product (buy, price, specs, warranty, availability)
- **comparar_produtos**: compare two or more products
- **pesquisar_reviews**: opinions/reviews only, no spec sheet
- **No tool**: general questions (e.g. "o que é classe energética A?")

### Layer 2 — LangGraph (full graph)

Defined in `app/graph/graph.py`. Invoked at runtime by `pesquisar_produto` / `comparar_produtos` via `invoke_graph_with_logs()` — **not executed by this Cursor skill itself** (the skill only teaches Cursor how to work on the code).

**7 graph nodes** (registered in LangGraph):

| Node | File | What it does |
|------|------|--------------|
| `caminho_1_ollie` | `nodes/ollie.py` | Ollie Expert Agents API (primary path) + affiliates/reviews |
| `classify_energy` | `nodes/energy_classifier.py` | Haiku: is this an energy-labelled product? |
| `caminho_2_eprel` | `nodes/eprel.py` | EPREL vector API (energy products) + affiliates/reviews |
| `caminho_3_gfk` | `nodes/gfk.py` | GFK SQL Server lookup + affiliates/reviews |
| `caminho_4_exa_products` | `nodes/exa_products.py` | Exa web product search + affiliate lookup |
| `caminho_5_exa_reviews` | `nodes/exa_reviews.py` | Exa reviews fallback + affiliate lookup |
| `respond` | `nodes/response_generator.py` | Sonnet final answer from accumulated state |

**Helper (not a graph node):** `nodes/affiliates.py` — shared affiliate/review fetch used inside Ollie, EPREL, GFK, Exa nodes.

**State:** `app/graph/state.py` (`ProductState`) — tracks `ollie_*`, `eprel_*`, `gfk_*`, `exa_*`, `affiliate_links`, `reviews`, `source`, `final_response`.

**Routers:** `app/graph/routers.py` (pure Python, no LLM):

```
caminho_1_ollie
  └─ ollie_found? → respond : classify_energy
classify_energy
  └─ is_energy_product? → caminho_2_eprel : caminho_3_gfk
caminho_2_eprel → respond
caminho_3_gfk
  └─ gfk_found? → respond : caminho_4_exa_products
caminho_4_exa_products
  └─ has_affiliates? → respond : caminho_5_exa_reviews
caminho_5_exa_reviews → respond
respond → END
```

## Key files

| Area | Files |
|------|-------|
| API | `app/main.py` |
| Layer 1 | `app/agent/agent.py`, `app/agent/tools.py` |
| Layer 2 | `app/graph/graph.py`, `app/graph/state.py`, `app/nodes/*` |
| Prompts | `app/prompts/agent_system.py`, `response_generator.py`, `energy_classifier.py` |
| Services | `app/services/ollie_client.py`, `exa_client.py`, `gfk_db.py`, `vectorstore.py`, `affiliates_repository.py` |
| Config | `app/config.py`, `.env.example` |
| Tests | `product-agent/tests/` |
| Frontend | `frontend/` (SSE client for `/ask/stream`) |

## Development workflow

```bash
cd product-agent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill API keys
uvicorn app.main:app --reload --port 8040
pytest
```

### Test API

```bash
curl -X POST http://localhost:8040/ask \
  -H "Content-Type: application/json" \
  -d '{"query": "frigorífico Samsung classe A"}'
```

### Affiliates DB

```bash
# from repo root
docker compose up -d postgres
python scripts/ingest_affiliates.py --data-dir data/affiliates
# AFFILIATES_DB_URL in .env
```

## Conventions when editing

1. **Layer 1** changes → update `tools.py`, `agent_system.py`, and `tests/test_agent.py`
2. **Graph changes** → update `graph.py`, relevant node, router, and `tests/test_graph.py`
3. **Timeouts** are soft failures — source treated as "not found", flow continues
4. **Language**: all user-facing LLM output in **português de Portugal**
5. **Models**: Haiku for routing/classification; Sonnet for final responses (`app/services/llm.py`)
6. **Supervisor integration**: `PRODUTOS_URL=http://localhost:8040/ask` with `{ query }` → `{ response, source, affiliate_links, ... }`

## Mock / dev flags

- `MOCK_EPREL_FOUND=true`, `MOCK_GFK_FOUND=true` — bypass external DBs in dev
- `CACHE_TTL_SECONDS=3600` — in-memory cache for Ollie/EPREL

## Additional resources

- Full config, affiliates schema, Docker: [reference.md](reference.md)
- Service README: `product-agent/README.md`
