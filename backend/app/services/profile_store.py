"""Redis cache for structured CompanyProfile JSON to avoid repeat Gemini calls."""

from __future__ import annotations

from redis.asyncio import Redis

from app.config import settings
from app.schemas import CompanyProfile

PROFILE_KEY_PREFIX = "sitelens:profile:"
SITES_SET_KEY = "sitelens:sites"


def _get_redis_client() -> Redis:
    """Create an async Redis client from settings."""
    return Redis.from_url(settings.redis_url, decode_responses=True)


def _profile_key(site_id: str) -> str:
    return f"{PROFILE_KEY_PREFIX}{site_id}"


async def save_company_profile(profile: CompanyProfile) -> None:
    """Persist a structured CompanyProfile in Redis with configurable TTL."""
    client = _get_redis_client()
    try:
        key = _profile_key(profile.site_id)
        payload = profile.model_dump_json()
        if settings.profile_cache_ttl > 0:
            await client.set(key, payload, ex=settings.profile_cache_ttl)
        else:
            await client.set(key, payload)
        await client.sadd(SITES_SET_KEY, profile.site_id)
    finally:
        await client.aclose()


async def get_company_profile(site_id: str) -> CompanyProfile | None:
    """Load a cached CompanyProfile from Redis by site_id, or None if missing/expired."""
    client = _get_redis_client()
    try:
        raw = await client.get(_profile_key(site_id))
        if not raw:
            return None
        return CompanyProfile.model_validate_json(raw)
    finally:
        await client.aclose()


async def list_company_profiles() -> list[CompanyProfile]:
    """List all cached company profiles stored in Redis."""
    client = _get_redis_client()
    try:
        site_ids = await client.smembers(SITES_SET_KEY)
        if not site_ids:
            return []

        ordered_ids = sorted(site_ids)
        keys = [_profile_key(sid) for sid in ordered_ids]
        values = await client.mget(keys)

        profiles: list[CompanyProfile] = []
        expired_ids: list[str] = []
        for sid, raw in zip(ordered_ids, values, strict=True):
            if raw:
                profiles.append(CompanyProfile.model_validate_json(raw))
            else:
                expired_ids.append(sid)

        if expired_ids:
            await client.srem(SITES_SET_KEY, *expired_ids)

        return profiles
    finally:
        await client.aclose()
