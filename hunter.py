"""PHANTOM AI HUNTER — multi-source discovery of migrated Pump.fun / PumpSwap tokens.

Focus:
  - Solana tokens that have completed bonding-curve migration (complete=true)
  - Multiple discovery feeds (not a single static list)
  - KV-backed history for novelty / change detection
  - Reference token profile used only for comparison, never for ranking bonus
  - Transparent scoring with missing-data flags

Not financial advice.
"""
from __future__ import annotations

import json
import time
from typing import Any
from urllib.parse import quote

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

PUMP_API = "https://frontend-api-v3.pump.fun"
DEXSCREENER_API = "https://api.dexscreener.com"
GECKO_API = "https://api.geckoterminal.com/api/v2"

REFERENCE_TOKEN_MINT = "Bv1a7cEj5aRnJQhMw4kRQqAFesMSd5LwcDnUzq52BMmr"

HEADERS = {
    "Accept": "application/json",
    "User-Agent": "PHANTOM-AI/1.0 (Cloudflare-Worker; research)",
}

_KV = None
_API_KEY = None
_KV_PREFIX = "phantom-ai:v1:"

_SCAN_CACHE: dict[str, tuple[float, Any]] = {}
_REF_CACHE: dict[str, tuple[float, Any]] = {}
_SCAN_TTL = 45
_REF_TTL = 300
_HISTORY_TTL = 86400 * 7  # 7 days
_STALE_TTL = 900

SOLANA_CHAIN_PREFIXES = ("solana", "solana:")


# ---------------------------------------------------------------------------
# KV / config
# ---------------------------------------------------------------------------

def configure_kv(namespace, api_key=None):
    global _KV, _API_KEY
    _KV = namespace
    _API_KEY = str(api_key).strip() if api_key else None


async def _kv_get(key: str):
    if _KV is None:
        return None
    try:
        value = await _KV.get(_KV_PREFIX + key, type="json")
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except Exception:
                pass
        return value
    except Exception:
        return None


async def _kv_put(key: str, value, ttl: int = 1800) -> bool:
    if _KV is None:
        return False
    try:
        await _KV.put(
            _KV_PREFIX + key,
            json.dumps(value, separators=(",", ":"), ensure_ascii=False),
            expiration_ttl=max(60, int(ttl)),
        )
        return True
    except Exception:
        return False


async def kv_diagnostics():
    if _KV is None:
        return {
            "binding": "missing",
            "read_write": False,
            "detail": "PHANTOM_CACHE binding is not available",
        }
    marker = {"ok": True, "checked_at": int(time.time())}
    if not await _kv_put("diagnostics:binding-check", marker, 120):
        return {"binding": "present", "read_write": False, "detail": "KV write failed"}
    back = await _kv_get("diagnostics:binding-check")
    ok = isinstance(back, dict) and back.get("ok") is True
    return {
        "binding": "present",
        "read_write": ok,
        "detail": "KV write and read-back succeeded" if ok else "KV read-back failed",
    }


# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------

async def _fetch_json(url: str, extra_headers: dict | None = None):
    from workers import fetch

    headers = dict(HEADERS)
    if extra_headers:
        headers.update(extra_headers)
    if _API_KEY:
        headers["Authorization"] = _API_KEY
    try:
        response = await fetch(url, headers=headers)
        status = int(getattr(response, "status", 0) or 0)
        if status < 200 or status >= 300:
            return status, None
        return status, await response.json()
    except Exception:
        return 0, None


def _num(v) -> float | None:
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _first(d: dict, *keys):
    for k in keys:
        if isinstance(d, dict) and d.get(k) is not None:
            return d.get(k)
    return None


def _rows(payload) -> list:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for k in ("coins", "results", "tokens", "pairs", "data", "items"):
            val = payload.get(k)
            if isinstance(val, list):
                return val
            # GeckoTerminal style
            if k == "data" and isinstance(val, list):
                return val
    return []


def _is_solana(row: dict) -> bool:
    chain = str(_first(row, "chain_id", "chainId", "chain") or "").lower()
    if any(chain.startswith(p) for p in SOLANA_CHAIN_PREFIXES):
        return True
    # Pump.fun legacy / pure Solana mints are base58-ish and often lack eip155
    mint = str(_first(row, "mint", "address", "id") or "")
    if mint.startswith("0x"):
        return False
    launchpad = str(_first(row, "launchpad", "platform") or "").lower()
    if launchpad in ("pump", "pumpswap", ""):
        # Prefer explicit solana, otherwise accept non-0x mints from pump boards
        if "solana" in chain or chain == "" or chain == "solana:5eykt4usfv8p8njdtrepy1vzqkqzkvdp":
            return True
    return False


def _is_graduated(row: dict) -> bool:
    complete = _first(row, "complete", "is_complete", "graduated")
    if complete is True:
        return True
    if str(complete).lower() in ("true", "1", "yes"):
        return True
    # graduated_timestamp present is a strong signal
    if _first(row, "graduated_timestamp", "graduated_at"):
        return True
    return False


# ---------------------------------------------------------------------------
# Reference profile
# ---------------------------------------------------------------------------

