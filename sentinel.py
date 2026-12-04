
def assess_pair(pair):
    """
    SENTINEL - preliminary token risk screening.
    This is a heuristic, not a smart-contract audit.
    """

    liquidity = pair.get("liquidity") or {}
    volume = pair.get("volume") or {}
    price_change = pair.get("priceChange") or {}

    liquidity_usd = float(liquidity.get("usd") or 0)
    volume_24h = float(volume.get("h24") or 0)
    change_24h = float(price_change.get("h24") or 0)

    risk_score = 0
    warnings = []

    if liquidity_usd < 5000:
        risk_score += 35
        warnings.append("Very low liquidity")

    elif liquidity_usd < 20000:
        risk_score += 20
        warnings.append("Low liquidity")

    if volume_24h < 1000:
        risk_score += 20
        warnings.append("Very low 24h volume")

    if liquidity_usd > 0:
        ratio = volume_24h / liquidity_usd

        if ratio > 10:
            risk_score += 15
            warnings.append("Unusually high volume/liquidity ratio")
    else:
        risk_score += 20
        warnings.append("Liquidity unavailable")

    if change_24h > 100:
        risk_score += 15
        warnings.append("Extreme positive price movement")

    if change_24h < -50:
        risk_score += 20
        warnings.append("Extreme negative price movement")

    risk_score = min(risk_score, 100)

    if risk_score >= 60:
        level = "HIGH"
    elif risk_score >= 30:
        level = "MEDIUM"
    else:
        level = "LOW"

    return {
        "agent": "SENTINEL",
        "risk_score": risk_score,
        "risk_level": level,
        "warnings": warnings,
        "liquidity_usd": liquidity_usd,
        "volume_24h_usd": volume_24h,
        "price_change_24h_percent": change_24h,
        "notice": (
            "Preliminary screening only. "
            "Not a smart-contract security audit."
        )
    }
