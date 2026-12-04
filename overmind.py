
from sentinel import assess_pair


def analyze_pair(pair):
    """
    OVERMIND - combines market screening
    and preliminary risk assessment.
    """

    risk = assess_pair(pair)

    liquidity = risk["liquidity_usd"]
    volume = risk["volume_24h_usd"]
    score = risk["risk_score"]

    if score >= 60:
        verdict = "AVOID"
        confidence = "LOW"
    elif score >= 30:
        verdict = "WATCH"
        confidence = "MEDIUM"
    elif liquidity >= 20000 and volume >= 10000:
        verdict = "INTERESTING"
        confidence = "MEDIUM"
    else:
        verdict = "WATCH"
        confidence = "LOW"

    return {
        "agent": "OVERMIND",
        "verdict": verdict,
        "confidence": confidence,
        "risk_score": score,
        "risk_level": risk["risk_level"],
        "liquidity_usd": liquidity,
        "volume_24h_usd": volume,
        "warnings": risk["warnings"],
        "explanation": (
            "Decision based on liquidity, "
            "volume and preliminary risk screening."
        ),
        "notice": (
            "Not a buy or sell recommendation. "
            "No guarantee of safety or returns."
        )
    }
