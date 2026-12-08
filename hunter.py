"""GeckoTerminal-only market-data adapter for PHANTOM AI 0.3.13.
Token lookup tries the network-specific GeckoTerminal route first, then its
GeckoTerminal pool-search route when the first route fails or returns no match.
HTTP 429 is not retried, to avoid worsening provider rate limits.
"""
from __future__ import annotations

from typing import Any
import json
from urllib.parse import quote
import time

GECKO_API = "https://api.geckoterminal.com/api/v2"
HEADERS = {
    "Accept": "application/json;version=20230302",
    "User-Agent": "PHANTOM-AI/0.3.13",
}

# Best-effort per-isolate cache. Cloudflare may run multiple isolates, so this
# reduces repeat calls on warm isolates but is not a substitute for Workers KV.
_TOKEN_CACHE: dict[str, tuple[float, list[dict]]] = {}
_TOKEN_COOLDOWN: dict[str, float] = {}
_CACHE_TTL_SECONDS = 300
_STALE_TTL_SECONDS = 3600
# Last successful HUNTER scan is reused to avoid repeatedly hitting the
# public GeckoTerminal endpoint. This cache is per warm Cloudflare isolate.
_SCAN_CACHE: dict[str, tuple[float, dict]] = {}
_SCAN_COOLDOWN: dict[str, float] = {}
_SCAN_CACHE_TTL_SECONDS = 60
_SCAN_STALE_TTL_SECONDS = 1800
_KV = None
_KV_PREFIX = "phantom-ai:v1:"
_KV_LAST_ERROR = None
_KV_LAST_OK = None


def configure_kv(namespace):
    """Attach the Cloudflare KV namespace supplied by the Worker binding."""
    global _KV
    _KV = namespace


async def _kv_get(key: str):
    global _KV_LAST_ERROR, _KV_LAST_OK
    if _KV is None:
        _KV_LAST_ERROR = "PHANTOM_CACHE binding is not available"
        return None
    full_key = _KV_PREFIX + key
    try:
        try:
            value = await _KV.get(full_key, type="json")
        except TypeError:
            value = await _KV.get(full_key)
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except (TypeError, ValueError):
                pass
        _KV_LAST_OK = "get"
        _KV_LAST_ERROR = None
        return value
    except Exception as exc:
        _KV_LAST_ERROR = f"KV get failed: {type(exc).__name__}: {str(exc)[:160]}"
        return None


async def _kv_put(key: str, value, ttl: int):
    global _KV_LAST_ERROR, _KV_LAST_OK
    if _KV is None:
        _KV_LAST_ERROR = "PHANTOM_CACHE binding is not available"
        return False
    try:
        await _KV.put(
            _KV_PREFIX + key,
            json.dumps(value, separators=(",", ":"), ensure_ascii=False),
            expiration_ttl=max(60, int(ttl)),
        )
        _KV_LAST_OK = "put"
        _KV_LAST_ERROR = None
        return True
    except Exception as exc:
        _KV_LAST_ERROR = f"KV put failed: {type(exc).__name__}: {str(exc)[:160]}"
        return False


async def kv_diagnostics():
    """Safe read/write check for the configured KV binding; stores no user data."""
    if _KV is None:
        return {"binding": "missing", "read_write": False,
                "detail": "PHANTOM_CACHE binding is not available"}
    key = "diagnostics:binding-check"
    marker = {"ok": True, "checked_at": int(time.time())}
    wrote = await _kv_put(key, marker, 120)
    if not wrote:
        return {"binding": "present", "read_write": False,
                "detail": _KV_LAST_ERROR or "KV write failed"}
    read_back = await _kv_get(key)
    if not isinstance(read_back, dict) or read_back.get("ok") is not True:
        return {"binding": "present", "read_write": False,
                "detail": _KV_LAST_ERROR or "KV read-back did not match"}
    return {"binding": "present", "read_write": True,
            "detail": "KV write and read-back succeeded"}


