"""HUNTER market-data adapter using GeckoTerminal (CoinGecko Onchain API).

GeckoTerminal public API is beta and rate-limited. Requests are kept small and
the response is normalized to the pair format used by SENTINEL/OVERMIND.
"""
from __future__ import annotations

from typing import Any
import asyncio
from urllib.parse import quote

import httpx

API = "https://api.geckoterminal.com/api/v2"
HEADERS = {
    "Accept": "application/json;version=20230203",
    "User-Agent": "PHANTOM-AI/0.3",
}
TIMEOUT = httpx.Timeout(30.0, connect=15.0)
MAX_ATTEMPTS = 3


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
    relation = (
        (pool.get("relationships") or {}).get(key) or {}
    ).get("data") or {}
    return included.get(relation.get("id"), {})


def normalize_pool(pool: dict, included: dict | None = None,
                   target_address: str | None = None) -> dict:
    """Convert a GeckoTerminal pool resource to the internal pair schema."""
    included = included or {}
    attrs = pool.get("attributes") or {}
    base = _related_token(pool, "base_token", included)
    quote_token = _related_token(pool, "quote_token", included)

    base_address = (base.get("address") or "").lower()
    quote_address = (quote_token.get("address") or "").lower()
    target = (target_address or "").lower()

    price = attrs.get("base_token_price_usd")
    token = base
    quote = quote_token
    if target and target == quote_address:
        token, quote = quote_token, base
        price = attrs.get("quote_token_price_usd")

    pool_id = pool.get("id") or ""
    network = pool_id.split("_", 1)[0] if "_" in pool_id else None
    address = attrs.get("address") or (
        pool_id.split("_", 1)[1] if "_" in pool_id else None
    )
    volume = attrs.get("volume_usd") or {}
    changes = attrs.get("price_change_percentage") or {}

    return {
        "chainId": network,
        "dexId": ((pool.get("relationships") or {}).get("dex") or {})
                    .get("data", {}).get("id"),
        "pairAddress": address,
        "baseToken": {
            "address": token.get("address"),
            "name": token.get("name"),
            "symbol": token.get("symbol"),
        },
        "quoteToken": {
            "address": quote.get("address"),
            "name": quote.get("name"),
            "symbol": quote.get("symbol"),
        },
        "priceUsd": price,
        "liquidity": {"usd": attrs.get("reserve_in_usd")},
        "volume": {"h24": volume.get("h24")},
        "priceChange": {"h24": changes.get("h24")},
        "pairCreatedAt": attrs.get("pool_created_at"),
        "url": (
            f"https://www.geckoterminal.com/{network}/pools/{address}"
            if network and address else None
        ),
        "source": "GeckoTerminal",
    }


async def _get(client: httpx.AsyncClient, path: str, params: dict | None = None):
    """GET with bounded retries for transient connection/time-out failures."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = await client.get(f"{API}{path}", params=params)
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise ValueError("Unexpected GeckoTerminal response")
            return payload
        except (httpx.ConnectTimeout, httpx.ReadTimeout, httpx.ConnectError):
            if attempt >= MAX_ATTEMPTS:
                raise
            await asyncio.sleep(0.75 * attempt)
    raise RuntimeError("GeckoTerminal retry loop ended unexpectedly")


async def get_token_pairs(token_address: str, chain_id: str | None = None):
    """Find pools for a token address, optionally restricted to one network."""
    headers = HEADERS
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=headers,
                                 follow_redirects=True) as client:
        if chain_id:
            network = quote(chain_id.strip().lower(), safe="_-")
            address = quote(token_address.strip(), safe="xX")
            payload = await _get(
                client,
                f"/networks/{network}/tokens/{address}/pools",
                {"include": "base_token,quote_token,dex"},
            )
        else:
            payload = await _get(
                client,
                "/search/pools",
                {
                    "query": token_address.strip(),
                    "include": "base_token,quote_token,dex",
                },
            )

    included = _included_tokens(payload)
    resources = payload.get("data") or []
    pairs = []
    for resource in resources:
        if not isinstance(resource, dict):
            continue
        pair = normalize_pool(resource, included, token_address)
        addresses = {
            (pair.get("baseToken") or {}).get("address", "").lower(),
            (pair.get("quoteToken") or {}).get("address", "").lower(),
        }
        if token_address.lower() in addresses:
            pairs.append(pair)

    pairs.sort(
        key=lambda item: _number((item.get("liquidity") or {}).get("usd")),
        reverse=True,
    )
    return pairs


async def scan_latest(chain_id: str | None = None, limit: int = 10):
    """Scan GeckoTerminal's latest pools and return their base-token markets."""
    safe_limit = max(1, min(int(limit), 30))
    params = {"include": "base_token,quote_token,dex", "page": 1}
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, headers=HEADERS,
                                     follow_redirects=True) as client:
            path = "/networks/new_pools"
            if chain_id:
                network = quote(chain_id.strip().lower(), safe="_-")
                path = f"/networks/{network}/new_pools"
            payload = await _get(client, path, params)

        included = _included_tokens(payload)
        tokens = []
        seen = set()
        for resource in payload.get("data") or []:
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
            pair["baseToken"]["address"] = address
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
            "agent": "HUNTER",
            "source": "GeckoTerminal",
            "status": "success" if tokens else "empty",
            "results_count": len(tokens),
            "tokens": tokens,
            "notice": (
                "Latest indexed liquidity pools; this is not a guarantee "
                "that a token is new, safe, or legitimate."
            ),
        }
    except httpx.HTTPStatusError as exc:
        return {
            "agent": "HUNTER", "source": "GeckoTerminal", "status": "error",
            "http_status": exc.response.status_code,
            "message": "GeckoTerminal rejected the request",
            "tokens": [],
        }
    except (httpx.RequestError, ValueError) as exc:
        return {
            "agent": "HUNTER", "source": "GeckoTerminal", "status": "error",
            "message": f"GeckoTerminal request failed: {type(exc).__name__}",
            "tokens": [],
        }
