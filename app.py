
from fastapi import FastAPI, HTTPException, Query
import requests
from datetime import datetime, timezone

app = FastAPI(
    title="PHANTOM AI",
    description="Autonomous Crypto Intelligence",
    version="0.1.0"
)

DEX_API = "https://api.dexscreener.com/latest/dex/tokens/"

@app.get("/")
def home():
    return {
        "system": "PHANTOM AI",
        "version": "0.1.0",
        "status": "online",
        "agents": ["SENTINEL", "HUNTER", "OVERMIND"]
    }

@app.get("/health")
def health():
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

@app.get("/api/token/{token_address}")
def scan_token(
    token_address: str,
    chain_id: str = Query(default=None)
):
    if not token_address or len(token_address) > 100:
        raise HTTPException(
            status_code=400,
            detail="Invalid token address"
        )

    try:
        response = requests.get(
            DEX_API + token_address,
            timeout=15
        )
        response.raise_for_status()
        data = response.json()

    except requests.RequestException:
        raise HTTPException(
            status_code=503,
            detail="DexScreener connection failed"
        )

    pairs = data.get("pairs") or []

    if chain_id:
        pairs = [
            p for p in pairs
            if p.get("chainId", "").lower() == chain_id.lower()
        ]

    if not pairs:
        raise HTTPException(
            status_code=404,
            detail="No trading pairs found"
        )

    results = []

    for pair in pairs[:20]:
        liquidity = pair.get("liquidity") or {}
        volume = pair.get("volume") or {}
        base = pair.get("baseToken") or {}
        quote = pair.get("quoteToken") or {}

        results.append({
            "chain": pair.get("chainId"),
            "dex": pair.get("dexId"),
            "pair_address": pair.get("pairAddress"),
            "token": base.get("name"),
            "symbol": base.get("symbol"),
            "token_address": base.get("address"),
            "quote_token": quote.get("symbol"),
            "price_usd": pair.get("priceUsd"),
            "liquidity_usd": liquidity.get("usd"),
            "volume_24h_usd": volume.get("h24"),
            "price_change_24h": (
                pair.get("priceChange") or {}
            ).get("h24"),
            "pair_created_at": pair.get("pairCreatedAt"),
            "url": pair.get("url")
        })

    return {
        "system": "PHANTOM AI",
        "agent": "OVERMIND",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "results_count": len(results),
        "pairs": results,
        "notice": "Market data only. Not investment advice."
    }
