"""PHANTOM AI SENTINEL — independent market-risk and anomaly screen.

This module does NOT evaluate narrative quality or project potential.
It only assesses observable market-structure risk signals.
Not a smart-contract audit and not investment advice.
"""
from __future__ import annotations
from typing import Any


def _num(value) -> float | None:
    """Return float or None when value is missing/invalid. Never coerce missing → 0."""
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _safe(v, default=0.0) -> float:
    n = _num(v)
    return default if n is None else n


def assess(token: dict[str, Any]) -> dict[str, Any]:
    """Independent risk assessment for a token dict produced by HUNTER."""
    liquidity = _num(token.get("liquidity_usd"))
    volume = _num(token.get("volume_24h_usd"))
    change = _num(token.get("price_change_24h"))
    mc = _num(token.get("market_cap_usd") or token.get("fdv_usd"))
    buys = _num(token.get("buys_24h"))
    sells = _num(token.get("sells_24h"))
    holders = _num(token.get("holder_count"))
    top10_bps = _num(token.get("top10_share_bps"))
    sniper_bps = _num(token.get("sniper_share_bps"))
    bundler_bps = _num(token.get("bundler_share_bps"))
    age_hours = _num(token.get("age_hours"))
    real_sol = _num(token.get("real_sol_reserves"))

    warnings: list[str] = []
    factors_supporting: list[str] = []
    score = 0  # higher = more risk
    missing: list[str] = []

    # --- Liquidity ---
    if liquidity is None:
        missing.append("liquidity_usd")
        score += 12
    elif liquidity < 1_000:
        score += 40
        warnings.append("Very low reported liquidity (< $1k)")
    elif liquidity < 10_000:
        score += 25
        warnings.append("Low reported liquidity (< $10k)")
    elif liquidity < 50_000:
        score += 10
        warnings.append("Moderate liquidity (< $50k)")
    else:
        factors_supporting.append(f"Liquidity ${liquidity:,.0f}")

    # --- Volume ---
    if volume is None:
        missing.append("volume_24h_usd")
        score += 8
    elif volume < 1_000:
        score += 22
        warnings.append("Very low 24h volume (< $1k)")
    elif volume < 10_000:
        score += 12
        warnings.append("Low 24h volume (< $10k)")
    else:
        factors_supporting.append(f"24h volume ${volume:,.0f}")

    # --- Price movement ---
    if change is None:
        missing.append("price_change_24h")
    else:
        abs_ch = abs(change)
        if abs_ch >= 150:
            score += 28
            warnings.append(f"Extreme 24h price move ({change:+.1f}%)")
        elif abs_ch >= 80:
            score += 18
            warnings.append(f"Large 24h price move ({change:+.1f}%)")
        elif abs_ch >= 40:
            score += 8

    # --- Volume / liquidity ratio anomaly ---
    if liquidity is not None and volume is not None and liquidity > 0:
        ratio = volume / liquidity
        if ratio > 15:
            score += 15
            warnings.append(f"24h volume unusually high vs liquidity (x{ratio:.1f})")
        elif ratio > 8:
            score += 8
            warnings.append(f"Elevated volume/liquidity ratio (x{ratio:.1f})")
        elif 0.05 <= ratio <= 3:
            factors_supporting.append(f"Healthy vol/liq ratio (x{ratio:.2f})")

    # --- Buy/sell imbalance ---
    if buys is not None and sells is not None and (buys + sells) > 0:
        br = buys / (buys + sells)
        if br > 0.92:
            score += 12
            warnings.append(f"Extreme buy dominance ({br*100:.0f}% buys)")
        elif br < 0.35:
            score += 14
            warnings.append(f"Heavy sell pressure ({(1-br)*100:.0f}% sells)")
        elif 0.48 <= br <= 0.72:
            factors_supporting.append(f"Balanced flow ({br*100:.0f}% buys)")
    else:
        if buys is None:
            missing.append("buys_24h")
        if sells is None:
            missing.append("sells_24h")

    # --- Holder concentration (when available) ---
    if top10_bps is not None:
        top10_pct = top10_bps / 100.0
        if top10_pct >= 70:
            score += 20
            warnings.append(f"Very high top-10 concentration ({top10_pct:.0f}%)")
        elif top10_pct >= 50:
            score += 12
            warnings.append(f"Elevated top-10 concentration ({top10_pct:.0f}%)")
        elif top10_pct <= 35:
            factors_supporting.append(f"Distributed top-10 ({top10_pct:.0f}%)")
    else:
        missing.append("top10_share_bps")

    if sniper_bps is not None and sniper_bps >= 1500:  # >= 15%
        score += 10
        warnings.append(f"Notable sniper share ({sniper_bps/100:.1f}%)")
    if bundler_bps is not None and bundler_bps >= 2000:
        score += 10
        warnings.append(f"Notable bundler share ({bundler_bps/100:.1f}%)")

    # --- Age vs activity ---
    if age_hours is not None:
        if age_hours < 2 and (volume is None or volume < 5_000):
            score += 8
            warnings.append("Very young token with limited observed volume")
        elif age_hours > 72 and (liquidity is None or liquidity < 5_000):
            score += 10
            warnings.append("Older token still showing thin liquidity")
    else:
        missing.append("age_hours")

    # --- Market cap sanity ---
    if mc is not None and liquidity is not None and mc > 0 and liquidity > 0:
        if liquidity / mc < 0.005 and mc > 100_000:
            score += 8
            warnings.append("Liquidity is a tiny fraction of reported market cap")

    score = min(100, max(0, score))
    if score < 25:
        level = "LOW"
    elif score < 55:
        level = "MEDIUM"
    else:
        level = "HIGH"

    # Confidence based on data completeness
    critical_fields = ["liquidity_usd", "volume_24h_usd", "price_change_24h"]
    present = sum(1 for f in critical_fields if _num(token.get(f)) is not None)
    if present == 3 and holders is not None:
        confidence = "HIGH"
    elif present >= 2:
        confidence = "MEDIUM"
    else:
        confidence = "LOW"

    return {
        "agent": "SENTINEL",
        "risk_score": score,
        "risk_level": level,
        "confidence": confidence,
        "warnings": warnings,
        "supporting_factors": factors_supporting,
        "missing_fields": missing,
        "metrics": {
            "liquidity_usd": liquidity,
            "volume_24h_usd": volume,
            "price_change_24h_percent": change,
            "market_cap_usd": mc,
            "buys_24h": buys,
            "sells_24h": sells,
            "holder_count": holders,
            "top10_share_pct": (top10_bps / 100.0) if top10_bps is not None else None,
            "age_hours": age_hours,
            "real_sol_reserves": real_sol,
        },
        "notice": (
            "Independent market-structure risk screen only. "
            "Not a smart-contract security audit and not investment advice."
        ),
    }


# Backwards-compatible alias used by older call sites
def assess_pair(pair: dict[str, Any]) -> dict[str, Any]:
    """Adapt legacy pair-shaped objects into the token dict expected by assess()."""
    token = {
        "liquidity_usd": (pair.get("liquidity") or {}).get("usd"),
        "volume_24h_usd": (pair.get("volume") or {}).get("h24"),
        "price_change_24h": (pair.get("priceChange") or {}).get("h24"),
        "market_cap_usd": pair.get("fdv") or pair.get("marketCap"),
        "buys_24h": (pair.get("txns") or {}).get("h24", {}).get("buys")
        if isinstance(pair.get("txns"), dict)
        else None,
        "sells_24h": (pair.get("txns") or {}).get("h24", {}).get("sells")
        if isinstance(pair.get("txns"), dict)
        else None,
        "holder_count": pair.get("holder_count"),
        "age_hours": pair.get("age_hours"),
    }
    return assess(token)
