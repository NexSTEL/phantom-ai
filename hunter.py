"""DexPaprika token-level discovery for PHANTOM AI VIP."""
from __future__ import annotations
from typing import Any
import json, time
from urllib.parse import quote

API = "https://api.dexpaprika.com"
HEADERS = {"Accept":"application/json","User-Agent":"PHANTOM-AI/0.4.14"}
_TOKEN_CACHE = {}
_SCAN_CACHE = {}
_TOKEN_TTL = 300
_SCAN_TTL = 60
_STALE_TTL = 1800
_KV = None
_API_KEY = None
_KV_PREFIX = "phantom-ai:v1:"

NETWORKS = {"eth":"ethereum","ethereum":"ethereum","bsc":"bsc","bnb":"bsc","bnb chain":"bsc","sol":"solana","solana":"solana"}
NATIVE = {
 "ethereum":{"symbol":"ETH","name":"Ethereum","address":"0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"},
 "bsc":{"symbol":"BNB","name":"BNB","address":"0xbb4CdB9CBd36B01bD1cBaEBF2De08d9173bc095c"},
 "solana":{"symbol":"SOL","name":"Solana","address":"So11111111111111111111111111111111111111112"},
}
STABLE = {"USDT","USDC","USDC.E","USDCET","USDBC","DAI","BUSD","FDUSD","TUSD","USDE","USDS","USDP","FRAX","LUSD","USDD","PYUSD","USDY","EURC"}
WRAPPED_NATIVE = {"WETH","WBNB","WSOL","WSTETH","STETH","CBETH","WBTC","CBBTC"}

def configure_kv(namespace, api_key=None):
    global _KV, _API_KEY
    _KV = namespace
    _API_KEY = str(api_key).strip() if api_key else None

async def _kv_get(key):
    if _KV is None: return None
    try:
        value = await _KV.get(_KV_PREFIX+key,type="json")
        if isinstance(value,str):
            try: value=json.loads(value)
            except Exception: pass
        return value
    except Exception: return None

async def _kv_put(key,value,ttl=1800):
    if _KV is None: return False
    try:
        await _KV.put(_KV_PREFIX+key,json.dumps(value,separators=(",",":"),ensure_ascii=False),expiration_ttl=max(60,int(ttl)))
        return True
    except Exception: return False

async def kv_diagnostics():
    if _KV is None: return {"binding":"missing","read_write":False,"detail":"PHANTOM_CACHE binding is not available"}
    marker={"ok":True,"checked_at":int(time.time())}
    if not await _kv_put("diagnostics:binding-check",marker,120):
        return {"binding":"present","read_write":False,"detail":"KV write failed"}
    back=await _kv_get("diagnostics:binding-check")
    ok=isinstance(back,dict) and back.get("ok") is True
    return {"binding":"present","read_write":ok,"detail":"KV write and read-back succeeded" if ok else "KV read-back failed"}

async def _fetch_json(url):
    from workers import fetch
    headers=dict(HEADERS)
    if _API_KEY: headers["Authorization"]=_API_KEY
    response=await fetch(url,headers=headers)
    status=int(getattr(response,"status",0) or 0)
    retry=None
    try:
        raw=response.headers.get("Retry-After")
        if raw: retry=max(1,min(int(raw),3600))
    except Exception: pass
    if status<200 or status>=300: return status,None,retry
    return status,await response.json(),retry

def _num(v):
    try: return float(v or 0)
    except (TypeError,ValueError): return 0.0

def _rows(payload):
    if isinstance(payload,list): return payload
    if isinstance(payload,dict):
        for k in ("results","tokens","coins","data","items"):
            if isinstance(payload.get(k),list): return payload[k]
    return []

def _first(d,*keys):
    for k in keys:
        if isinstance(d,dict) and d.get(k) is not None: return d.get(k)
    return None

def _norm_token(row,network):
    address=_first(row,"address","id","token_address")
    symbol=_first(row,"symbol","ticker") or ""
    name=_first(row,"name","token_name") or symbol or (str(address)[:10] if address else "Unknown")
    # Provider fields are USD-denominated and token-aggregated across its pools.
    return {"chain":network,"address":address,"symbol":str(symbol).upper(),"name":name,
      "price_usd":_first(row,"price_usd","last_price_usd","price"),
      "liquidity_usd":_first(row,"liquidity_usd","liquidity"),
      "volume_24h_usd":_first(row,"volume_usd_24h","volume_24h_usd","volume_usd"),
      "price_change_24h":_first(row,"price_change_percentage_24h","price_change_24h"),
      "txns_24h":_first(row,"txns_24h","transactions_24h","transactions"),
      "fdv_usd":_first(row,"fdv_usd","market_cap_usd","fdv"),
      "source":"DexPaprika","url":f"https://dexpaprika.com/{network}/token/{address}" if address else None}

