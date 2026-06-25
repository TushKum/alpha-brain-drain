"""SQLAlchemy declarative base.

Kept in its own module (with no model imports) so Alembic and the ORM models can
both import `Base` without circular-import headaches.
"""

from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""
