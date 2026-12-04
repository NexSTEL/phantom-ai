import httpx

PROFILE_API = "https://api.dexscreener.com/token-profiles/latest/v1"
TOKENS_API = "https://api.dexscreener.com/tokens/v1"
LEGACY_API = "https://api.dexscreener.com/latest/dex/tokens"


def _pairs(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("pairs"), list):
        return data["pairs"]
    return []


def _liquidity(pair):
    try:
        return float((pair.get("liquidity") or {}).get("usd") or 0)
    except (TypeError, ValueError):
        return 0.0


async def scan_latest(chain_id=None, limit=20):
    """Scan recent DexScreener profiles and find their most liquid pair."""
    headers = {"Accept": "application/json", "User-Agent": "PHANTOM-AI/0.2"}
    timeout = httpx.Timeout(20.0, connect=10.0)

    async with httpx.AsyncClient(
        timeout=timeout, headers=headers, follow_redirects=True
    ) as client:
        try:
            response = await client.get(PROFILE_API)
            response.raise_for_status()
            profiles = response.json()
        except httpx.HTTPStatusError as exc:
            return {
                "agent": "HUNTER", "status": "error", "stage": "profiles",
                "message": f"DexScreener HTTP {exc.response.status_code}",
                "tokens": [],
            }
        except (httpx.HTTPError, ValueError) as exc:
            return {
                "agent": "HUNTER", "status": "error", "stage": "profiles",
                "message": f"Profiles request failed: {type(exc).__name__}",
                "tokens": [],
            }

        if isinstance(profiles, dict):
            profiles = profiles.get("profiles") or profiles.get("tokens") or []
        if not isinstance(profiles, list):
            return {
                "agent": "HUNTER", "status": "error",
                "message": "Unexpected profiles response format", "tokens": [],
            }

        tokens = []
        checked = 0
        failed = 0

        for profile in profiles:
            if len(tokens) >= max(1, min(int(limit), 30)):
                break
            if not isinstance(profile, dict):
                continue

            chain = profile.get("chainId")
            address = profile.get("tokenAddress")
            if not isinstance(chain, str) or not isinstance(address, str):
                continue
            if chain_id and chain.lower() != chain_id.lower():
                continue

            checked += 1
            pairs = []

            # Preferred chain-specific endpoint; legacy endpoint is fallback.
            for url in (
                f"{TOKENS_API}/{chain}/{address}",
                f"{LEGACY_API}/{address}",
            ):
                try:
                    result = await client.get(url)
                    result.raise_for_status()
                    pairs = _pairs(result.json())
                    if pairs:
                        break
                except (httpx.HTTPError, ValueError):
                    continue

            matching = [
                p for p in pairs
                if isinstance(p, dict)
                and (p.get("chainId") or "").lower() == chain.lower()
            ]
            if not matching:
                failed += 1
                continue

            pair = max(matching, key=_liquidity)
            base = pair.get("baseToken") or {}
            liquidity = pair.get("liquidity") or {}
            volume = pair.get("volume") or {}

            tokens.append({
                "chain": chain,
                "name": base.get("name"),
                "symbol": base.get("symbol"),
                "address": address,
                "price_usd": pair.get("priceUsd"),
                "liquidity_usd": liquidity.get("usd"),
                "volume_24h_usd": volume.get("h24"),
                "url": pair.get("url"),
                "profile_url": profile.get("url"),
            })

        return {
            "agent": "HUNTER",
            "status": "success" if tokens else "empty",
            "results_count": len(tokens),
            "profiles_checked": checked,
            "lookups_without_pairs": failed,
            "tokens": tokens,
            "notice": "Recent profiles are not necessarily newly created tokens.",
        }
