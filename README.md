# PHANTOM AI 0.3.2

Cloudflare Python Worker using the native Workers `fetch` API. Runtime dependencies are intentionally empty: no FastAPI, HTTPX, Pydantic, or ASGI adapter is installed into Pyodide.

## Endpoints
- `/` — service status
- `/health` — health check
- `/api/agents` — registered agents and data source
- `/api/hunt?limit=3&chain_id=eth` — bounded GeckoTerminal pool scan (max 3 results)
- `/api/token/{address}?chain_id=eth` — token pool lookup and heuristic assessment

SENTINEL and OVERMIND are heuristic market-screening components, not security audits or investment recommendations.
