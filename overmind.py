"""PHANTOM AI OVERMIND — independent project / narrative / community potential screen.

This module does NOT re-evaluate pure market-structure risk (that is SENTINEL).
It focuses on observable project footprint, narrative coherence signals,
and community activity metrics available from data sources.
Not a prediction of success and not investment advice.
"""
from __future__ import annotations
from typing import Any


def _num(value) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def analyze(token: dict[str, Any]) -> dict[str, Any]:
    """Independent potential / narrative assessment."""
    description = str(token.get("project_description") or token.get("description") or "").strip()
    website = token.get("website")
    twitter = token.get("twitter")
    telegram = token.get("telegram")
    github = token.get("github")
    replies = _num(token.get("reply_count") or token.get("replies"))
    holders = _num(token.get("holder_count"))
    market_score = _num(token.get("market_score"))
    narrative_score_in = _num(token.get("narrative_score"))
    project_score_in = _num(token.get("project_score"))
    project_evidence = list(token.get("project_evidence") or [])
    age_hours = _num(token.get("age_hours"))
    volume = _num(token.get("volume_24h_usd"))
    mc = _num(token.get("market_cap_usd") or token.get("fdv_usd"))

    supporting: list[str] = []
    risks: list[str] = []
    missing: list[str] = []
    score = 40  # neutral baseline

    # --- Description / narrative quality (from already-parsed metadata) ---
    if description:
        words = len(description.split())
        if words >= 60:
            score += 18
            supporting.append("Detailed project description available")
        elif words >= 25:
            score += 12
            supporting.append("Project description present")
        elif words >= 8:
            score += 5
            supporting.append("Short description present")
        else:
            score -= 5
            risks.append("Description is too short to assess narrative")
    else:
        missing.append("description")
        score -= 12
        risks.append("No project description available from source")

    # Narrative theme hits already computed by HUNTER when possible
    if narrative_score_in is not None:
        if narrative_score_in >= 60:
            score += 12
            supporting.append(f"Narrative signal score {narrative_score_in:.0f}/100")
        elif narrative_score_in >= 35:
            score += 6
        else:
            score -= 4
            risks.append("Weak narrative theme signals in description")
    else:
        missing.append("narrative_score")

    # --- External links (presence only — content is not fetched here) ---
    link_count = 0
    if website:
        link_count += 1
        supporting.append("Website listed")
    if twitter:
        link_count += 1
        supporting.append("X/Twitter listed")
    if telegram:
        link_count += 1
        supporting.append("Telegram listed")
    if github:
        link_count += 1
        supporting.append("GitHub listed")
        score += 6

    if link_count == 0:
        score -= 10
        risks.append("No external project links listed")
    elif link_count >= 3:
        score += 10
    elif link_count == 2:
        score += 5

    # --- Community activity ---
    if replies is not None:
        if replies >= 150:
            score += 14
            supporting.append(f"Strong reply activity ({int(replies)})")
        elif replies >= 40:
            score += 9
            supporting.append(f"Community replies ({int(replies)})")
        elif replies >= 8:
            score += 4
        else:
            score -= 3
            risks.append("Very low reply activity")
    else:
        missing.append("reply_count")

    if holders is not None:
        if holders >= 1500:
            score += 12
            supporting.append(f"Broad holder base ({int(holders)})")
        elif holders >= 400:
            score += 8
            supporting.append(f"Developing holder base ({int(holders)})")
        elif holders >= 80:
            score += 3
        else:
            score -= 5
            risks.append(f"Narrow holder base ({int(holders)})")
    else:
        missing.append("holder_count")

    # --- Age / traction coherence ---
    if age_hours is not None and volume is not None:
        if age_hours <= 48 and volume >= 50_000:
            score += 6
            supporting.append("Early traction with meaningful volume")
        elif age_hours >= 168 and (volume is None or volume < 5_000):
            score -= 8
            risks.append("Older listing with persistently thin volume")

    # --- Project score from HUNTER metadata pass-through ---
    if project_score_in is not None:
        if project_score_in >= 65:
            score += 8
        elif project_score_in < 30:
            score -= 6
            risks.append("Weak project metadata footprint")
    if project_evidence:
        supporting.extend([e for e in project_evidence[:4] if e not in supporting])

    score = min(100, max(0, round(score)))

    if score >= 70:
        verdict = "INTERESTING"
    elif score >= 50:
        verdict = "WATCH"
    elif score >= 35:
        verdict = "LOW SIGNAL"
    else:
        verdict = "AVOID"

    # Confidence: depends on how much project-side data we actually have
    data_points = 0
    if description:
        data_points += 2
    if link_count:
        data_points += 1
    if replies is not None:
        data_points += 1
    if holders is not None:
        data_points += 1
    if narrative_score_in is not None:
        data_points += 1

    if data_points >= 5:
        confidence = "HIGH"
    elif data_points >= 3:
        confidence = "MEDIUM"
    else:
        confidence = "LOW"

    explanation_parts = []
    if supporting:
        explanation_parts.append("Supporting: " + "; ".join(supporting[:5]))
    if risks:
        explanation_parts.append("Concerns: " + "; ".join(risks[:5]))
    if missing:
        explanation_parts.append("Missing data: " + ", ".join(missing[:6]))

    return {
        "agent": "OVERMIND",
        "potential_score": score,
        "verdict": verdict,
        "confidence": confidence,
        "supporting_factors": supporting,
        "risk_factors": risks,
        "missing_fields": missing,
        "project_evidence": project_evidence,
        "metrics": {
            "description_words": len(description.split()) if description else 0,
            "links_present": link_count,
            "reply_count": replies,
            "holder_count": holders,
            "narrative_score": narrative_score_in,
            "project_score": project_score_in,
            "age_hours": age_hours,
        },
        "explanation": " | ".join(explanation_parts) if explanation_parts else "Insufficient project-side data for a strong assessment.",
        "notice": (
            "Independent project/narrative/community screen only. "
            "Does not override SENTINEL risk warnings. "
            "Not a forecast of price or investment recommendation."
        ),
    }


def analyze_pair(pair: dict[str, Any]) -> dict[str, Any]:
    """Legacy adapter for pair-shaped objects."""
    token = {
        "project_description": (pair.get("baseToken") or {}).get("name"),
        "description": "",
        "website": pair.get("website"),
        "twitter": pair.get("twitter"),
        "telegram": pair.get("telegram"),
        "github": pair.get("github"),
        "liquidity_usd": (pair.get("liquidity") or {}).get("usd"),
        "volume_24h_usd": (pair.get("volume") or {}).get("h24"),
        "holder_count": pair.get("holder_count"),
        "age_hours": pair.get("age_hours"),
    }
    return analyze(token)
