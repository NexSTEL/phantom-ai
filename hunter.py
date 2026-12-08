"""DexPaprika DEX data adapter for PHANTOM AI 0.4.0.
Uses DexPaprika REST API. No GeckoTerminal or DexScreener fallback.
"""
from __future__ import annotations
from typing import Any
import json, time
from urllib.parse import quote

API = "https://api.dexpaprika.com"
HEADERS = {"Accept": "application/json", "User-Agent": "PHANTOM-AI/0.4.0"}
_TOKEN_CACHE: dict[str, tuple[float, list[dict]]] = {}
_SCAN_CACHE: dict[str, tuple[float, dict]] = {}
_TOKEN_TTL = 300
_SCAN_TTL = 60
_STALE_TTL = 1800
_KV = None
_API_KEY = None
_KV_PREFIX = "phantom-ai:v1:"

# Gecko-style aliases accepted by the existing PHANTOM API are mapped to DexPaprika IDs.
NETWORKS = {
    "eth": "ethereum", "ethereum": "ethereum",
    "bsc": "bsc", "bnb": "bsc", "bnb chain": "bsc",
    "sol": "solana", "solana": "solana",
}

def configure_kv(namespace, api_key=None):
    global _KV, _API_KEY
    _KV = namespace
    _API_KEY = str(api_key).strip() if api_key else None

async def _kv_get(key):
    if _KV is None: return None
    try:
        value = await _KV.get(_KV_PREFIX + key, type="json")
        if isinstance(value, str):
            try: value = json.loads(value)
            except Exception: pass
        return value
    except Exception: return None

async def _kv_put(key, value, ttl=1800):
    if _KV is None: return False
    try:
        await _KV.put(_KV_PREFIX + key, json.dumps(value, separators=(",", ":"), ensure_ascii=False), expiration_ttl=max(60, int(ttl)))
        return True
    except Exception: return False

async def kv_diagnostics():
    if _KV is None: return {"binding":"missing","read_write":False,"detail":"PHANTOM_CACHE binding is not available"}
    marker = {"ok":True,"checked_at":int(time.time())}
    if not await _kv_put("diagnostics:binding-check", marker, 120):
        return {"binding":"present","read_write":False,"detail":"KV write failed"}
    back = await _kv_get("diagnostics:binding-check")
    return {"binding":"present","read_write":isinstance(back,dict) and back.get("ok") is True,
            "detail":"KV write and read-back succeeded" if isinstance(back,dict) and back.get("ok") is True else "KV read-back failed"}

async def _fetch_json(url):
    from workers import fetch
    headers = dict(HEADERS)
    # DexPaprika expects the raw key as the complete Authorization value.
    # Do not prepend "Bearer" or any other scheme.
    if _API_KEY:
        headers["Authorization"] = _API_KEY
    response = await fetch(url, headers=headers)
    status = int(getattr(response, "status", 0) or 0)
    retry = None
    try:
        raw = response.headers.get("Retry-After")
        if raw: retry = max(1, min(int(raw), 3600))
    except Exception: pass
    if status < 200 or status >= 300: return status, None, retry
    return status, await response.json(), retry

def _num(v):
    try: return float(v or 0)
    except (TypeError, ValueError): return 0.0

def _pick(d, *keys):
    for k in keys:
        if d.get(k) is not None: return d.get(k)
    return None

