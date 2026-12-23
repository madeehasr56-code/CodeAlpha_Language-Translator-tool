"""Optional database storage for translation history.

Uses Azure SQL Database. Add a [database] section to Streamlit Secrets.
Without it, the app still runs and keeps history for the current session only.
"""
from datetime import datetime, timezone

import streamlit as st
from sqlalchemy import (Column, DateTime, Integer, MetaData, Table, Unicode,
                        UnicodeText, create_engine)
from sqlalchemy.engine import URL

metadata = MetaData()

# A separate table, so data from your other project is not touched
history_table = Table(
    "translator_history",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("session_id", Unicode(36), nullable=False, index=True),
    Column("created_at", DateTime, nullable=False),
    Column("from_lang", Unicode(80), nullable=False),
    Column("to_lang", Unicode(80), nullable=False),
    Column("source_text", UnicodeText, nullable=False),
    Column("translated_text", UnicodeText, nullable=False),
)


def _settings() -> dict:
    """The [database] section of Streamlit Secrets, or {} if it is missing."""
    try:
        return dict(st.secrets.get("database", {}))
    except FileNotFoundError:  # no secrets file at all
        return {}


def is_configured() -> bool:
    return all(_settings().get(k) for k in ("server", "database", "username", "password"))


@st.cache_resource
def _engine(server: str, database: str, username: str, password: str):
    """Connect once and create the table if it does not exist yet."""
    server = server.strip().removeprefix("tcp:").split(",")[0]
    if server.endswith(".database.windows.net") and "@" not in username:
        username = f"{username}@{server.split('.')[0]}"
    # URL.create handles special characters in the password
    url = URL.create("mssql+pymssql", username=username, password=password,
                     host=server, port=1433, database=database)
    engine = create_engine(url, pool_pre_ping=True,
                           connect_args={"login_timeout": 30, "timeout": 30})
    metadata.create_all(engine)
    return engine


def save(session_id: str, rows: list) -> None:
    """Save a list of translation rows."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    records = [{**row, "session_id": session_id, "created_at": now} for row in rows]
    cfg = _settings()
    engine = _engine(cfg["server"], cfg["database"], cfg["username"], cfg["password"])
    with engine.begin() as conn:
        conn.execute(history_table.insert(), records)
