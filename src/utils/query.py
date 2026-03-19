"""Reusable SQLAlchemy query helpers."""

from sqlalchemy import Select


def active_only(query: Select, model) -> Select:
    """Add a soft-delete filter when the model exposes deleted_at."""
    if hasattr(model, "deleted_at"):
        return query.where(model.deleted_at.is_(None))
    return query