def _pool_rows(payload):
    if isinstance(payload,list): return payload
    if isinstance(payload,dict):
        for key in ("results","pools","data","items"):
            if isinstance(payload.get(key),list): return payload[key]
    return []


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


def _score(t):
    liq=_num(t.get("liquidity_usd")); vol=_num(t.get("volume_24h_usd"))
    chg=_num(t.get("price_change_24h")); tx=_num(t.get("txns_24h"))
    fdv=_num(t.get("fdv_usd")); ratio=vol/max(liq,1)
    score=0
    if liq>=250000: score+=12
    elif liq>=50000: score+=22
    elif liq>=10000: score+=25
    elif liq>=3000: score+=14
    else: score-=18
    if vol>=500000: score+=12
    elif vol>=50000: score+=18
    elif vol>=5000: score+=12
    elif vol>=1000: score+=5
    else: score-=12
    if ratio>=1.0: score+=15
    elif ratio>=0.25: score+=12
    elif ratio>=0.05: score+=7
    if tx>=5000: score+=12
    elif tx>=1000: score+=10
    elif tx>=100: score+=6
    elif tx>0: score+=2
    if 3<=chg<=40: score+=18
    elif 0<chg<3: score+=7
    elif 40<chg<=100: score+=8
    elif chg>100: score+=1
    elif chg < -30: score-=12
    # Lower priority for giant caps; do not make market-cap claims when absent.
    if fdv>5_000_000_000: score-=12
    elif 0<fdv<=100_000_000: score+=8
    elif 0<fdv<=500_000_000: score+=4
    return max(0,min(100,round(score)))

def _category(score,change,liquidity):
    if score>=68 and change>=8: return "BREAKOUT"
    if score>=55 and liquidity<500000: return "EARLY GEM"
    if score>=45: return "MOMENTUM"
    if score>=25: return "WATCH"
    return "LOW SIGNAL"

def _native_row(network):
    n=NATIVE[network]
    return {"chain":network,"address":n["address"],"symbol":n["symbol"],"name":n["name"],
      "is_native_reference":True,"source":"DexPaprika","url":f"https://dexpaprika.com/{network}/token/{n['address']}"}

async def _native_details(network):
    n=_native_row(network)
    url=f"{API}/networks/{quote(network,safe='_-')}/tokens/{quote(n['address'],safe='')}"
    status,payload,retry=await _fetch_json(url)
    if status<200 or status>=300 or not isinstance(payload,dict):
        n.update({"price_usd":None,"liquidity_usd":None,"volume_24h_usd":None,"price_change_24h":None,"reference_unavailable":True})
        return n
    n.update({"price_usd":_first(payload,"last_price_usd","price_usd"),
      "liquidity_usd":_first(payload,"liquidity_usd","liquidity"),
      "volume_24h_usd":_first(payload,"volume_usd_24h","volume_usd","volume_24h_usd"),
      "price_change_24h":_first(payload,"price_change_percentage_24h","price_change_24h"),
      "fdv_usd":_first(payload,"fdv_usd","market_cap_usd"),"reference_unavailable":False})
    return n


PUMP_API = "https://frontend-api-v3.pump.fun"

async def _fetch_pump(url):
    from workers import fetch
    response=await fetch(url,headers={"Accept":"application/json","User-Agent":"Mozilla/5.0 PHANTOM-AI/0.4.12"})
    status=int(getattr(response,"status",0) or 0)
    if status<200 or status>=300:
        return status,None
    return status,await response.json()