async def _read_scan_cache(network: str):
    value = await _kv_get(f"scan:v2:{network}")
    if isinstance(value, dict) and isinstance(value.get("data"), dict):
        return value["data"]
    cached = _SCAN_CACHE.get(network)
    return cached[1] if cached else None


async def _write_scan_cache(network: str, data: dict):
    _SCAN_CACHE[network] = (time.monotonic(), data)
    await _kv_put(f"scan:v2:{network}", {"saved_at": int(time.time()), "data": data},
                  _SCAN_STALE_TTL_SECONDS)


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
    target = (target_address or "").lower()
    base_address = (base.get("address") or "").lower()
    quote_address = (quote_token.get("address") or "").lower()

    # GeckoTerminal reports base-token price by default. If the requested
    # token is on the quote side, orient the result around that token instead.
    token, other_token = base, quote_token
    price = attrs.get("base_token_price_usd")
    if target and target == quote_address and target != base_address:
        token, other_token = quote_token, base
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
        "baseToken": token,
        "quoteToken": other_token,
        "priceUsd": price,
        "liquidity": {"usd": attrs.get("reserve_in_usd")},
        "volume": {"h24": volume.get("h24")},
        "priceChange": {"h24": changes.get("h24")},
        "pairCreatedAt": attrs.get("pool_created_at"),
        "url": f"https://www.geckoterminal.com/{network}/pools/{address}" if network and address else None,
        "source": "GeckoTerminal",
    }


async def _fetch_json(url: str) -> tuple[int, Any, int | None]:
    from workers import fetch
    response = await fetch(url, headers=HEADERS)
    status = int(getattr(response, "status", 0) or 0)
    retry_after = None
    try:
        raw_retry = response.headers.get("Retry-After")
        if raw_retry:
            retry_after = max(1, min(int(raw_retry), 3600))
    except (AttributeError, TypeError, ValueError):
        pass
    if status < 200 or status >= 300:
        return status, None, retry_after
    payload = await response.json()
    return status, payload, retry_after


