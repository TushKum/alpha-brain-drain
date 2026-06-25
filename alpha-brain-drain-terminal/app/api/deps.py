"""Shared FastAPI dependencies: DB session, settings, and API-key auth."""

from __future__ import annotations

from typing import Annotated, Optional

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db.session import get_session

SessionDep = Annotated[AsyncSession, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


async def require_api_key(
    settings: SettingsDep,
    x_api_key: Annotated[Optional[str], Header(description="API key for write access.")] = None,
) -> str:
    """Guard write endpoints with a simple `X-API-Key` header check.

    If no keys are configured (``API_KEYS`` empty) auth is treated as disabled —
    convenient for local dev, but every real deployment MUST set keys.
    """
    valid = settings.api_key_set
    if not valid:
        return "anonymous"
    if not x_api_key or x_api_key not in valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid API key. Provide a valid 'X-API-Key' header.",
            headers={"WWW-Authenticate": "API-Key"},
        )
    return x_api_key


ApiKeyDep = Annotated[str, Depends(require_api_key)]