def _normalize_pool(pool: dict, network: str, target: str | None = None):
    tokens = pool.get("tokens") or []
    t0 = pool.get("token0") or (tokens[0] if len(tokens)>0 else {})
    t1 = pool.get("token1") or (tokens[1] if len(tokens)>1 else {})
    if not isinstance(t0,dict): t0={}
    if not isinstance(t1,dict): t1={}
    target_l = (target or "").lower()
    a0 = str(_pick(t0,"address","id") or "")
    a1 = str(_pick(t1,"address","id") or "")
    base, quote_t = t0, t1
    if target_l and a1.lower() == target_l and a0.lower() != target_l:
        base, quote_t = t1, t0
    address = _pick(pool,"id","address","pool_address")
    price = _pick(pool,"price_usd","token_price_usd")
    volume = _pick(pool,"volume_usd_24h","volume_24h_usd","volume_usd")
    liquidity = _pick(pool,"liquidity_usd","tvl_usd","reserve_usd")
    change = _pick(pool,"price_change_percentage_24h","price_change_24h","price_change")
    return {
        "chainId": network, "dexId": _pick(pool,"dex_id","dex_name","dex"),
        "pairAddress": address,
        "baseToken": {"address":_pick(base,"address","id"),"name":base.get("name"),
                      "symbol":base.get("symbol"),"has_image":base.get("has_image")},
        "quoteToken": {"address":_pick(quote_t,"address","id"),"name":quote_t.get("name"),
                       "symbol":quote_t.get("symbol"),"has_image":quote_t.get("has_image")},
        "priceUsd": price, "liquidity":{"usd":liquidity}, "volume":{"h24":volume},
        "priceChange":{"h24":change},
        "pairCreatedAt":_pick(pool,"created_at","pool_created_at"),
        "url":f"https://dexpaprika.com/{network}/pool/{address}" if address else None,
        "source":"DexPaprika"
    }

def _pool_rows(payload):
    if isinstance(payload,list): return payload
    if isinstance(payload,dict):
        for k in ("results","pools","data","items"):
            if isinstance(payload.get(k),list): return payload[k]
    return []

async def _scan_dexpaprika(network: str, limit: int):
    # DexPaprika search results are cursor-paginated. Continue until we have
    # the requested number of unique base tokens or the provider has no page.
    # A free API key is required for requests after the first page.
    tokens, seen = [], set()
    cursor = None
    pools_seen = 0
    pages_scanned = 0
    max_pages = 5

    while len(tokens) < limit and pages_scanned < max_pages:
        query = "order_by=volume_usd_24h&sort=desc&limit=100"
        if cursor:
            query += "&cursor=" + quote(str(cursor), safe="")
        url = f"{API}/networks/{quote(network,safe='_-')}/pools/search?{query}"
        status, payload, retry = await _fetch_json(url)
        pages_scanned += 1
        if status == 429:
            raise RuntimeError(f"DexPaprika HTTP 429" + (f"; Retry-After {retry}s" if retry else ""))
        if status < 200 or status >= 300:
            raise RuntimeError(f"DexPaprika HTTP {status}")
        rows = _pool_rows(payload)
        pools_seen += len(rows)

        for pool in rows:
            if not isinstance(pool, dict):
                continue
            pair = _normalize_pool(pool, network)
            token = pair.get("baseToken") or {}
            address = token.get("address")
            if not address:
                continue
            key = str(address).lower()
            if key in seen:
                continue
            seen.add(key)
            _TOKEN_CACHE[f"{network}:{key}"] = (time.monotonic(), [pair])
            tokens.append({
                "chain": network, "name": token.get("name"),
                "symbol": token.get("symbol"), "address": address,
                "price_usd": pair.get("priceUsd"),
                "liquidity_usd": (pair.get("liquidity") or {}).get("usd"),
                "volume_24h_usd": (pair.get("volume") or {}).get("h24"),
                "price_change_24h": (pair.get("priceChange") or {}).get("h24"),
                "pair_address": pair.get("pairAddress"), "url": pair.get("url"),
                "source": "DexPaprika"
            })
            if len(tokens) >= limit:
                break

        if len(tokens) >= limit:
            break
        if not isinstance(payload, dict) or not payload.get("has_next_page"):
            break
        cursor = payload.get("next_cursor")
        if not cursor:
            break

    for token in tokens:
        cache_key = f"{network}:{token['address'].lower()}"
        cached = _TOKEN_CACHE.get(cache_key)
        if cached:
            await _kv_put(
                f"token:{network}:{token['address'].lower()}",
                {"saved_at": int(time.time()), "pairs": cached[1]},
                _STALE_TTL
            )
    return {
        "agent": "HUNTER", "source": "DexPaprika", "network": network,
        "status": "success" if tokens else "empty",
        "results_count": len(tokens), "pages_scanned": pages_scanned,
        "pools_seen": pools_seen, "unique_tokens_found": len(tokens),
        "provider_request_count": pages_scanned, "tokens": tokens
    }

