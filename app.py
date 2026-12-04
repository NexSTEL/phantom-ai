from datetime import datetime, timezone

import httpx
from fastapi import FastAPI, HTTPException, Query

from hunter import scan_latest
from overmind import analyze_pair
from sentinel import assess_pair

app = FastAPI(
    title="PHANTOM AI",
    description="Autonomous Crypto Intelligence",
    version="0.2.0",
)

DEX_API = "https://api.dexscreener.com/latest/dex/tokens/"


@app.get("/")
async def home():
    return {
        "system": "PHANTOM AI",
        "version": app.version,
        "status": "online",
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
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(DEX_API + token_address)
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"DexScreener returned HTTP {exc.response.status_code}",
        ) from exc
    except (httpx.RequestError, ValueError) as exc:
        raise HTTPException(
            status_code=503,
            detail="Could not retrieve valid data from DexScreener",
        ) from exc

    pairs = data.get("pairs") or []
    if chain_id:
        pairs = [
            pair for pair in pairs
            if (pair.get("chainId") or "").lower() == chain_id.lower()
        ]

    if not pairs:
        raise HTTPException(status_code=404, detail="No trading pairs found")

    results = []
    for pair in pairs[:20]:
        results.append({
            "market": {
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
            },
            "sentinel": assess_pair(pair),
            "overmind": analyze_pair(pair),
        })

    return {
        "system": "PHANTOM AI",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "results_count": len(results),
        "results": results,
        "notice": "Market data and heuristic screening only; not investment advice.",
    }


@app.get("/api/hunt")
async def hunt_tokens(
    chain_id: str | None = Query(default=None),
    limit: int = Query(default=10, ge=1, le=50),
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
        "HUNTER": "Latest DexScreener token-profile scanner",
        "OVERMIND": "Combined heuristic market assessment",
    }
