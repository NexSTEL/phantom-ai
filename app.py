"""Small standard-library router for PHANTOM AI (no FastAPI dependency)."""
from datetime import datetime, timezone
from urllib.parse import parse_qs

from hunter import get_token_pairs, scan_latest, kv_diagnostics
from overmind import analyze_pair
from sentinel import assess_pair

VERSION = "0.3.13"


def _now():
    return datetime.now(timezone.utc).isoformat()


def home():
    return {
        "system": "PHANTOM AI", "version": VERSION, "status": "online",
        "data_source": "GeckoTerminal", "agents": ["SENTINEL", "HUNTER", "OVERMIND"],
    }


def health():
    return {"status": "healthy", "version": VERSION, "timestamp": _now()}


def agents():
    return {
        "SENTINEL": "Preliminary liquidity, volume and price-movement screening",
        "HUNTER": "Latest DEX pools and token market data from GeckoTerminal",
        "OVERMIND": "Combined heuristic market assessment",
        "data_source": "GeckoTerminal",
    }


async def dispatch(path: str, query_string: str = ""):
    params = parse_qs(query_string)
    if path == "/":
        return home(), 200
    if path == "/health":
        return health(), 200
    if path == "/api/agents":
        return agents(), 200
    if path == "/api/cache/status":
        return {"system": "PHANTOM AI", "version": VERSION,
                "cache": await kv_diagnostics()}, 200
    if path == "/api/hunt":
        try:
            limit = int((params.get("limit") or ["30"])[0])
        except (TypeError, ValueError):
            return {"error": "limit must be an integer"}, 400
        if limit < 1 or limit > 30:
            return {"error": "limit must be between 1 and 30"}, 400
        chain_id = (params.get("chain_id") or [None])[0]
        data = await scan_latest(chain_id=chain_id, limit=limit)
        return {"system": "PHANTOM AI", "agent": "HUNTER", "timestamp": _now(), "data": data}, 200
    if path.startswith("/api/token/"):
        address = path[len("/api/token/"):]
        if not address or len(address) > 100:
            return {"error": "Invalid token address"}, 400
        chain_id = (params.get("chain_id") or [None])[0]
        try:
            pairs = await get_token_pairs(address, chain_id)
        except Exception as exc:
            # Surface the provider's bounded diagnostic instead of hiding it
            # behind RuntimeError, so future endpoint failures are actionable.
            detail = str(exc) or type(exc).__name__
            if "429" in detail or "rate-limit cooldown" in detail:
                return {"error": "GeckoTerminal rate limited", "detail": detail[:300],
                        "source": "GeckoTerminal", "retry_later": True}, 429
            return {"error": "GeckoTerminal request failed", "detail": detail[:300]}, 502
        if not pairs:
            return {"error": "No GeckoTerminal pools found for this token/network"}, 404
        results = []
        for pair in pairs[:10]:
            market = {
                "chain": pair.get("chainId"), "dex": pair.get("dexId"),
                "pair_address": pair.get("pairAddress"),
                "token": (pair.get("baseToken") or {}).get("name"),
                "symbol": (pair.get("baseToken") or {}).get("symbol"),
                "token_address": (pair.get("baseToken") or {}).get("address"),
                "quote_token": (pair.get("quoteToken") or {}).get("symbol"),
                "price_usd": pair.get("priceUsd"),
                "liquidity_usd": (pair.get("liquidity") or {}).get("usd"),
                "volume_24h_usd": (pair.get("volume") or {}).get("h24"),
                "price_change_24h": (pair.get("priceChange") or {}).get("h24"),
                "pair_created_at": pair.get("pairCreatedAt"),
                "url": pair.get("url"), "source": "GeckoTerminal",
            }
            results.append({"market": market, "sentinel": assess_pair(pair), "overmind": analyze_pair(pair)})
        return {
            "system": "PHANTOM AI", "source": "GeckoTerminal", "timestamp": _now(),
            "results_count": len(results), "results": results,
            "notice": "Heuristic market screening only; not a smart-contract audit or investment advice.",
        }, 200
    return {"error": "Not found", "path": path}, 404
