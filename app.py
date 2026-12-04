from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Query
import httpx

from hunter import get_token_pairs, scan_latest
from overmind import analyze_pair
from sentinel import assess_pair

app = FastAPI(
    title="PHANTOM AI",
    description="Autonomous Crypto Intelligence",
    version="0.3.0",
)


@app.get("/")
async def home():
    return {
        "system": "PHANTOM AI",
        "version": app.version,
        "status": "online",
        "data_source": "GeckoTerminal",
        "agents": ["SENTINEL", "HUNTER", "OVERMIND"],
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/token/{token_address}")
async def scan_token(
    token_address: str,
    chain_id: str | None = Query(default=None),
):
    if not token_address or len(token_address) > 100:
        raise HTTPException(status_code=400, detail="Invalid token address")

    try:
        pairs = await get_token_pairs(token_address, chain_id)
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"GeckoTerminal returned HTTP {exc.response.status_code}",
        ) from exc
    except (httpx.RequestError, ValueError) as exc:
        raise HTTPException(
            status_code=503,
            detail=f"GeckoTerminal request failed: {type(exc).__name__}",
        ) from exc

    if not pairs:
        raise HTTPException(
            status_code=404,
            detail="No GeckoTerminal pools found for this token/network",
        )

    results = []
    for pair in pairs[:20]:
        market = {
            "chain": pair.get("chainId"),
            "dex": pair.get("dexId"),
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
            "url": pair.get("url"),
            "source": "GeckoTerminal",
        }
        results.append({
            "market": market,
            "sentinel": assess_pair(pair),
            "overmind": analyze_pair(pair),
        })

    return {
        "system": "PHANTOM AI",
        "source": "GeckoTerminal",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "results_count": len(results),
        "results": results,
        "notice": (
            "Market data and heuristic screening only; not a smart-contract "
            "audit or investment advice."
        ),
    }


@app.get("/api/hunt")
async def hunt_tokens(
    chain_id: str | None = Query(default=None),
    limit: int = Query(default=10, ge=1, le=30),
):
    result = await scan_latest(chain_id=chain_id, limit=limit)
    return {
        "system": "PHANTOM AI",
        "agent": "HUNTER",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "data": result,
    }


@app.get("/api/agents")
async def agents():
    return {
        "SENTINEL": "Preliminary liquidity, volume and price-movement screening",
        "HUNTER": "Latest DEX pools and token market data from GeckoTerminal",
        "OVERMIND": "Combined heuristic market assessment",
        "data_source": "GeckoTerminal",
    }
