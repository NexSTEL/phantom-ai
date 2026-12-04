import httpx

PROFILE_API = "https://api.dexscreener.com/token-profiles/latest/v1"
TOKEN_API = "https://api.dexscreener.com/latest/dex/tokens/"


async def scan_latest(chain_id=None, limit=20):
    """
    HUNTER searches recently published token profiles.
    These are not necessarily newly created tokens.
    """
    results = []

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(PROFILE_API)
            response.raise_for_status()
            profiles = response.json()

            if not isinstance(profiles, list):
                profiles = []

            for profile in profiles:
                if not isinstance(profile, dict):
                    continue

                chain = profile.get("chainId")
                address = profile.get("tokenAddress")
                if not chain or not address:
                    continue

                if chain_id and chain.lower() != chain_id.lower():
                    continue

                try:
                    token_response = await client.get(TOKEN_API + address)
                    token_response.raise_for_status()
                    token_data = token_response.json()
                except (httpx.HTTPError, ValueError):
                    continue

                pairs = token_data.get("pairs") or []
                matching = [
                    pair for pair in pairs
                    if (pair.get("chainId") or "").lower() == chain.lower()
                ]
                if not matching:
                    continue

                def liquidity_value(pair):
                    try:
                        return float((pair.get("liquidity") or {}).get("usd") or 0)
                    except (TypeError, ValueError):
                        return 0.0

                pair = max(matching, key=liquidity_value)
                base = pair.get("baseToken") or {}
                liquidity = pair.get("liquidity") or {}
                volume = pair.get("volume") or {}

                results.append({
                    "chain": chain,
                    "name": base.get("name"),
                    "symbol": base.get("symbol"),
                    "address": address,
                    "price_usd": pair.get("priceUsd"),
                    "liquidity_usd": liquidity.get("usd"),
                    "volume_24h_usd": volume.get("h24"),
                    "url": pair.get("url"),
                    "profile_url": profile.get("url"),
                })

                if len(results) >= limit:
                    break

    except (httpx.HTTPError, ValueError):
        return {
            "agent": "HUNTER",
            "status": "error",
            "message": "Could not retrieve valid data from DexScreener",
            "tokens": [],
        }

    return {
        "agent": "HUNTER",
        "status": "success",
        "results_count": len(results),
        "tokens": results,
        "notice": "Recently published profiles, not necessarily newly created tokens.",
    }
