# PHANTOM AI — Cloudflare Python Workers

Version: 0.3.1

## Files
This package contains the complete application source for the Cloudflare Worker.
`requirements.txt` is intentionally omitted: dependencies are declared in `pyproject.toml`.

## HUNTER safeguards
- Uses one GeckoTerminal request per `/api/hunt` call.
- Scans one network per request (defaults to `eth`).
- Caps requested output to 5 tokens and processes at most 20 returned pool records.
- Uses a short timeout and no retry loop to avoid multiplying resource use.
- Returns structured JSON for HTTP and network errors.

## Endpoints
- `/` — service status
- `/health` — health check
- `/api/agents` — registered agents and data source
- `/api/hunt?limit=3` — small latest-pool scan (defaults to Ethereum)
- `/api/hunt?chain_id=base&limit=3` — scan another GeckoTerminal network
- `/api/token/{token_address}` — token pool lookup

## Important
The Worker 1102 incident cannot be conclusively attributed from the public error page alone.
Cloudflare Worker Logs are needed for a definitive runtime stack trace. This package reduces
the most obvious workload risks in the prior code, but a successful local test cannot prove
the live Cloudflare deployment will never hit platform resource limits.