async def build_reference_profile() -> dict[str, Any]:
    """Fetch live profile for the mandatory reference mint. No ranking bonus."""
    now = time.monotonic()
    cached = _REF_CACHE.get("ref")
    if cached and now - cached[0] <= _REF_TTL:
        return cached[1]

    persisted = await _kv_get("reference:profile")
    if isinstance(persisted, dict) and persisted.get("mint") == REFERENCE_TOKEN_MINT:
        age = time.time() - float(persisted.get("fetched_at") or 0)
        if age < _REF_TTL:
            _REF_CACHE["ref"] = (now, persisted)
            return persisted

    profile: dict[str, Any] = {
        "mint": REFERENCE_TOKEN_MINT,
        "available": False,
        "source": None,
        "fetched_at": int(time.time()),
        "error": None,
    }

    # DexScreener is the most reliable public source for this mint
    status, payload = await _fetch_json(
        f"{DEXSCREENER_API}/latest/dex/tokens/{REFERENCE_TOKEN_MINT}"
    )
    if status == 200 and isinstance(payload, dict):
        pairs = payload.get("pairs") or []
        sol_pairs = [
            p
            for p in pairs
            if isinstance(p, dict) and str(p.get("chainId", "")).lower() == "solana"
        ]
        if not sol_pairs and pairs:
            sol_pairs = [p for p in pairs if isinstance(p, dict)]

        if sol_pairs:
            # Prefer highest liquidity pair
            def liq_key(p):
                return float(((p.get("liquidity") or {}).get("usd")) or 0)

            best = max(sol_pairs, key=liq_key)
            base = best.get("baseToken") or {}
            profile.update(
                {
                    "available": True,
                    "source": "DexScreener",
                    "symbol": base.get("symbol"),
                    "name": base.get("name"),
                    "price_usd": _num(best.get("priceUsd")),
                    "liquidity_usd": _num((best.get("liquidity") or {}).get("usd")),
                    "volume_24h_usd": _num((best.get("volume") or {}).get("h24")),
                    "price_change_24h": _num((best.get("priceChange") or {}).get("h24")),
                    "market_cap_usd": _num(best.get("marketCap") or best.get("fdv")),
                    "fdv_usd": _num(best.get("fdv")),
                    "pair_address": best.get("pairAddress"),
                    "dex_id": best.get("dexId"),
                    "pair_url": best.get("url"),
                    "txns_24h_buys": _num(
                        ((best.get("txns") or {}).get("h24") or {}).get("buys")
                    ),
                    "txns_24h_sells": _num(
                        ((best.get("txns") or {}).get("h24") or {}).get("sells")
                    ),
                    "pair_created_at": best.get("pairCreatedAt"),
                    "pairs_found": len(sol_pairs),
                }
            )
            # age from pairCreatedAt (ms)
            created = best.get("pairCreatedAt")
            if created:
                try:
                    age_h = (time.time() * 1000 - float(created)) / 3_600_000
                    profile["age_hours"] = round(age_h, 1)
                except Exception:
                    pass
        else:
            profile["error"] = "No pairs returned by DexScreener for reference mint"
    else:
        profile["error"] = f"DexScreener HTTP {status} for reference mint"

    _REF_CACHE["ref"] = (now, profile)
    await _kv_put("reference:profile", profile, _REF_TTL)
    return profile


def compare_to_reference(token: dict, ref: dict) -> dict[str, Any]:
    """Feature comparison only. Never awards score bonus to the reference mint."""
    if not ref or not ref.get("available"):
        return {
            "available": False,
            "reason": ref.get("error") if ref else "Reference profile not loaded",
            "notes": [],
        }

    notes = []
    dims = []

    def cmp_num(label, t_val, r_val, higher_better=True):
        t = _num(t_val)
        r = _num(r_val)
        if t is None or r is None or r == 0:
            return
        ratio = t / r
        if higher_better:
            if ratio >= 1.5:
                notes.append(f"{label}: candidate notably higher than reference ({ratio:.2f}x)")
            elif ratio <= 0.4:
                notes.append(f"{label}: candidate notably lower than reference ({ratio:.2f}x)")
            else:
                notes.append(f"{label}: similar order of magnitude to reference ({ratio:.2f}x)")
        dims.append(
            {
                "dimension": label,
                "candidate": t,
                "reference": r,
                "ratio": round(ratio, 3),
            }
        )

    cmp_num("market_cap_usd", token.get("market_cap_usd"), ref.get("market_cap_usd"))
    cmp_num("liquidity_usd", token.get("liquidity_usd"), ref.get("liquidity_usd"))
    cmp_num("volume_24h_usd", token.get("volume_24h_usd"), ref.get("volume_24h_usd"))
    cmp_num(
        "age_hours",
        token.get("age_hours"),
        ref.get("age_hours"),
        higher_better=False,
    )

    return {
        "available": True,
        "reference_mint": REFERENCE_TOKEN_MINT,
        "reference_symbol": ref.get("symbol"),
        "reference_source": ref.get("source"),
        "reference_fetched_at": ref.get("fetched_at"),
        "dimensions": dims,
        "notes": notes,
        "disclaimer": (
            "Comparison only. Reference token receives no ranking bonus "
            "and is not promoted automatically."
        ),
    }


# ---------------------------------------------------------------------------
# Scoring helpers
# ---------------------------------------------------------------------------