def _pump_score(row, graduated):
    """Rank migrated Pump.fun tokens using only metrics actually present in feed."""
    mc = _num(_first(row, "usd_market_cap", "market_cap_usd", "market_cap"))
    sol_res = _num(_first(row, "real_sol_reserves", "virtual_sol_reserves")) / 1_000_000_000
    vol = _num(_first(row, "volume_24h", "volume_24h_usd", "usd_volume_24h", "volume"))
    tx = _num(_first(row, "txns_24h", "transactions_24h", "trade_count", "num_txns"))
    buys = _num(_first(row, "buy_count_24h", "buys_24h", "buy_count"))
    sells = _num(_first(row, "sell_count_24h", "sells_24h", "sell_count"))
    replies = _num(_first(row, "reply_count", "replies"))
    change = _num(_first(row, "price_change_24h", "price_change_percentage_24h"))

    created = _num(_first(row, "created_timestamp", "created_at"))
    if created > 10_000_000_000:
        created /= 1000
    age_h = max(0, (time.time() - created) / 3600) if created else 0

    score = 0
    # Prefer established-but-still-small migrated tokens; penalize already huge caps.
    if 20_000 <= mc <= 150_000: score += 22
    elif 150_000 < mc <= 500_000: score += 18
    elif 500_000 < mc <= 1_500_000: score += 12
    elif 1_500_000 < mc <= 5_000_000: score += 6
    elif mc > 20_000_000: score -= 15
    elif mc and mc < 8_000: score -= 8

    # Volume relative to cap is more useful than raw volume alone.
    if vol > 0 and mc > 0:
        turnover = vol / mc
        if 0.15 <= turnover <= 1.5: score += 22
        elif 0.05 <= turnover < 0.15 or 1.5 < turnover <= 3: score += 14
        elif 0.02 <= turnover < 0.05: score += 7
        elif turnover > 5: score -= 8  # possible churn / wash activity
    elif vol > 0:
        score += 5

    if tx >= 1000: score += 15
    elif tx >= 300: score += 12
    elif tx >= 100: score += 8
    elif tx >= 30: score += 4

    if buys + sells > 0:
        buy_ratio = buys / (buys + sells)
        if 0.55 <= buy_ratio <= 0.75: score += 12
        elif 0.50 <= buy_ratio < 0.55 or 0.75 < buy_ratio <= 0.85: score += 6
        elif buy_ratio > 0.90: score -= 5  # unusually one-sided activity
        elif buy_ratio < 0.45: score -= 10

    # A healthy, moderate price trend beats an already vertical pump.
    if 3 <= change <= 25: score += 12
    elif 0 < change < 3: score += 6
    elif 25 < change <= 60: score += 5
    elif change > 100: score -= 12
    elif change < -15: score -= 12

    if age_h:
        if 2 <= age_h <= 72: score += 8
        elif age_h < 2: score += 3
        elif age_h <= 168: score += 4
        elif age_h > 720: score -= 8

    # Real SOL reserves are a liquidity proxy; don't invent a USD liquidity value.
    if sol_res >= 100: score += 8
    elif sol_res >= 30: score += 6
    elif sol_res >= 10: score += 3
    elif sol_res and sol_res < 5: score -= 10

    if replies >= 100: score += 3
    elif replies >= 20: score += 2
    if not graduated: score -= 20
    return max(0, min(100, round(score)))

async def _scan_tokens(limit=20):
    # Bounded Pump.fun discovery via its public board feeds.
    # Pull movers and newest listings, then keep only migrated (complete) coins.
    candidates=[]; request_count=0; errors=[]
    urls = [
      f"{PUMP_API}/coins/boards/movers?limit=100&offset=0&includeNsfw=false",
      f"{PUMP_API}/coins/boards/new?limit=100&offset=0&includeNsfw=false",
    ]
    for stage,url in (("movers",urls[0]),("new",urls[1])):
        status,payload=await _fetch_pump(url); request_count+=1
        if status<200 or status>=300:
            errors.append({"stage":stage,"http_status":status})
            continue
        for row in _rows(payload):
            if not isinstance(row,dict): continue
            address=_first(row,"mint","coinMint","address","id")
            if not address: continue
            # Pump.fun board feeds expose complete=true after bonding-curve migration.
            complete=_first(row,"complete","is_complete","graduated")
            if complete is not True and str(complete).lower() not in ("true","1","yes"): continue
            symbol=str(_first(row,"symbol","ticker") or "").upper()
            if not symbol or symbol in STABLE or symbol in WRAPPED_NATIVE: continue
            mc=_first(row,"usd_market_cap","market_cap_usd","market_cap")
            price=_first(row,"price_usd","price")
            item={"chain":"solana","address":address,"symbol":symbol,
              "name":_first(row,"name") or symbol,"price_usd":price,
              "liquidity_usd":_first(row,"liquidity_usd","liquidity"),
              "volume_24h_usd":_first(row,"volume_24h_usd","volume_24h","volume"),
              "price_change_24h":_first(row,"price_change_24h","price_change_percentage_24h"),
              "txns_24h":_first(row,"txns_24h","trade_count","num_txns"),
              "fdv_usd":mc,"market_cap_usd":mc,
              "graduated":True,"bonding_curve_progress":100.0,
              "stage":"PUMPSWAP","source":"Pump.fun",
              "url":f"https://pump.fun/coin/{address}"}
            item["hunter_score"]=_pump_score(row,True)
            item["hunter_category"]=_category(item["hunter_score"],_num(item.get("price_change_24h")),_num(item.get("liquidity_usd")))
            candidates.append(item)
    unique={}
    for item in candidates: unique[item["address"]]=item
    candidates=list(unique.values())
    candidates.sort(key=lambda t:(t["hunter_score"],_num(t.get("volume_24h_usd")),_num(t.get("market_cap_usd"))),reverse=True)
    selected=candidates[:max(1,min(int(limit),20))]
    status="success" if selected else ("error" if errors else "empty")
    return {"agent":"HUNTER","source":"Pump.fun","network":"solana",
      "status":status,"results_count":len(selected),"selected_token_count":len(selected),
      "unique_candidates":len(candidates),"provider_request_count":request_count,
      "stage_counts":{"bonding_curve":0,"graduated_pumpswap":len(candidates)},
      "network_errors":errors,"tokens":selected,
      "selection_method":"Two bounded Pump.fun board feeds (movers and newest), deduplicated; only complete=true migrated PumpSwap tokens are ranked."}

