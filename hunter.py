"""Small, dependency-free GeckoTerminal adapter for Cloudflare Python Workers."""
from __future__ import annotations

from typing import Any
from urllib.parse import quote

API = "https://api.geckoterminal.com/api/v2"
HEADERS = {
    "Accept": "application/json;version=20230302",
    "User-Agent": "PHANTOM-AI/0.3.2",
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


def normalize_pool(pool: dict, included: dict | None = None,
                   target_address: str | None = None) -> dict:
    included = included or {}
    attrs = pool.get("attributes") or {}
    base = _related_token(pool, "base_token", included)
    quote_token = _related_token(pool, "quote_token", included)
    base_address = (base.get("address") or "").lower()
    quote_address = (quote_token.get("address") or "").lower()
    target = (target_address or "").lower()

    price = attrs.get("base_token_price_usd")
    token, quote_data = base, quote_token
    if target and target == quote_address:
        token, quote_data = quote_token, base
        price = attrs.get("quote_token_price_usd")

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
        "baseToken": {"address": token.get("address"), "name": token.get("name"), "symbol": token.get("symbol")},
        "quoteToken": {"address": quote_data.get("address"), "name": quote_data.get("name"), "symbol": quote_data.get("symbol")},
        "priceUsd": price,
        "liquidity": {"usd": attrs.get("reserve_in_usd")},
        "volume": {"h24": volume.get("h24")},
        "priceChange": {"h24": changes.get("h24")},
        "pairCreatedAt": attrs.get("pool_created_at"),
        "url": f"https://www.geckoterminal.com/{network}/pools/{address}" if network and address else None,
        "source": "GeckoTerminal",
    }


async def _get_json(url: str) -> dict:
    # Cloudflare's native fetch avoids installing httpx and its transitive packages
    # into the Pyodide runtime. This is the documented Python Workers FFI.
    from workers import fetch

    response = await fetch(url, headers=HEADERS)
    if not response.ok:
        raise RuntimeError(f"GeckoTerminal HTTP {response.status}")
    payload = await response.json()
    if not isinstance(payload, dict):
        raise ValueError("Unexpected GeckoTerminal response")
    return payload


async def get_token_pairs(token_address: str, chain_id: str | None = None):
    if not token_address or len(token_address) > 100:
        raise ValueError("Invalid token address")
    if chain_id:
        network = quote(chain_id.strip().lower(), safe="_-")
        address = quote(token_address.strip(), safe="xX")
        path = f"/networks/{network}/tokens/{address}/pools?include=base_token%2Cquote_token%2Cdex"
    else:
        query = quote(token_address.strip(), safe="")
        path = f"/search/pools?query={query}&include=base_token%2Cquote_token%2Cdex"
    payload = await _get_json(API + path)
    included = _included_tokens(payload)
    pairs = []
    target = token_address.lower()
    for resource in (payload.get("data") or [])[:20]:
        if not isinstance(resource, dict):
            continue
        pair = normalize_pool(resource, included, token_address)
        addresses = {
            ((pair.get("baseToken") or {}).get("address") or "").lower(),
            ((pair.get("quoteToken") or {}).get("address") or "").lower(),
        }
        if target in addresses:
            pairs.append(pair)
    pairs.sort(key=lambda item: _number((item.get("liquidity") or {}).get("usd")), reverse=True)
    return pairs


async def scan_latest(chain_id: str | None = None, limit: int = 3):
    safe_limit = max(1, min(int(limit), 3))
    network = quote((chain_id or "eth").strip().lower(), safe="_-")
    url = f"{API}/networks/{network}/new_pools?include=base_token%2Cquote_token%2Cdex&page=1"
    try:
        payload = await _get_json(url)
        included = _included_tokens(payload)
        tokens, seen = [], set()
        for resource in (payload.get("data") or [])[:10]:
            if not isinstance(resource, dict):
                continue
            pair = normalize_pool(resource, included)
            token = pair.get("baseToken") or {}
            address = token.get("address")
            chain = pair.get("chainId")
            key = (chain, (address or "").lower())
            if not address or key in seen:
                continue
            seen.add(key)
            tokens.append({
                "chain": chain,
                "name": token.get("name"),
                "symbol": token.get("symbol"),
                "address": address,
                "price_usd": pair.get("priceUsd"),
                "liquidity_usd": (pair.get("liquidity") or {}).get("usd"),
                "volume_24h_usd": (pair.get("volume") or {}).get("h24"),
                "price_change_24h": (pair.get("priceChange") or {}).get("h24"),
                "pair_address": pair.get("pairAddress"),
                "url": pair.get("url"),
                "source": "GeckoTerminal",
            })
            if len(tokens) >= safe_limit:
                break
        return {
            "agent": "HUNTER", "source": "GeckoTerminal", "network": network,
            "status": "success" if tokens else "empty", "results_count": len(tokens),
            "tokens": tokens,
            "notice": "A small sample of recent pools; not a guarantee of token safety or legitimacy.",
        }
    except Exception as exc:
        # Return a bounded, structured error instead of crashing the Worker.
        message = str(exc)[:180] or type(exc).__name__
        return {
            "agent": "HUNTER", "source": "GeckoTerminal", "network": network,
            "status": "error", "message": message, "tokens": [],
        }
