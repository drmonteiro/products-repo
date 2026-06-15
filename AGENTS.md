# Agents — Produtos (DECO)

## Project skill

This repo includes a Cursor skill for the Product Agent:

**`.cursor/skills/deco-product-agent/`**

Use it when developing, debugging, or extending `product-agent/`.

## How to use the skill

### In Cursor Chat / Agent

1. **Automatic** — the agent discovers the skill from its description when you ask about product search, LangGraph, `/ask`, affiliates, etc.
2. **Explicit** — mention the skill in your prompt, e.g. *"use the deco-product-agent skill"* or *"@deco-product-agent"*.
3. **New Agent** — in Cursor Settings → Agents, create a custom agent and add instructions such as:
   > When working in this repo, follow the `deco-product-agent` skill for architecture, routing, and conventions.

### In Cursor Automations

Reference the skill in the automation prompt:

> Read and follow `.cursor/skills/deco-product-agent/SKILL.md` before changing `product-agent/`.

## Running the service agent (runtime)

The Python service is separate from the Cursor skill:

```bash
cd product-agent && uvicorn app.main:app --reload --port 8040
```

Supervisor integration: `PRODUTOS_URL=http://localhost:8040/ask`