async def scan_latest(chain_id=None,limit=20):
    safe_limit=max(1,min(int(limit),20))
    now=time.monotonic(); cached=_SCAN_CACHE.get("global")
    if cached is None:
        persisted=await _kv_get("scan:vip:global")
        if isinstance(persisted,dict) and isinstance(persisted.get("data"),dict):
            cached=(now,persisted["data"]); _SCAN_CACHE["global"]=cached
    if cached and now-cached[0]<=_SCAN_TTL:
        d=dict(cached[1]); d["cache"]="fresh"; d["tokens"]=(d.get("tokens") or [])[:safe_limit]; d["results_count"]=len(d["tokens"]); return d
    stale=cached[1] if cached and now-cached[0]<=_STALE_TTL else None
    try:
        data=await _scan_tokens(safe_limit)
        if data.get("status")=="success":
            _SCAN_CACHE["global"]=(time.monotonic(),data)
            await _kv_put("scan:vip:global",{"saved_at":int(time.time()),"data":data},_STALE_TTL)
        data["cache"]="live"; return data
    except Exception as exc:
        if stale:
            d=dict(stale); d["cache"]="stale"; d["provider_error"]=str(exc)[:180]; d["tokens"]=(d.get("tokens") or [])[:safe_limit]; d["results_count"]=len(d["tokens"]); return d
        return {"agent":"HUNTER","source":"Pump.fun","network":"solana",
          "status":"rate_limited" if "429" in str(exc) else "error",
          "message":str(exc)[:200],"retry_later":"429" in str(exc),"tokens":[],"results_count":0,"provider_request_count":0}

# Legacy pool endpoint retained for direct token lookup compatibility.
async def get_token_pairs(token_address,chain_id=None):
    if not token_address or len(token_address)>100: raise ValueError("Invalid token address")
    network=NETWORKS.get((chain_id or "eth").strip().lower(),(chain_id or "ethereum").strip().lower())
    key=f"{network}:{token_address.lower()}"; now=time.monotonic(); cached=_TOKEN_CACHE.get(key)
    if cached and now-cached[0]<=_TOKEN_TTL: return cached[1]
    url=f"{API}/networks/{quote(network,safe='_-')}/pools/search?token_address={quote(token_address,safe='')}&limit=100"
    status,payload,retry=await _fetch_json(url)
    if status==429: raise RuntimeError("DexPaprika HTTP 429"+(f"; Retry-After {retry}s" if retry else ""))
    if status<200 or status>=300: raise RuntimeError(f"DexPaprika HTTP {status}")
    pairs=[]
    for p in _rows(payload):
        if not isinstance(p,dict): continue
        # The old pool normalizer is not used by VIP token-list scanning.
        toks=p.get("tokens") or []
        t0=p.get("token0") or (toks[0] if toks else {})
        t1=p.get("token1") or (toks[1] if len(toks)>1 else {})
        pairs.append({"chainId":network,"pairAddress":p.get("id"),"baseToken":t0,"quoteToken":t1,
          "priceUsd":p.get("price_usd"),"liquidity":{"usd":p.get("liquidity_usd")},
          "volume":{"h24":p.get("volume_usd_24h")},"priceChange":{"h24":p.get("price_change_percentage_24h")},
          "url":f"https://dexpaprika.com/{network}/pool/{p.get('id')}"})
    _TOKEN_CACHE[key]=(time.monotonic(),pairs)
    return pairs
