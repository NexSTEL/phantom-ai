"""HUNTER market-data adapter for Cloudflare Python Workers.

Primary provider: GeckoTerminal. If its public API rate-limits the Worker
(HTTP 429), use DexScreener as a bounded fallback. All requests use the
Cloudflare Workers native fetch API; no third-party runtime dependencies.
"""
from __future__ import annotations

from typing import Any
from urllib.parse import quote

GECKO_API = "https://api.geckoterminal.com/api/v2"
DEX_API = "https://api.dexscreener.com"
HEADERS = {
    "Accept": "application/json;version=20230302",
    "User-Agent": "PHANTOM-AI/0.3.3",
}

# GeckoTerminal network slugs differ from DexScreener chain IDs.
DEX_CHAIN_IDS = {
    "eth": "ethereum", "ethereum": "ethereum",
    "bsc": "bsc", "polygon_pos": "polygon", "polygon": "polygon",
    "arbitrum": "arbitrum", "optimism": "optimism",
    "base": "base", "avalanche": "avalanche",
    "solana": "solana", "ton": "ton",
}


def _number(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def _included_tokens(payload: dict) -> dict:
    result = {}
    for item in payload.get("included") or []:
        if not isinstance(item, dict) or item.get("type") != "token":
            continue
        attrs = item.get("attributes") or {}
        result[item.get("id")] = {
            "address": attrs.get("address"),
            "name": attrs.get("name"),
            "symbol": attrs.get("symbol"),
        }
    return result


def _related_token(pool: dict, key: str, included: dict) -> dict:
    relation = ((pool.get("relationships") or {}).get(key) or {}).get("data") or {}
    return included.get(relation.get("id"), {})


def normalize_pool(pool: dict, included: dict | None = None) -> dict:
    included = included or {}
    attrs = pool.get("attributes") or {}
    base = _related_token(pool, "base_token", included)
    quote_token = _related_token(pool, "quote_token", included)
    pool_id = pool.get("id") or ""
    network = pool_id.split("_", 1)[0] if "_" in pool_id else None
    address = attrs.get("address") or (pool_id.split("_", 1)[1] if "_" in pool_id else None)
    volume = attrs.get("volume_usd") or {}
    changes = attrs.get("price_change_percentage") or {}
    dex = ((pool.get("relationships") or {}).get("dex") or {}).get("data") or {}
    return {
        "chainId": network,
        "dexId": dex.get("id"),
        "pairAddress": address,
        "baseToken": base,
        "quoteToken": quote_token,
        "priceUsd": attrs.get("base_token_price_usd"),
        "liquidity": {"usd": attrs.get("reserve_in_usd")},
        "volume": {"h24": volume.get("h24")},
        "priceChange": {"h24": changes.get("h24")},
        "pairCreatedAt": attrs.get("pool_created_at"),
        "url": f"https://www.geckoterminal.com/{network}/pools/{address}" if network and address else None,
        "source": "GeckoTerminal",
    }


async def _fetch_json(url: str) -> tuple[int, Any]:
    from workers import fetch
    response = await fetch(url, headers=HEADERS)
    status = int(getattr(response, "status", 0) or 0)
    if status < 200 or status >= 300:
        return status, None
    payload = await response.json()
    return status, payload


async def _scan_gecko(network: str, limit: int) -> dict:
    url = (f"{GECKO_API}/networks/{quote(network, safe='_-')}/new_pools"
           "?include=base_token%2Cquote_token%2Cdex&page=1")
    status, payload = await _fetch_json(url)
    if status == 429:
        raise RuntimeError("GeckoTerminal HTTP 429")
    if status < 200 or status >= 300:
        raise RuntimeError(f"GeckoTerminal HTTP {status}")
    if not isinstance(payload, dict):
        raise ValueError("Unexpected GeckoTerminal response")

    included = _included_tokens(payload)
    tokens, seen = [], set()
    for resource in (payload.get("data") or [])[:20]:
        if not isinstance(resource, dict):
            continue
        pair = normalize_pool(resource, included)
        token = pair.get("baseToken") or {}
        address = token.get("address")
        key = (pair.get("chainId"), (address or "").lower())
        if not address or key in seen:
            continue
        seen.add(key)
        tokens.append({
            "chain": pair.get("chainId"), "name": token.get("name"),
            "symbol": token.get("symbol"), "address": address,
            "price_usd": pair.get("priceUsd"),
            "liquidity_usd": (pair.get("liquidity") or {}).get("usd"),
            "volume_24h_usd": (pair.get("volume") or {}).get("h24"),
            "price_change_24h": (pair.get("priceChange") or {}).get("h24"),
            "pair_address": pair.get("pairAddress"), "url": pair.get("url"),
            "source": "GeckoTerminal",
        })
        if len(tokens) >= limit:
            break
    return {"agent": "HUNTER", "source": "GeckoTerminal", "network": network,
            "status": "success" if tokens else "empty", "results_count": len(tokens),
            "tokens": tokens}


async def _scan_dexscreener(network: str, limit: int) -> dict:
    chain = DEX_CHAIN_IDS.get(network.lower(), network.lower())
    status, profiles = await _fetch_json(f"{DEX_API}/token-profiles/latest/v1")
    if status == 429:
        raise RuntimeError("DexScreener HTTP 429")
    if status < 200 or status >= 300:
        raise RuntimeError(f"DexScreener profiles HTTP {status}")
    if isinstance(profiles, dict):
        profiles = profiles.get("profiles") or profiles.get("tokens") or []
    if not isinstance(profiles, list):
        raise ValueError("Unexpected DexScreener profiles response")

    addresses = []
    for profile in profiles:
        if not isinstance(profile, dict):
            continue
        profile_chain = str(profile.get("chainId") or "").lower()
        address = profile.get("tokenAddress")
        if profile_chain == chain and isinstance(address, str) and address not in addresses:
            addresses.append(address)
        if len(addresses) >= min(limit, 3):
            break
    if not addresses:
        return {"agent": "HUNTER", "source": "DexScreener", "network": network,
                "status": "empty", "results_count": 0, "tokens": [],
                "notice": "No recent token profiles matched this network."}

    joined = ",".join(quote(address, safe="") for address in addresses)
    status, pairs = await _fetch_json(f"{DEX_API}/tokens/v1/{quote(chain, safe='')}/{joined}")
    if status == 429:
        raise RuntimeError("DexScreener HTTP 429")
    if status < 200 or status >= 300:
        raise RuntimeError(f"DexScreener token lookup HTTP {status}")
    if not isinstance(pairs, list):
        pairs = []

    best = {}
    for pair in pairs:
        if not isinstance(pair, dict) or str(pair.get("chainId") or "").lower() != chain:
            continue
        address = (pair.get("baseToken") or {}).get("address")
        if not address:
            continue
        key = address.lower()
        if key not in best or _number((pair.get("liquidity") or {}).get("usd")) > _number((best[key].get("liquidity") or {}).get("usd")):
            best[key] = pair

    tokens = []
    for address in addresses:
        pair = best.get(address.lower())
        if not pair:
            continue
        base = pair.get("baseToken") or {}
        tokens.append({
            "chain": pair.get("chainId"), "name": base.get("name"),
            "symbol": base.get("symbol"), "address": base.get("address") or address,
            "price_usd": pair.get("priceUsd"),
            "liquidity_usd": (pair.get("liquidity") or {}).get("usd"),
            "volume_24h_usd": (pair.get("volume") or {}).get("h24"),
            "price_change_24h": (pair.get("priceChange") or {}).get("h24"),
            "pair_address": pair.get("pairAddress"), "url": pair.get("url"),
            "source": "DexScreener",
        })
    return {"agent": "HUNTER", "source": "DexScreener", "network": network,
            "status": "success" if tokens else "empty", "results_count": len(tokens),
            "tokens": tokens,
            "notice": "Fallback provider used because GeckoTerminal was unavailable or rate-limited."}


async def get_token_pairs(token_address: str, chain_id: str | None = None):
    if not token_address or len(token_address) > 100:
        raise ValueError("Invalid token address")
    path = (f"/networks/{quote(chain_id.strip().lower(), safe='_-')}/tokens/"
            f"{quote(token_address.strip(), safe='xX')}/pools?include=base_token%2Cquote_token%2Cdex") if chain_id else (
            f"/search/pools?query={quote(token_address.strip(), safe='')}&include=base_token%2Cquote_token%2Cdex")
    status, payload = await _fetch_json(GECKO_API + path)
    if status == 429:
        raise RuntimeError("GeckoTerminal HTTP 429")
    if status < 200 or status >= 300 or not isinstance(payload, dict):
        raise RuntimeError(f"GeckoTerminal HTTP {status}")
    included = _included_tokens(payload)
    pairs = [normalize_pool(item, included) for item in (payload.get("data") or [])[:20] if isinstance(item, dict)]
    target = token_address.lower()
    pairs = [p for p in pairs if target in {
        ((p.get("baseToken") or {}).get("address") or "").lower(),
        ((p.get("quoteToken") or {}).get("address") or "").lower()}]
    pairs.sort(key=lambda item: _number((item.get("liquidity") or {}).get("usd")), reverse=True)
    return pairs


async def scan_latest(chain_id: str | None = None, limit: int = 3):
    safe_limit = max(1, min(int(limit), 3))
    network = (chain_id or "eth").strip().lower()
    try:
        return await _scan_gecko(network, safe_limit)
    except Exception as gecko_error:
        # Do not retry a 429 immediately; switch providers to avoid worsening it.
        try:
            result = await _scan_dexscreener(network, safe_limit)
            result["fallback_reason"] = str(gecko_error)[:120]
            return result
        except Exception as fallback_error:
            return {
                "agent": "HUNTER", "source": "none", "network": network,
                "status": "error",
                "message": f"GeckoTerminal: {str(gecko_error)[:100]}; DexScreener fallback: {str(fallback_error)[:100]}",
                "tokens": [],
            }
