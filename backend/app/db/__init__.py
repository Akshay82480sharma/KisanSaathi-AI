"""Database package for KisanSaathi-AI.

Exports SQLAlchemy declarative models, session dependencies, and engine management utilities.
"""

from app.db.models import (
    Base,
    Conversation,
    Farmer,
    Feedback,
    Message,
    QueryLog,
)
from app.db.session import (
    async_session_factory,
    check_db_health,
    close_db,
    create_app_engine,
    engine,
    get_db,
    init_db,
)

__all__ = [
    "Base",
    "Farmer",
    "Conversation",
    "Message",
    "QueryLog",
    "Feedback",
    "engine",
    "async_session_factory",
    "get_db",
    "init_db",
    "close_db",
    "check_db_health",
    "create_app_engine",
]
