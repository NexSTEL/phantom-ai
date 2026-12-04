
import requests

PROFILE_API = (
    "https://api.dexscreener.com/token-profiles/latest/v1"
)

TOKEN_API = (
    "https://api.dexscreener.com/latest/dex/tokens/"
)


def scan_latest(chain_id=None, limit=20):
    """
    HUNTER - searches recently published token profiles.
    Returns market information when available.
    """

    try:
        response = requests.get(
            PROFILE_API,
            timeout=15
        )
        response.raise_for_status()
        profiles = response.json()

    except requests.RequestException:
        return {
            "agent": "HUNTER",
            "status": "error",
            "message": "Could not retrieve latest profiles",
            "tokens": []
        }

    if not isinstance(profiles, list):
        profiles = []

    results = []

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
            token_response = requests.get(
                TOKEN_API + address,
                timeout=10
            )
            token_response.raise_for_status()
            token_data = token_response.json()

        except requests.RequestException:
            continue

        pairs = token_data.get("pairs") or []

        matching = [
            p for p in pairs
            if p.get("chainId", "").lower() == chain.lower()
        ]

        if not matching:
            continue

        pair = max(
            matching,
            key=lambda p: float(
                (p.get("liquidity") or {}).get("usd") or 0
            )
        )

        liquidity = pair.get("liquidity") or {}
        volume = pair.get("volume") or {}

        results.append({
            "chain": chain,
            "name": (
                pair.get("baseToken") or {}
            ).get("name"),
            "symbol": (
                pair.get("baseToken") or {}
            ).get("symbol"),
            "address": address,
            "price_usd": pair.get("priceUsd"),
            "liquidity_usd": liquidity.get("usd"),
            "volume_24h_usd": volume.get("h24"),
            "url": pair.get("url"),
            "profile_url": profile.get("url")
        })

        if len(results) >= limit:
            break

    return {
        "agent": "HUNTER",
        "status": "success",
        "results_count": len(results),
        "tokens": results,
        "notice": (
            "Recently published profiles, "
            "not necessarily newly created tokens."
        )
    }