async def _scan_gecko(network: str, limit: int) -> dict:
    # Each GeckoTerminal page contains pools, not unique tokens. Collect unique
    # base-token addresses across up to three pages (three provider requests).
    tokens, seen = [], set()
    pages_scanned = 0
    pools_seen = 0

    for page in range(1, 4):
        url = (f"{GECKO_API}/networks/{quote(network, safe='_-')}/new_pools"
               f"?include=base_token%2Cquote_token%2Cdex&page={page}")
        status, payload, retry_after = await _fetch_json(url)
        pages_scanned += 1
        if status == 429:
            raise RuntimeError(
                f"GeckoTerminal HTTP 429 on page {page}"
                + (f"; Retry-After {retry_after}s" if retry_after else "")
            )
        if status < 200 or status >= 300:
            raise RuntimeError(f"GeckoTerminal HTTP {status} on page {page}")
        if not isinstance(payload, dict):
            raise ValueError("Unexpected GeckoTerminal response")

        included = _included_tokens(payload)
        resources = payload.get("data") or []
        pools_seen += len(resources)
        if not resources:
            break

        for resource in resources:
            if not isinstance(resource, dict):
                continue
            pair = normalize_pool(resource, included)
            token = pair.get("baseToken") or {}
            address = token.get("address")
            if not address:
                continue

            key = (pair.get("chainId") or network, address.lower())
            if key in seen:
                continue
            seen.add(key)

            # Preserve the normalized pair for /api/token, SENTINEL and OVERMIND.
            _TOKEN_CACHE[f"{network}:{address.lower()}"] = (time.monotonic(), [pair])
            tokens.append({
                "chain": pair.get("chainId") or network,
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
            if len(tokens) >= limit:
                break
        if len(tokens) >= limit:
            break

    for token in tokens:
        address = token.get("address")
        if address:
            cached = _TOKEN_CACHE.get(f"{network}:{address.lower()}")
            if cached:
                await _kv_put(
                    f"token:{network}:{address.lower()}",
                    {"saved_at": int(time.time()), "pairs": cached[1]},
                    _STALE_TTL_SECONDS,
                )

    return {
        "agent": "HUNTER",
        "source": "GeckoTerminal",
        "network": network,
        "status": "success" if tokens else "empty",
        "results_count": len(tokens),
        "pages_scanned": pages_scanned,
        "pools_seen": pools_seen,
        "unique_tokens_found": len(tokens),
        "provider_request_count": pages_scanned,
        "tokens": tokens,
    }


async def _parse_gecko_pairs(payload: Any, token_address: str) -> list[dict]:
    if not isinstance(payload, dict):
        raise ValueError("GeckoTerminal returned an unexpected response format")
    included = _included_tokens(payload)
    target = token_address.lower()
    pairs = []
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


async def get_token_pairs(token_address: str, chain_id: str | None = None):
    if not token_address or len(token_address) > 100:
        raise ValueError("Invalid token address")

    address = token_address.strip()
    cache_key = f"{(chain_id or '*').strip().lower()}:{address.lower()}"
    now = time.monotonic()
    cached = _TOKEN_CACHE.get(cache_key)
    if cached is None:
        persisted = await _kv_get(f"token:{(chain_id or '*').strip().lower()}:{address.lower()}")
        if isinstance(persisted, dict) and isinstance(persisted.get("pairs"), list):
            _TOKEN_CACHE[cache_key] = (now, persisted["pairs"])
            cached = _TOKEN_CACHE[cache_key]
    if cached and now - cached[0] <= _CACHE_TTL_SECONDS:
        return cached[1]

    stale_pairs = None
    if cached and now - cached[0] <= _STALE_TTL_SECONDS:
        stale_pairs = cached[1]

    cooldown_until = _TOKEN_COOLDOWN.get(cache_key, 0.0)
    if now < cooldown_until:
        if stale_pairs is not None:
            return stale_pairs
        wait = max(1, int(cooldown_until - now))
        raise RuntimeError(f"GeckoTerminal rate-limit cooldown; retry in about {wait}s")

    include = "include=base_token%2Cquote_token%2Cdex"
    errors = []

    async def request_and_parse(url: str, route_name: str):
        status, payload, retry_after = await _fetch_json(url)
        if status == 429:
            cooldown = retry_after or 60
            _TOKEN_COOLDOWN[cache_key] = time.monotonic() + cooldown
            await _kv_put(f"cooldown:token:{cache_key}", {"until": int(time.time()) + cooldown}, cooldown + 60)
            if stale_pairs is not None:
                return stale_pairs
            persisted = await _kv_get(f"token:{(chain_id or '*').strip().lower()}:{address.lower()}")
            if isinstance(persisted, dict) and isinstance(persisted.get("pairs"), list):
                return persisted["pairs"]
            raise RuntimeError(f"GeckoTerminal HTTP 429; cooldown {cooldown}s")
        if status < 200 or status >= 300:
            raise RuntimeError(f"GeckoTerminal {route_name} HTTP {status}")
        pairs = await _parse_gecko_pairs(payload, address)
        if pairs:
            _TOKEN_CACHE[cache_key] = (time.monotonic(), pairs)
            await _kv_put(f"token:{(chain_id or '*').strip().lower()}:{address.lower()}",
                          {"saved_at": int(time.time()), "pairs": pairs},
                          _STALE_TTL_SECONDS)
            _TOKEN_COOLDOWN.pop(cache_key, None)
            return pairs
        return None

    if chain_id:
        network = quote(chain_id.strip().lower(), safe="_-")
        encoded_address = quote(address, safe="xX")
        direct_url = f"{GECKO_API}/networks/{network}/tokens/{encoded_address}/pools?{include}"
        try:
            pairs = await request_and_parse(direct_url, "token-pools")
            if pairs is not None:
                return pairs
            errors.append("network token-pools route returned no matching pool")
        except Exception as exc:
            message = str(exc) or type(exc).__name__
            if "429" in message or "cooldown" in message:
                raise RuntimeError(message) from exc
            errors.append(message[:160])

    # Only use the alternate GeckoTerminal route for non-429 failures or a
    # successful empty response. Never send a second request after HTTP 429.
    search_url = f"{GECKO_API}/search/pools?query={quote(address, safe='')}&{include}"
    try:
        pairs = await request_and_parse(search_url, "pool-search")
        if pairs is not None:
            return pairs
        errors.append("pool-search route returned no matching pool")
    except Exception as exc:
        message = str(exc) or type(exc).__name__
        if "429" in message or "cooldown" in message:
            raise RuntimeError(message) from exc
        errors.append(message[:160])

    if stale_pairs is not None:
        return stale_pairs
    if errors:
        raise RuntimeError("GeckoTerminal lookup failed: " + " | ".join(errors))
    return []


async def scan_latest(chain_id: str | None = None, limit: int = 30):
    safe_limit = max(1, min(int(limit), 30))
    network = (chain_id or "eth").strip().lower()
    now = time.monotonic()
    cached = _SCAN_CACHE.get(network)
    if cached is None:
        persisted = await _read_scan_cache(network)
        if persisted is not None:
            _SCAN_CACHE[network] = (now, persisted)
            cached = _SCAN_CACHE[network]
    if cached and now - cached[0] <= _SCAN_CACHE_TTL_SECONDS:
        data = dict(cached[1])
        data["cache"] = "fresh"
        data["status"] = "success" if data.get("tokens") else data.get("status", "empty")
        return {**data, "tokens": (data.get("tokens") or [])[:safe_limit],
                "results_count": len((data.get("tokens") or [])[:safe_limit])}

    stale_data = None
    if cached and now - cached[0] <= _SCAN_STALE_TTL_SECONDS:
        stale_data = cached[1]

    cooldown_until = _SCAN_COOLDOWN.get(network, 0.0)
    if now < cooldown_until:
        if stale_data is not None:
            data = dict(stale_data)
            data["cache"] = "stale"
            data["provider_status"] = "rate_limited"
            data["tokens"] = (data.get("tokens") or [])[:safe_limit]
            data["results_count"] = len(data["tokens"])
            return data
        wait = max(1, int(cooldown_until - now))
        return {"agent": "HUNTER", "source": "GeckoTerminal", "network": network,
                "status": "rate_limited", "message": f"GeckoTerminal cooldown; retry in about {wait}s",
                "retry_later": True, "tokens": [], "results_count": 0}

    try:
        result = await _scan_gecko(network, safe_limit)
        if result.get("status") == "success":
            await _write_scan_cache(network, result)
            _SCAN_COOLDOWN.pop(network, None)
            result = dict(result)
            result["cache"] = "live"
        return result
    except Exception as gecko_error:
        message = str(gecko_error) or type(gecko_error).__name__
        if "429" in message:
            _SCAN_COOLDOWN[network] = time.monotonic() + 60
            await _kv_put(f"cooldown:scan:{network}", {"until": int(time.time()) + 60}, 120)
            if stale_data is None:
                stale_data = await _read_scan_cache(network)
            if stale_data is not None:
                data = dict(stale_data)
                data["cache"] = "stale"
                data["provider_status"] = "rate_limited"
                data["tokens"] = (data.get("tokens") or [])[:safe_limit]
                data["results_count"] = len(data["tokens"])
                return data
            return {
                "agent": "HUNTER", "source": "GeckoTerminal", "network": network,
                "status": "rate_limited", "message": "GeckoTerminal HTTP 429; no fresh scan available yet",
                "retry_later": True, "tokens": [], "results_count": 0,
            }
        if stale_data is not None:
            data = dict(stale_data)
            data["cache"] = "stale"
            data["provider_status"] = "error"
            data["tokens"] = (data.get("tokens") or [])[:safe_limit]
            data["results_count"] = len(data["tokens"])
            return data
        return {
            "agent": "HUNTER", "source": "GeckoTerminal", "network": network,
            "status": "error", "message": message[:180], "tokens": [],
            "results_count": 0,
        }
