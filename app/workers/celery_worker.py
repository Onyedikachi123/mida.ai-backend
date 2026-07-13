"""Celery worker entrypoint: `celery -A app.workers.celery_worker worker -l info`.

Importing model_registry ensures every domain's SQLAlchemy models are
registered before any task touches the database (mirrors what Alembic does).
"""

from app.infrastructure import model_registry  # noqa: F401
from app.infrastructure.celery_app import celery_app

__all__ = ["celery_app"]