async def scan_latest(chain_id: str | None = None, limit: int = 30):
    safe_limit=max(1,min(int(limit),30)); network=NETWORKS.get((chain_id or "eth").strip().lower(),(chain_id or "ethereum").strip().lower())
    now=time.monotonic(); cached=_SCAN_CACHE.get(network)
    if cached is None:
        persisted=await _kv_get(f"scan:dexpaprika:{network}")
        if isinstance(persisted,dict) and isinstance(persisted.get("data"),dict):
            cached=(now,persisted["data"]); _SCAN_CACHE[network]=cached
    if cached and now-cached[0] <= _SCAN_TTL:
        d=dict(cached[1]); d["cache"]="fresh"; d["tokens"]=(d.get("tokens") or [])[:safe_limit]; d["results_count"]=len(d["tokens"]); return d
    stale=cached[1] if cached and now-cached[0] <= _STALE_TTL else None
    try:
        data=await _scan_dexpaprika(network,safe_limit)
        if data.get("status")=="success":
            _SCAN_CACHE[network]=(time.monotonic(),data)
            await _kv_put(f"scan:dexpaprika:{network}",{"saved_at":int(time.time()),"data":data},_STALE_TTL)
        data["cache"]="live"; return data
    except Exception as exc:
        if stale:
            d=dict(stale); d["cache"]="stale"; d["provider_error"]=str(exc)[:180]; d["tokens"]=(d.get("tokens") or [])[:safe_limit]; d["results_count"]=len(d["tokens"]); return d
        return {"agent":"HUNTER","source":"DexPaprika","network":network,"status":"rate_limited" if "429" in str(exc) else "error",
            "message":str(exc)[:200],"retry_later":"429" in str(exc),"tokens":[],"results_count":0}

async def get_token_pairs(token_address: str, chain_id: str | None = None):
    if not token_address or len(token_address)>100: raise ValueError("Invalid token address")
    address=token_address.strip(); network=NETWORKS.get((chain_id or "eth").strip().lower(),(chain_id or "ethereum").strip().lower())
    key=f"{network}:{address.lower()}"; now=time.monotonic(); cached=_TOKEN_CACHE.get(key)
    if cached and now-cached[0] <= _TOKEN_TTL: return cached[1]
    persisted=await _kv_get(f"token:{network}:{address.lower()}")
    if isinstance(persisted,dict) and isinstance(persisted.get("pairs"),list): return persisted["pairs"]
    url=(f"{API}/networks/{quote(network,safe='_-')}/pools/search"
         f"?token_address={quote(address,safe='')}&limit=100")
    status,payload,retry=await _fetch_json(url)
    if status==429: raise RuntimeError(f"DexPaprika HTTP 429" + (f"; Retry-After {retry}s" if retry else ""))
    if status<200 or status>=300: raise RuntimeError(f"DexPaprika HTTP {status}")
    pairs=[]
    for pool in _pool_rows(payload):
        if isinstance(pool,dict): pairs.append(_normalize_pool(pool,network,address))
    if not pairs and isinstance(payload,dict) and payload.get("address"):
        pairs=[_normalize_pool(payload,network,address)]
    _TOKEN_CACHE[key]=(time.monotonic(),pairs)
    if pairs: await _kv_put(f"token:{network}:{address.lower()}",{"saved_at":int(time.time()),"pairs":pairs},_STALE_TTL)
    return pairs
