"""SQLite cache for structured CompanyProfile JSON to avoid repeat Gemini calls."""

from __future__ import annotations

import asyncio
import json
import sqlite3
from pathlib import Path

from app.config import settings
from app.schemas import CompanyProfile


def _init_db(db_path: Path) -> None:
    """Create parent directory and profiles table if they do not exist."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS company_profiles (
                site_id TEXT PRIMARY KEY,
                url TEXT NOT NULL,
                profile_json TEXT NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()


def _save_sync(profile: CompanyProfile) -> None:
    db_path = Path(settings.sqlite_db_path)
    _init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO company_profiles (site_id, url, profile_json, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(site_id) DO UPDATE SET
                url = excluded.url,
                profile_json = excluded.profile_json,
                updated_at = CURRENT_TIMESTAMP
            """,
            (profile.site_id, profile.url, profile.model_dump_json()),
        )
        conn.commit()


def _get_sync(site_id: str) -> CompanyProfile | None:
    db_path = Path(settings.sqlite_db_path)
    if not db_path.exists():
        return None
    _init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT profile_json FROM company_profiles WHERE site_id = ?",
            (site_id,),
        ).fetchone()
    if not row:
        return None
    return CompanyProfile.model_validate_json(row[0])


def _list_sync() -> list[CompanyProfile]:
    db_path = Path(settings.sqlite_db_path)
    if not db_path.exists():
        return []
    _init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            "SELECT profile_json FROM company_profiles ORDER BY updated_at DESC"
        ).fetchall()
    return [CompanyProfile.model_validate(json.loads(r[0])) for r in rows]


async def save_company_profile(profile: CompanyProfile) -> None:
    """Persist a structured CompanyProfile in the SQLite cache."""
    await asyncio.to_thread(_save_sync, profile)


async def get_company_profile(site_id: str) -> CompanyProfile | None:
    """Load a cached CompanyProfile by site_id, or None if not cached."""
    return await asyncio.to_thread(_get_sync, site_id)


async def list_company_profiles() -> list[CompanyProfile]:
    """List all cached company profiles."""
    return await asyncio.to_thread(_list_sync)