def _market_score(row: dict, graduated: bool) -> tuple[float, list[str], list[str]]:
    """Observable market strength. Missing fields earn no bonus and are listed."""
    mc = _num(_first(row, "usd_market_cap", "market_cap_usd", "market_cap", "fdv_usd"))
    liq = _num(_first(row, "liquidity_usd", "usd_liquidity", "liquidity"))
    vol = _num(_first(row, "volume_24h_usd", "volume_24h", "usd_volume_24h", "volume"))
    buys = _num(_first(row, "buys_24h", "buy_count_24h", "buy_count"))
    sells = _num(_first(row, "sells_24h", "sell_count_24h", "sell_count"))
    change = _num(_first(row, "price_change_24h", "price_change_percentage_24h", "change_24h"))
    swaps = _num(_first(row, "swaps_24h", "txns_24h", "transactions_24h"))
    real_sol = _num(_first(row, "real_sol_reserves"))
    if real_sol is not None and real_sol > 1_000:
        # sometimes given in lamports
        real_sol = real_sol / 1_000_000_000

    score = 28
    evidence: list[str] = []
    missing: list[str] = []

    if mc is None:
        missing.append("market_cap_usd")
    elif 25_000 <= mc <= 800_000:
        score += 14
        evidence.append(f"MC in active discovery band (${mc:,.0f})")
    elif 800_000 < mc <= 4_000_000:
        score += 8
    elif mc > 25_000_000:
        score -= 10
        evidence.append("Very large reported MC for early discovery")
    elif 0 < mc < 8_000:
        score -= 8

    if liq is None:
        missing.append("liquidity_usd")
        if real_sol is not None and real_sol >= 20:
            score += 4
            evidence.append(f"Real SOL reserves ~{real_sol:.1f}")
    elif liq >= 100_000:
        score += 16
        evidence.append(f"Strong liquidity (${liq:,.0f})")
    elif liq >= 25_000:
        score += 11
        evidence.append(f"Solid liquidity (${liq:,.0f})")
    elif liq >= 5_000:
        score += 5
    elif liq > 0:
        score -= 8
        evidence.append("Thin liquidity")

    if vol is None:
        missing.append("volume_24h_usd")
    elif mc and mc > 0:
        ratio = vol / mc
        if 0.08 <= ratio <= 0.9:
            score += 12
            evidence.append(f"Healthy vol/MC ({ratio:.2f})")
        elif 0.03 <= ratio < 0.08 or 0.9 < ratio <= 1.8:
            score += 6
        elif ratio > 5:
            score -= 8
            evidence.append("Extreme vol/MC ratio")

    if buys is not None and sells is not None and (buys + sells) > 0:
        br = buys / (buys + sells)
        if 0.52 <= br <= 0.75:
            score += 12
            evidence.append(f"Buy flow {br*100:.0f}%")
        elif 0.45 <= br < 0.52 or 0.75 < br <= 0.85:
            score += 5
        elif br > 0.93 or br < 0.38:
            score -= 10
            evidence.append("Skewed buy/sell flow")
    else:
        if buys is None:
            missing.append("buys_24h")
        if sells is None:
            missing.append("sells_24h")

    if swaps is not None:
        if swaps >= 400:
            score += 8
        elif swaps >= 100:
            score += 4
    else:
        missing.append("swaps_24h")

    age_h = _num(_first(row, "age_hours"))
    if change is not None:
        if 8 <= change <= 35:
            score += 14
            evidence.append("Controlled positive momentum")
        elif 3 <= change < 8:
            score += 8
        elif 35 < change <= 60:
            score += 4
        elif change > 100 or change < -15:
            score -= 12
            evidence.append("Extreme or negative move")
        # Strong recovery pattern
        if age_h is not None and 12 <= age_h <= 96 and 5 <= change <= 50 and vol is not None and vol > 20000:
            score += 12
            evidence.append("Strong post-graduation recovery")
        # Early accumulation signal
        if buys is not None and sells is not None and buys > sells * 1.3 and vol is not None and vol > 10000:
            score += 8
            evidence.append("Buy pressure exceeding sells")
    else:
        missing.append("price_change_24h")

    if not graduated:
        score -= 35
        evidence.append("Not marked as migrated/graduated")

    return max(0, min(100, round(score))), evidence, missing


