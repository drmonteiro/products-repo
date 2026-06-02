# Product Agent — DECO Proteste (V2)

Agente de produtos em Python com **duas camadas**:
- **Camada 1** (`app/agent/`): LLM Haiku + 3 tools (routing inteligente)
- **Camada 2** (`app/graph/`): LangGraph com 5 caminhos de fallback determinístico

## Arquitectura V2

```
POST /ask → Agent (Haiku + tools)
              ├─ pesquisar_produto → LangGraph → Sonnet (resposta final)
              ├─ comparar_produtos → 2× LangGraph → Sonnet (comparação)
              ├─ pesquisar_reviews → Exa → Sonnet (resumo reviews)
              └─ resposta directa (perguntas gerais, sem tool)
```

### Modelos LLM

| Tarefa | Modelo |
|--------|--------|
| Decisão de tool (Camada 1) | Claude Haiku |
| Classificador energia (fallback) | Claude Haiku |
| Resposta final (Camada 2) | Claude Sonnet |

## Quick start

```bash
cd product-agent
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Editar .env com as chaves necessárias

uvicorn app.main:app --reload --port 8040
```

### Testar

```bash
curl -X POST http://localhost:8040/ask \
  -H "Content-Type: application/json" \
  -d '{"query": "frigorífico Samsung classe A"}'

# Streaming (SSE)
curl -N -X POST http://localhost:8040/ask/stream \
  -H "Content-Type: application/json" \
  -d '{"query": "compara Dyson V15 com Xiaomi G11"}'
```

```bash
pytest
```

## Endpoints

| Método | Path | Descrição |
|--------|------|-----------|
| GET | `/health` | Health check |
| POST | `/ask` | Pergunta via agente (Camada 1) |
| POST | `/ask/stream` | Resposta progressiva (SSE) |

### Request / Response

```json
// POST /ask
{ "query": "melhor máquina de lavar 8kg" }

// Response
{
  "response": "...",
  "source": "gfk",
  "affiliate_links": [...],
  "has_reviews": true,
  "latency_ms": 1234
}
```

### Timeouts (por fonte)

| Variável | Default | Descrição |
|----------|---------|-----------|
| `OLLIE_TIMEOUT` | 2s | API Ollie |
| `VECTORSTORE_TIMEOUT` | 3s | API EPREL |
| `EXA_TIMEOUT` | 3s | API Exa |
| `AFFILIATES_TIMEOUT` | 2s | Lookup afiliados local |

Timeout = fonte tratada como "não encontrado", fluxo continua.

### Cache

Resultados Ollie e EPREL são cacheados em memória (`CACHE_TTL_SECONDS=3600`).

## Configuração

Ver [`.env.example`](.env.example). Variáveis principais:

- **LLM**: `ANTHROPIC_API_KEY` ou `OPENAI_API_KEY`
- **Ollie**: `OLLIE_BASE_URL`, `OLLIE_API_KEY`, `OLLIE_TENANT` (`decoproteste`), `OLLIE_AGENT` (`product-advisor-agent`)
- **Exa**: `EXA_API_KEY`
- **EPREL**: `EPREL_API_URL` (API vectorial futura); `MOCK_EPREL_FOUND=true` para dev
- **GFK**: `GFK_DB_URL` (SQL Server); `MOCK_GFK_FOUND=true` para dev
- **Afiliados**: ficheiros em `data/affiliates/`

## Afiliados (PostgreSQL)

### 1. Arrancar PostgreSQL

```bash
cd ..  # pasta Produtos/
docker compose up -d postgres
```

### 2. Ingestão dos feeds

```bash
cd product-agent
source .venv/bin/activate
pip install psycopg2-binary

# .env com AFFILIATES_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/deco_affiliates
python ../scripts/ingest_affiliates.py --data-dir ../data/affiliates
```

### 3. Configurar agente

```env
AFFILIATES_DB_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/deco_affiliates
```

Schema: [`app/services/affiliates_schema.sql`](app/services/affiliates_schema.sql)

Pesquisa runtime: EAN exacto → similaridade em `product_name` (pg_trgm). GFK passa `name`/`ean`/`brand` ao repositório.


Colocar ficheiros `.json`, `.csv`, `.xlsx` ou `.zip` em `data/affiliates/`.

Colunas reconhecidas (case-insensitive):

| Campo | Aliases |
|-------|---------|
| Nome | `product_name`, `name`, `title`, `produto` |
| EAN | `product_ean`, `ean` |
| Preço | `price`, `preco`, `preço` |
| URL | `url`, `offer_url`, `link` |
| Loja | `store_name`, `store`, `loja` |

Exemplo JSON:

```json
[
  {
    "product_name": "Samsung WW90T",
    "price": "599.99",
    "url": "https://loja.example/produto",
    "store_name": "Worten"
  }
]
```

## EPREL API (contrato futuro)

```
POST {EPREL_API_URL}
Authorization: Bearer {VECTORSTORE_API_KEY}
Body: { "query": "frigorífico Samsung", "limit": 5 }

Response: { "found": true, "products": [{ "name": "...", "energy_class": "A" }] }
```

## GFK SQL Server

Queries em [`app/services/gfk_queries.sql`](app/services/gfk_queries.sql). Ajustar nomes de tabela/colunas quando o schema real estiver disponível.

Connection string exemplo:

```
GFK_DB_URL=mssql+pyodbc://user:pass@host:1433/gfk?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes
```

## Integração Deco-Supervisor

No Supervisor, apontar `PRODUTOS_URL` para este serviço:

```
PRODUTOS_URL=http://localhost:8040/ask
```

Adaptar o worker `callProdutosApi` para o contrato `{ query }` → `{ response, source, ... }` se necessário.

## Docker

```bash
docker build -t product-agent .
docker run -p 8040:8040 --env-file .env product-agent
```

## Estrutura

```
app/
├── agent/          # Camada 1 — LLM + tools
├── graph/          # Camada 2 — LangGraph
├── nodes/          # Nós do grafo
├── services/       # Ollie, Exa, EPREL, GFK, LLM, cache
├── prompts/        # Prompts LLM (agente + grafo)
├── config.py
└── main.py
tests/
data/affiliates/
```
