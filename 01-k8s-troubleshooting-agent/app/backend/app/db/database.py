"""Database connection. One SQLite file: data/investigations.db.

init_db() is called once at startup. If it fails (e.g. the data folder is not
writable), the app still runs; only history is unavailable.
"""

from pathlib import Path

from loguru import logger
from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


SessionLocal = sessionmaker(expire_on_commit=False)
_engine: Engine | None = None


def init_db(url: str) -> bool:
    """Connect and create tables. Returns False (and logs why) if that fails."""
    global _engine
    try:
        parsed = make_url(url)
        if parsed.get_backend_name() == "sqlite" and parsed.database and parsed.database != ":memory:":
            Path(parsed.database).parent.mkdir(parents=True, exist_ok=True)
        engine = create_engine(url, connect_args={"check_same_thread": False} if url.startswith("sqlite") else {})

        from app.db import models  # noqa: F401 - registers the tables on Base

        Base.metadata.create_all(engine)
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "History database unavailable ({}). Is the data folder writable by the app user? {}",
            type(exc).__name__,
            str(exc)[:200],
        )
        _engine = None
        return False
    _engine = engine
    SessionLocal.configure(bind=engine)
    logger.info("History database ready ({})", parsed.render_as_string(hide_password=True))
    return True


def is_ready() -> bool:
    return _engine is not None


def get_session() -> Session:
    if _engine is None:
        raise RuntimeError("History database is not available")
    return SessionLocal()
