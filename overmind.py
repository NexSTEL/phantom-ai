"""PHANTOM AI OVERMIND: transparent heuristic aggregation."""
def _num(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0

def analyze_pair(pair):
    sentinel_risk = 0
    liquidity = _num((pair.get("liquidity") or {}).get("usd"))
    volume = _num((pair.get("volume") or {}).get("h24"))
    change = _num((pair.get("priceChange") or {}).get("h24"))
    warnings = []
    if liquidity < 10000:
        sentinel_risk += 25
        warnings.append("Liquidity below $10k")
    elif liquidity < 50000:
        sentinel_risk += 10
        warnings.append("Liquidity below $50k")
    if volume < 1000:
        sentinel_risk += 20
        warnings.append("24h volume below $1k")
    if abs(change) >= 100:
        sentinel_risk += 25
        warnings.append("Extreme 24h price movement")
    elif abs(change) >= 50:
        sentinel_risk += 15
        warnings.append("Large 24h price movement")

    verdict = "INTERESTING" if sentinel_risk < 25 else "WATCH" if sentinel_risk < 55 else "AVOID"
    confidence = "LOW"
    if liquidity >= 50000 and volume >= 10000:
        confidence = "MEDIUM"
    if liquidity >= 250000 and volume >= 50000:
        confidence = "HIGH"
    return {
        "agent":"OVERMIND", "verdict":verdict, "confidence":confidence,
        "risk_score":min(100,sentinel_risk),
        "risk_level":"LOW" if sentinel_risk < 25 else "MEDIUM" if sentinel_risk < 55 else "HIGH",
        "liquidity_usd":liquidity, "volume_24h_usd":volume,
        "warnings":warnings,
        "explanation":"Heuristic verdict based on reported liquidity, 24h volume and price movement.",
        "notice":"Not a buy or sell recommendation. No guarantee of safety or returns."
    }
