"""PHANTOM AI SENTINEL: heuristic market-risk screen, not contract audit."""
def _num(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0

def assess_pair(pair):
    liquidity = _num((pair.get("liquidity") or {}).get("usd"))
    volume = _num((pair.get("volume") or {}).get("h24"))
    change = _num((pair.get("priceChange") or {}).get("h24"))
    warnings = []
    score = 0

    if liquidity < 1000:
        score += 35
        warnings.append("Very low reported liquidity")
    elif liquidity < 10000:
        score += 20
        warnings.append("Low reported liquidity")
    elif liquidity < 50000:
        score += 8

    if volume < 1000:
        score += 20
        warnings.append("Very low 24h volume")
    elif volume < 10000:
        score += 10

    if abs(change) >= 100:
        score += 25
        warnings.append("Extreme 24h price movement")
    elif abs(change) >= 50:
        score += 15
        warnings.append("Large 24h price movement")
    elif abs(change) >= 25:
        score += 8

    if liquidity > 0 and volume / liquidity > 10:
        score += 10
        warnings.append("24h volume unusually high relative to liquidity")

    score = min(100, score)
    level = "LOW" if score < 25 else "MEDIUM" if score < 55 else "HIGH"
    return {
        "agent":"SENTINEL", "risk_score":score, "risk_level":level,
        "warnings":warnings, "liquidity_usd":liquidity,
        "volume_24h_usd":volume, "price_change_24h_percent":change,
        "notice":"Preliminary market screening only. Not a smart-contract security audit."
    }
