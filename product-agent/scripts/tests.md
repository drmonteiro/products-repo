# API integration tests (pytest)

cd product-agent
source .venv/bin/activate
pytest -v

# Requires .env with API keys and services running (e.g. docker compose up -d postgres)