def _project_and_narrative(row: dict) -> dict[str, Any]:
    """Score project footprint + narrative cues from available metadata only.

    Does not fetch external websites or social posts (Workers timeout / ToS limits).
    Explicitly separates presence-of-link from verified content quality.
    """
    description = str(_first(row, "description", "bio", "about") or "").strip()
    website = _first(row, "website", "website_url")
    twitter = _first(row, "twitter", "twitter_url", "x")
    telegram = _first(row, "telegram", "telegram_url")
    github = _first(row, "github", "github_url")
    replies = _num(_first(row, "reply_count", "replies"))
    holders = _num(_first(row, "holder_count", "holders", "num_holders"))

    score = 0
    evidence: list[str] = []
    available = False

    if description:
        available = True
        words = len(description.split())
        if words >= 50:
            score += 22
            evidence.append("Detailed project story in metadata")
        elif words >= 20:
            score += 14
            evidence.append("Project description present")
        else:
            score += 6
            evidence.append("Short description only")

    if website:
        available = True
        score += 9
        evidence.append("Website URL listed (content not fetched)")
    if twitter:
        available = True
        score += 8
        evidence.append("X/Twitter listed (content not fetched)")
    if telegram:
        available = True
        score += 6
        evidence.append("Telegram listed (content not fetched)")
    if github:
        available = True
        score += 8
        evidence.append("GitHub listed (content not fetched)")

    if replies is not None:
        available = True
        if replies >= 120:
            score += 14
            evidence.append(f"Strong reply count ({int(replies)})")
        elif replies >= 30:
            score += 9
            evidence.append(f"Community replies ({int(replies)})")
        elif replies >= 5:
            score += 4

    if holders is not None:
        available = True
        if holders >= 1200:
            score += 12
            evidence.append(f"Broad holders ({int(holders)})")
        elif holders >= 300:
            score += 8
            evidence.append(f"Developing holders ({int(holders)})")
        elif holders >= 60:
            score += 4

    # Narrative theme detection (keyword groups — heuristic only)
    narrative_score = None
    narrative_hits: list[str] = []
    if description:
        lower = " " + description.lower() + " "
        groups = {
            "meme/culture": ("meme", "community", "mascot", "culture", "viral", "movement"),
            "utility/tool": ("tool", "platform", "utility", "app", "protocol", "build"),
            "story/lore": ("story", "lore", "origin", "mission", "vision"),
            "theme": (" ai ", "gaming", "game", "defi", "infra", "creator", "art", "nft"),
        }
        for label, terms in groups.items():
            if any(t in lower for t in terms):
                narrative_hits.append(label)
        narrative_score = 0
        narrative_score += min(25, len(description.split()) // 3)
        narrative_score += min(35, len(narrative_hits) * 12)
        narrative_score = min(100, narrative_score)
        if narrative_hits:
            evidence.append("Narrative themes: " + ", ".join(narrative_hits))
            available = True

    return {
        "project_score": min(100, score) if available else None,
        "narrative_score": narrative_score,
        "project_data_available": available,
        "project_evidence": evidence,
        "project_description": description[:600] if description else None,
        "website": website,
        "twitter": twitter,
        "telegram": telegram,
        "github": github,
        "reply_count": replies,
        "holder_count": holders,
        "narrative_hits": narrative_hits,
        "notice": (
            "Project/narrative scores use only metadata returned by discovery APIs. "
            "Website and social content are not fetched or verified in this Worker."
        ),
    }


def _horizon_scores(
    row: dict,
    market_score: float,
    project_score: float | None,
    narrative_score: float | None,
) -> dict[str, Any]:
    """Three separate horizons. Explicitly not calibrated probabilities."""
    change = _num(_first(row, "price_change_24h", "price_change_percentage_24h", "change_24h")) or 0
    replies = _num(_first(row, "reply_count", "replies")) or 0
    holders = _num(_first(row, "holder_count", "holders")) or 0
    project = project_score if project_score is not None else 30
    narrative = narrative_score if narrative_score is not None else 30

    short = max(
        0,
        min(
            100,
            round(
                market_score * 0.68
                + max(0, min(100, 50 + change)) * 0.22
                + min(100, replies / 2) * 0.10
            ),
        ),
    )
    mid = max(
        0,
        min(
            100,
            round(
                market_score * 0.45
                + project * 0.28
                + narrative * 0.17
                + min(100, holders / 12) * 0.10
            ),
        ),
    )
    longer = max(
        0,
        min(
            100,
            round(
                project * 0.36
                + narrative * 0.30
                + min(100, holders / 10) * 0.20
                + min(100, replies / 2) * 0.14
            ),
        ),
    )

    # Confidence per horizon depends on which inputs were real
    def conf(*needed_present: bool) -> str:
        n = sum(1 for x in needed_present if x)
        if n == len(needed_present):
            return "MEDIUM"
        if n >= len(needed_present) // 2:
            return "LOW"
        return "VERY LOW"

    return {
        "short_term_1_2d": {
            "score": short,
            "focus": "Market momentum, flow, short-horizon activity",
            "confidence": conf(
                _num(_first(row, "volume_24h_usd", "volume_24h")) is not None,
                _num(_first(row, "price_change_24h", "price_change_percentage_24h")) is not None,
            ),
        },
        "mid_term_3_7d": {
            "score": mid,
            "focus": "Market + project footprint + early community",
            "confidence": conf(
                project_score is not None,
                _num(_first(row, "holder_count", "holders")) is not None,
            ),
        },
        "longer_term_weeks": {
            "score": longer,
            "focus": "Narrative, project metadata quality, holder distribution signals",
            "confidence": conf(project_score is not None, narrative_score is not None),
        },
        "disclaimer": (
            "Horizon scores are transparent heuristics, not calibrated probabilities "
            "of success. They have not been back-tested against historical outcomes."
        ),
    }


def _category(score: float) -> str:
    if score >= 75:
        return "BREAKOUT"
    if score >= 65:
        return "EARLY GEM"
    if score >= 50:
        return "MOMENTUM"
    if score >= 35:
        return "WATCH"
    return "LOW SIGNAL"


def _age_hours(row: dict) -> float | None:
    ts = _first(row, "graduated_timestamp", "created_timestamp", "created_at", "pairCreatedAt")
    if ts is None:
        return None
    try:
        t = float(ts)
        # ms vs s heuristic
        if t > 1e12:
            t = t / 1000.0
        return max(0.0, round((time.time() - t) / 3600.0, 2))
    except Exception:
        return None


def _normalize_candidate(row: dict, source_tag: str) -> dict[str, Any] | None:
    address = _first(row, "mint", "coinMint", "address", "id", "tokenAddress")
    if not address:
        return None
    address = str(address)

    chain = str(_first(row, "chain_id", "chainId", "chain") or "").lower()
    if chain and "solana" not in chain and chain not in ("bsc", "bnb", ""):
        return None
    # Allow non-Pump.fun tokens if they come from DEX sources and have real trading data
    is_pump_graduated = _is_graduated(row)
    is_dex_source = "dexscreener" in source_tag or "gecko" in source_tag
    has_trading = _num(_first(row, "liquidity_usd", "volume_24h_usd", "volume_24h")) is not None
    if not is_pump_graduated and not (is_dex_source and has_trading):
        return None

    symbol = str(_first(row, "symbol", "ticker") or "")[:20]
    name = str(_first(row, "name", "token_name") or symbol or address[:8])[:80]

    market_score, market_evidence, market_missing = _market_score(row, graduated=is_pump_graduated)
    proj = _project_and_narrative(row)

    total = market_score
    if proj["project_data_available"] and proj["project_score"] is not None:
        total = round(
            market_score * 0.38
            + (proj["project_score"] or 0) * 0.20
            + (proj["narrative_score"] or 0) * 0.26
            + min(100, (_num(proj.get("reply_count")) or 0) * 0.6) * 0.16
        )
    total = max(0, min(100, total))

    age_h = _age_hours(row)
    item = {
        "address": address,
        "mint": address,
        "symbol": symbol.upper() if symbol else "?",
        "name": name,
        "chain": "bsc" if "bsc" in str(source_tag) or "bnb" in str(source_tag) else "solana",
        "source": source_tag,
        "source_detail": _first(row, "launchpad", "platform") or "pump",
        "price_usd": _num(_first(row, "price_usd", "price")),
        "market_cap_usd": _num(
            _first(row, "usd_market_cap", "market_cap_usd", "market_cap", "fdv_usd")
        ),
        "fdv_usd": _num(_first(row, "fdv_usd", "fdv")),
        "liquidity_usd": _num(_first(row, "liquidity_usd", "usd_liquidity", "liquidity")),
        "volume_24h_usd": _num(
            _first(row, "volume_24h_usd", "volume_24h", "usd_volume_24h", "volume")
        ),
        "price_change_24h": _num(
            _first(row, "price_change_24h", "price_change_percentage_24h", "change_24h")
        ),
        "buys_24h": _num(_first(row, "buys_24h", "buy_count_24h")),
        "sells_24h": _num(_first(row, "sells_24h", "sell_count_24h")),
        "swaps_24h": _num(_first(row, "swaps_24h", "txns_24h")),
        "holder_count": _num(_first(row, "holder_count", "holders")),
        "top10_share_bps": _num(_first(row, "top10_share_bps")),
        "sniper_share_bps": _num(_first(row, "sniper_share_bps")),
        "bundler_share_bps": _num(_first(row, "bundler_share_bps")),
        "real_sol_reserves": _num(_first(row, "real_sol_reserves")),
        "age_hours": age_h,
        "graduated": is_pump_graduated,
        "complete": False,
        "image_uri": _first(row, "image_uri", "image"),
        "market_score": market_score,
        "market_evidence": market_evidence,
        "market_missing_fields": market_missing,
        "project_score": proj["project_score"],
        "narrative_score": proj["narrative_score"],
        "project_data_available": proj["project_data_available"],
        "project_evidence": proj["project_evidence"],
        "project_description": proj["project_description"],
        "website": proj["website"],
        "twitter": proj["twitter"],
        "telegram": proj["telegram"],
        "github": proj["github"],
        "reply_count": proj["reply_count"],
        "horizon_scores": _horizon_scores(
            row, market_score, proj["project_score"], proj["narrative_score"]
        ),
        "hunter_score": total,
        "hunter_category": _category(total),
        "reference_example": address == REFERENCE_TOKEN_MINT,
        "fetched_at": int(time.time()),
        "url_pump": f"https://pump.fun/coin/{address}",
        "url_dexscreener": "https://dexscreener.com/" + ("bsc" if "bsc" in str(source_tag) or "bnb" in str(source_tag) else "solana") + "/" + address,
    }
    return item


# ---------------------------------------------------------------------------
# Discovery sources
# ---------------------------------------------------------------------------

async def _fetch_pump_board(board: str, limit: int = 80) -> tuple[list[dict], dict]:
    url = f"{PUMP_API}/coins/boards/{board}?limit={limit}&offset=0&includeNsfw=false"
    status, payload = await _fetch_json(url)
    meta = {"stage": f"pump_board_{board}", "http_status": status, "count": 0}
    if status < 200 or status >= 300 or not payload:
        return [], meta
    rows = _rows(payload)
    meta["count"] = len(rows)
    return [r for r in rows if isinstance(r, dict)], meta



async def _fetch_dexscreener_latest_solana() -> tuple[list[dict], dict]:
    """Pull recent Solana pairs from DexScreener search/trending style endpoint."""
    url = f"{DEXSCREENER_API}/latest/dex/search?q=SOL"
    status, payload = await _fetch_json(url)
    meta = {"stage": "dexscreener_latest", "http_status": status, "count": 0}
    out: list[dict] = []
    if status != 200 or not isinstance(payload, dict):
        return out, meta
    pairs = payload.get("pairs") or []
    for pair in pairs[:40]:
        if not isinstance(pair, dict):
            continue
        base = pair.get("baseToken") or {}
        if (pair.get("chainId") or "").lower() != "solana":
            continue
        addr = base.get("address")
        if not addr:
            continue
        out.append({
            "mint": addr,
            "chain_id": "solana",
            "symbol": base.get("symbol") or "",
            "name": base.get("name") or base.get("symbol") or "",
            "liquidity_usd": _num((pair.get("liquidity") or {}).get("usd")),
            "volume_24h_usd": _num((pair.get("volume") or {}).get("h24")),
            "price_change_24h": _num((pair.get("priceChange") or {}).get("h24")),
            "price_usd": _num(pair.get("priceUsd")),
            "complete": False,
            "launchpad": "dex",
            "_dex_pair": True,
        })
    meta["count"] = len(out)
    return out, meta


async def _fetch_dexscreener_latest_bnb() -> tuple[list[dict], dict]:
    """Broader BNB discovery: multiple search queries + recent pairs."""
    queries = ["bsc", "four.meme"]
    out: list[dict] = []
    seen = set()
    meta = {"stage": "dexscreener_latest_bnb", "queries": queries, "count": 0, "http_statuses": []}
    for q in queries:
        url = f"{DEXSCREENER_API}/latest/dex/search?q={quote(q)}"
        status, payload = await _fetch_json(url)
        meta["http_statuses"].append(status)
        if status != 200 or not isinstance(payload, dict):
            continue
        for pair in (payload.get("pairs") or [])[:40]:
            if not isinstance(pair, dict):
                continue
            if (pair.get("chainId") or "").lower() not in ("bsc", "bnb"):
                continue
            base = pair.get("baseToken") or {}
            addr = (base.get("address") or "").lower()
            if not addr or addr in seen:
                continue
            seen.add(addr)
            out.append({
                "mint": base.get("address"),
                "chain_id": "bsc",
                "symbol": base.get("symbol") or "",
                "name": base.get("name") or base.get("symbol") or "",
                "liquidity_usd": _num((pair.get("liquidity") or {}).get("usd")),
                "volume_24h_usd": _num((pair.get("volume") or {}).get("h24")),
                "price_change_24h": _num((pair.get("priceChange") or {}).get("h24")),
                "price_usd": _num(pair.get("priceUsd")),
                "complete": False,
                "launchpad": "dex-bnb",
                "_dex_pair": True,
            })
            if len(out) >= 40:
                break
        if len(out) >= 40:
            break
    meta["count"] = len(out)
    return out, meta

async def _fetch_dexscreener_solana_boosts() -> tuple[list[dict], dict]:
    """DexScreener token boosts / profiles as supplementary discovery."""
    status, payload = await _fetch_json(f"{DEXSCREENER_API}/token-boosts/top/v1")
    meta = {"stage": "dexscreener_boosts", "http_status": status, "count": 0}
    out: list[dict] = []
    if status != 200 or not isinstance(payload, list):
        return out, meta
    for item in payload:
        if not isinstance(item, dict):
            continue
        if str(item.get("chainId", "")).lower() != "solana":
            continue
        # Shape into a row-like dict; boosts often lack complete/graduated flags.
        # We only keep entries that we can later confirm via pair data if needed.
        token_addr = item.get("tokenAddress")
        if not token_addr:
            continue
        out.append(
            {
                "mint": token_addr,
                "chain_id": "solana",
                "symbol": item.get("symbol") or "",
                "name": item.get("description") or item.get("symbol") or "",
                "description": item.get("description"),
                "website": (item.get("links") or [None])[0]
                if isinstance(item.get("links"), list)
                else None,
                "complete": True,  # boosts are typically tradeable / post-launch
                "launchpad": "unknown",
                "image_uri": item.get("icon") or item.get("header"),
                "_boost": True,
            }
        )
    meta["count"] = len(out)
    return out, meta


async def _enrich_from_dexscreener(mints: list[str]) -> dict[str, dict]:
    """Batch-ish enrichment: DexScreener accepts up to ~30 comma-separated addresses."""
    result: dict[str, dict] = {}
    if not mints:
        return result
    # chunk — stop early on rate limit to avoid cascading 429s
    for i in range(0, min(len(mints), 40), 20):
        chunk = mints[i : i + 20]
        url = f"{DEXSCREENER_API}/latest/dex/tokens/{','.join(chunk)}"
        status, payload = await _fetch_json(url)
        if status == 429:
            break
        if status != 200 or not isinstance(payload, dict):
            continue
        for pair in payload.get("pairs") or []:
            if not isinstance(pair, dict):
                continue
            if str(pair.get("chainId", "")).lower() != "solana":
                continue
            base = pair.get("baseToken") or {}
            addr = base.get("address")
            if not addr:
                continue
            # keep best liquidity pair per token
            liq = _num((pair.get("liquidity") or {}).get("usd")) or 0
            prev = result.get(addr)
            if prev and (_num(prev.get("liquidity_usd")) or 0) >= liq:
                continue
            created = pair.get("pairCreatedAt")
            age_h = None
            if created:
                try:
                    age_h = max(0.0, (time.time() * 1000 - float(created)) / 3_600_000)
                except Exception:
                    pass
            result[addr] = {
                "price_usd": _num(pair.get("priceUsd")),
                "liquidity_usd": liq,
                "volume_24h_usd": _num((pair.get("volume") or {}).get("h24")),
                "price_change_24h": _num((pair.get("priceChange") or {}).get("h24")),
                "market_cap_usd": _num(pair.get("marketCap") or pair.get("fdv")),
                "fdv_usd": _num(pair.get("fdv")),
                "buys_24h": _num(((pair.get("txns") or {}).get("h24") or {}).get("buys")),
                "sells_24h": _num(((pair.get("txns") or {}).get("h24") or {}).get("sells")),
                "dex_id": pair.get("dexId"),
                "pair_address": pair.get("pairAddress"),
                "pair_url": pair.get("url"),
                "age_hours": round(age_h, 2) if age_h is not None else None,
                "symbol": base.get("symbol"),
                "name": base.get("name"),
                "enrichment_source": "DexScreener",
            }
    return result


async def _fetch_geckoterminal_new_pools() -> tuple[list[dict], dict]:
    url = f"{GECKO_API}/networks/solana/new_pools?page=1"
    status, payload = await _fetch_json(url)
    meta = {"stage": "geckoterminal_new_pools", "http_status": status, "count": 0}
    out: list[dict] = []
    if status != 200 or not isinstance(payload, dict):
        return out, meta
    for entry in payload.get("data") or []:
        if not isinstance(entry, dict):
            continue
        attrs = entry.get("attributes") or {}
        rel = entry.get("relationships") or {}
        # base token address often in name or relationships
        name = attrs.get("name") or ""
        # Gecko new pools are not guaranteed Pump.fun — mark source and require later filter
        out.append(
            {
                "mint": None,  # resolved below if possible
                "pool_address": attrs.get("address"),
                "name": name,
                "chain_id": "solana",
                "complete": False,
                "liquidity_usd": _num(attrs.get("reserve_in_usd")),
                "volume_24h_usd": _num(
                    (attrs.get("volume_usd") or {}).get("h24")
                    if isinstance(attrs.get("volume_usd"), dict)
                    else attrs.get("volume_usd")
                ),
                "price_change_24h": _num(
                    (attrs.get("price_change_percentage") or {}).get("h24")
                ),
                "created_timestamp": attrs.get("pool_created_at"),
                "launchpad": "unknown",
                "_gecko": True,
            }
        )
    meta["count"] = len(out)
    return out, meta


# ---------------------------------------------------------------------------
# History (novelty)
# ---------------------------------------------------------------------------

async def _load_history() -> dict:
    data = await _kv_get("history:mints")
    if isinstance(data, dict):
        return data
    return {}


async def _save_history(history: dict):
    # keep last ~500 mints
    if len(history) > 500:
        # drop oldest by first_seen
        items = sorted(history.items(), key=lambda kv: kv[1].get("first_seen", 0))
        history = dict(items[-500:])
    await _kv_put("history:mints", history, _HISTORY_TTL)


def _apply_history(item: dict, history: dict) -> dict:
    addr = item["address"]
    now = int(time.time())
    prev = history.get(addr)
    if not prev:
        item["novelty"] = "NEW"
        item["first_seen_at"] = now
        item["times_seen"] = 1
        item["score_delta"] = None
        history[addr] = {
            "first_seen": now,
            "last_seen": now,
            "times": 1,
            "last_score": item.get("hunter_score"),
            "symbol": item.get("symbol"),
        }
    else:
        item["novelty"] = "SEEN"
        item["first_seen_at"] = prev.get("first_seen")
        item["times_seen"] = int(prev.get("times") or 1) + 1
        last_score = prev.get("last_score")
        if last_score is not None and item.get("hunter_score") is not None:
            item["score_delta"] = round(item["hunter_score"] - float(last_score), 1)
        else:
            item["score_delta"] = None
        history[addr] = {
            "first_seen": prev.get("first_seen", now),
            "last_seen": now,
            "times": item["times_seen"],
            "last_score": item.get("hunter_score"),
            "symbol": item.get("symbol"),
        }
    return item


# ---------------------------------------------------------------------------
# Main scan
# ---------------------------------------------------------------------------


async def _fetch_geckoterminal_bnb() -> tuple[list[dict], dict]:
    """Fallback BNB discovery via GeckoTerminal."""
    url = f"{GECKO_API}/networks/bsc/new_pools?page=1"
    status, payload = await _fetch_json(url)
    meta = {"stage": "geckoterminal_bnb", "http_status": status, "count": 0}
    out: list[dict] = []
    if status != 200 or not isinstance(payload, dict):
        return out, meta
    data = payload.get("data") or []
    for pool in data[:25]:
        if not isinstance(pool, dict):
            continue
        attrs = pool.get("attributes") or {}
        rel = pool.get("relationships") or {}
        base_data = (rel.get("base_token") or {}).get("data") or {}
        raw_id = base_data.get("id", "")
        addr = raw_id.split("_")[-1] if "_" in raw_id else raw_id
        if not addr:
            continue
        name = attrs.get("name") or ""
        symbol = name.split("/")[0].strip() if "/" in name else name[:12]
        out.append({
            "mint": addr,
            "chain_id": "bsc",
            "symbol": symbol,
            "name": name or symbol,
            "liquidity_usd": _num(attrs.get("reserve_in_usd")),
            "volume_24h_usd": _num((attrs.get("volume_usd") or {}).get("h24") if isinstance(attrs.get("volume_usd"), dict) else attrs.get("volume_usd")),
            "price_change_24h": None,
            "price_usd": _num(attrs.get("base_token_price_usd")),
            "complete": False,
            "launchpad": "gecko-bnb",
            "_dex_pair": True,
        })
    meta["count"] = len(out)
    return out, meta

async def _scan_tokens(limit: int = 15) -> dict[str, Any]:
    request_count = 0
    stage_meta: list[dict] = []
    raw_rows: list[tuple[str, dict]] = []

    # 1) Pump.fun boards — primary source for complete/migrated coins
    for board in ("movers", "new"):
        rows, meta = await _fetch_pump_board(board, limit=40)
        request_count += 1
        stage_meta.append(meta)
        for r in rows:
            raw_rows.append((f"pump:{board}", r))

    # 2) DexScreener boosts — supplementary Solana discovery
    try:
        latest_rows, latest_meta = await _fetch_dexscreener_latest_solana()
        stage_meta.append(latest_meta)
        for r in latest_rows:
            raw_rows.append(("dexscreener:latest", r))
    except Exception as e:
        stage_meta.append({"stage": "dexscreener_latest", "error": str(e)[:120]})

    try:
        bnb_rows, bnb_meta = await _fetch_dexscreener_latest_bnb()
        stage_meta.append(bnb_meta)
        for r in bnb_rows:
            raw_rows.append(("dexscreener:bnb", r))
    except Exception as e:
        stage_meta.append({"stage": "dexscreener_bnb", "error": str(e)[:120]})

    # GeckoTerminal BNB fallback when DexScreener is rate-limited
    if sum(1 for tag, _ in raw_rows if "bnb" in tag) < 5:
        try:
            g_rows, g_meta = await _fetch_geckoterminal_bnb()
            stage_meta.append(g_meta)
            for r in g_rows:
                raw_rows.append(("gecko:bnb", r))
        except Exception as e:
            stage_meta.append({"stage": "gecko_bnb", "error": str(e)[:120]})

    boost_rows, boost_meta = await _fetch_dexscreener_solana_boosts()
    request_count += 1
    stage_meta.append(boost_meta)
    for r in boost_rows:
        raw_rows.append(("dexscreener:boosts", r))

    # 3) GeckoTerminal skipped to stay under Worker subrequest limits
    stage_meta.append({"stage": "geckoterminal_new_pools", "skipped": True})

    # Normalize + stronger dedup (address + symbol+chain)
    candidates: list[dict] = []
    seen_addr: set[str] = set()
    seen_sym: set[str] = set()
    for source_tag, row in raw_rows:
        item = _normalize_candidate(row, source_tag)
        if not item:
            continue
        addr = (item.get("address") or "").strip().lower()
        # Normalize address for consistent dedup
        item["address"] = addr
        item["mint"] = addr
        sym = (item.get("symbol") or "").upper().strip()
        chain = item.get("chain") or ""
        key_sym = f"{chain}:{sym}"
        if not addr or addr in seen_addr:
            continue
        # Skip exact symbol+chain duplicates
        if sym and key_sym in seen_sym:
            continue
        seen_addr.add(addr)
        if sym:
            seen_sym.add(key_sym)
        candidates.append(item)

    # Enrich top candidates with DexScreener live pair stats
    enrich_mints = [c["address"] for c in candidates[:40]]
    enriched = await _enrich_from_dexscreener(enrich_mints)
    request_count += max(1, (len(enrich_mints) + 19) // 20)

    for c in candidates:
        extra = enriched.get(c["address"])
        if not extra:
            continue
        # Fill missing / refresh market fields from DexScreener
        for field in (
            "price_usd",
            "liquidity_usd",
            "volume_24h_usd",
            "price_change_24h",
            "market_cap_usd",
            "fdv_usd",
            "buys_24h",
            "sells_24h",
            "age_hours",
        ):
            if extra.get(field) is not None:
                # Prefer DexScreener for liquidity/volume when present
                if field in ("liquidity_usd", "volume_24h_usd", "price_change_24h", "buys_24h", "sells_24h"):
                    c[field] = extra[field]
                elif c.get(field) is None:
                    c[field] = extra[field]
        if extra.get("pair_url"):
            c["url_dexscreener"] = extra["pair_url"]
        if extra.get("dex_id"):
            c["dex_id"] = extra["dex_id"]
        c["enriched"] = True

        # Recompute market score with richer data
        synthetic = {
            "usd_market_cap": c.get("market_cap_usd"),
            "liquidity_usd": c.get("liquidity_usd"),
            "volume_24h_usd": c.get("volume_24h_usd"),
            "price_change_24h": c.get("price_change_24h"),
            "buys_24h": c.get("buys_24h"),
            "sells_24h": c.get("sells_24h"),
            "swaps_24h": c.get("swaps_24h"),
            "complete": False,
        }
        ms, me, mm = _market_score(synthetic, graduated=True)
        c["market_score"] = ms
        c["market_evidence"] = me
        c["market_missing_fields"] = mm
        proj_score = c.get("project_score")
        narr = c.get("narrative_score")
        if c.get("project_data_available") and proj_score is not None:
            c["hunter_score"] = max(
                0,
                min(
                    100,
                    round(
                        ms * 0.38
                        + proj_score * 0.20
                        + (narr or 0) * 0.26
                        + min(100, (_num(c.get("reply_count")) or 0) * 0.6) * 0.16
                    ),
                ),
            )
        else:
            c["hunter_score"] = ms
        c["hunter_category"] = _category(c["hunter_score"])
        c["horizon_scores"] = _horizon_scores(synthetic, ms, proj_score, narr)

    # Reference profile + comparison
    ref = await build_reference_profile()
    request_count += 1
    for c in candidates:
        c["reference_comparison"] = compare_to_reference(c, ref)
        c["reference_example"] = c["address"] == REFERENCE_TOKEN_MINT

    # History / novelty
    history = await _load_history()
    for c in candidates:
        _apply_history(c, history)
    await _save_history(history)

    # Ranking: prefer higher hunter_score, but surface NEW and positive score_delta
    def rank_key(t):
        novelty_boost = 8 if t.get("novelty") == "NEW" else 0
        delta = t.get("score_delta") or 0
        delta_boost = 5 if delta >= 8 else (2 if delta >= 3 else 0)
        return (
            t.get("hunter_score", 0) + novelty_boost + delta_boost,
            t.get("narrative_score") or 0,
            t.get("market_score") or 0,
            t.get("volume_24h_usd") or 0,
        )

    candidates.sort(key=rank_key, reverse=True)

    # Final dedup: drop tokens with identical market fingerprint (same liq+vol+mc)
    seen_fp: set[str] = set()
    unique: list[dict] = []
    for c in candidates:
        fp = f"{c.get('chain')}:{round(_num(c.get('liquidity_usd')) or 0, 0)}:{round(_num(c.get('volume_24h_usd')) or 0, 0)}:{round(_num(c.get('market_cap_usd')) or 0, 0)}:{c.get('symbol','')}"
        if fp in seen_fp and (c.get('liquidity_usd') or 0) > 0:
            continue
        seen_fp.add(fp)
        unique.append(c)
    candidates = unique

    # Prefer BNB heavily: take as many BNB as available, fill rest with SOL
    sol = [c for c in candidates if c.get("chain") == "solana"]
    bnb = [c for c in candidates if c.get("chain") == "bsc"]
    target = max(1, min(int(limit), 50))
    # Take up to 70% BNB if available
    bnb_take = min(len(bnb), int(target * 0.7))
    sol_take = target - bnb_take
    selected = bnb[:bnb_take] + sol[:sol_take]
    if len(selected) < target:
        extra = [c for c in candidates if c not in selected]
        selected.extend(extra[: target - len(selected)])
    selected = selected[:target]

    status = "success" if selected else "empty"
    return {
        "agent": "HUNTER",
        "source": "multi:pump.fun+dexscreener(+gecko)",
        "network": "multi",
        "status": status,
        "results_count": len(selected),
        "unique_candidates": len(candidates),
        "provider_request_count": request_count,
        "stage_meta": stage_meta,
        "stage_counts": {
            "graduated_solana_candidates": len(candidates),
            "selected": len(selected),
            "new_in_history": sum(1 for c in selected if c.get("novelty") == "NEW"),
        },
        "reference": {
            "mint": REFERENCE_TOKEN_MINT,
            "available": ref.get("available"),
            "symbol": ref.get("symbol"),
            "source": ref.get("source"),
            "fetched_at": ref.get("fetched_at"),
            "error": ref.get("error"),
            "liquidity_usd": ref.get("liquidity_usd"),
            "volume_24h_usd": ref.get("volume_24h_usd"),
            "market_cap_usd": ref.get("market_cap_usd"),
        },
        "tokens": selected,
        "selection_method": (
            "Multi-source discovery: Pump.fun boards (movers, new) filtered to "
            "Solana + complete/graduated; DexScreener Solana boosts; optional "
            "GeckoTerminal new pools. Deduplicated by mint. Enriched with "
            "DexScreener pair stats. KV history tracks first_seen / score_delta "
            "for novelty. Reference mint compared by features only (no score bonus)."
        ),
        "fetched_at": int(time.time()),
    }


async def scan_latest(chain_id=None, limit: int = 30) -> dict[str, Any]:
    safe_limit = max(1, min(int(limit or 30), 50))
    now = time.monotonic()
    cached = _SCAN_CACHE.get("global")
    if cached and now - cached[0] <= _SCAN_TTL:
        data = dict(cached[1])
        data["cache"] = "memory"
        data["tokens"] = (data.get("tokens") or [])[:safe_limit]
        data["results_count"] = len(data["tokens"])
        return data

    persisted = await _kv_get("scan:vip:global")
    if isinstance(persisted, dict) and isinstance(persisted.get("data"), dict):
        age = time.time() - float(persisted.get("saved_at") or 0)
        if age <= _SCAN_TTL:
            data = dict(persisted["data"])
            data["cache"] = "kv"
            data["tokens"] = (data.get("tokens") or [])[:safe_limit]
            data["results_count"] = len(data["tokens"])
            _SCAN_CACHE["global"] = (now, data)
            return data
        stale = persisted["data"] if age <= _STALE_TTL else None
    else:
        stale = None

    try:
        data = await _scan_tokens(safe_limit)
        if data.get("status") == "success":
            _SCAN_CACHE["global"] = (now, data)
            await _kv_put(
                "scan:vip:global",
                {"saved_at": int(time.time()), "data": data},
                _STALE_TTL,
            )
        data["cache"] = "live"
        return data
    except Exception as exc:
        if stale:
            d = dict(stale)
            d["cache"] = "stale"
            d["provider_error"] = str(exc)[:200]
            d["tokens"] = (d.get("tokens") or [])[:safe_limit]
            d["results_count"] = len(d["tokens"])
            return d
        return {
            "agent": "HUNTER",
            "source": "multi",
            "network": "multi",
            "status": "error",
            "message": str(exc)[:240],
            "tokens": [],
            "results_count": 0,
            "provider_request_count": 0,
        }


async def get_token_pairs(token_address: str, chain_id=None):
    """Direct token lookup via DexScreener (legacy-compatible shape)."""
    if not token_address or len(token_address) > 100:
        raise ValueError("Invalid token address")
    status, payload = await _fetch_json(
        f"{DEXSCREENER_API}/latest/dex/tokens/{quote(token_address, safe='')}"
    )
    if status == 429:
        raise RuntimeError("DexScreener HTTP 429")
    if status < 200 or status >= 300:
        raise RuntimeError(f"DexScreener HTTP {status}")
    pairs = []
    for p in (payload or {}).get("pairs") or []:
        if not isinstance(p, dict):
            continue
        pairs.append(
            {
                "chainId": p.get("chainId"),
                "dexId": p.get("dexId"),
                "pairAddress": p.get("pairAddress"),
                "baseToken": p.get("baseToken"),
                "quoteToken": p.get("quoteToken"),
                "priceUsd": p.get("priceUsd"),
                "liquidity": p.get("liquidity"),
                "volume": p.get("volume"),
                "priceChange": p.get("priceChange"),
                "txns": p.get("txns"),
                "fdv": p.get("fdv"),
                "marketCap": p.get("marketCap"),
                "pairCreatedAt": p.get("pairCreatedAt"),
                "url": p.get("url"),
                "source": "DexScreener",
            }
        )
    return pairs
