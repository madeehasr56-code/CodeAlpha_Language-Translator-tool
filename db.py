"""Optional database storage for translation history.

Works with any PostgreSQL (Supabase, Neon, ...) or MySQL database.
Set DATABASE_URL in Streamlit Secrets. Without it, the app still runs
and keeps history only for the current browser session.
"""
from datetime import datetime, timezone

import streamlit as st
from sqlalchemy import (Column, DateTime, Integer, MetaData, String, Table,
                        Text, create_engine, inspect, text)

metadata = MetaData()

# A separate table, so data from your other project is not touched
history_table = Table(
    "translator_history",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("session_id", String(36), nullable=False, index=True),
    Column("created_at", DateTime, nullable=False),
    Column("from_lang", String(80), nullable=False),
    Column("to_lang", String(80), nullable=False),
    Column("source_text", Text, nullable=False),
    Column("translated_text", Text, nullable=False),
)


def _database_url() -> str:
    try:
        url = st.secrets.get("DATABASE_URL", "")
    except FileNotFoundError:  # no secrets file at all
        return ""
    # Make common URL formats understandable to SQLAlchemy
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    if url.startswith("mysql://"):
        url = url.replace("mysql://", "mysql+pymysql://", 1)
    return url


def is_configured() -> bool:
    return bool(_database_url())


@st.cache_resource
def _engine(url: str):
    """Connect once and create the table if it does not exist yet."""
    args = {} if url.startswith("sqlite") else {"connect_timeout": 10}
    engine = create_engine(url, pool_pre_ping=True, connect_args=args)
    is_new = not inspect(engine).has_table(history_table.name)
    metadata.create_all(engine)
    if is_new and engine.dialect.name == "postgresql":
        # Stops Supabase's public API from exposing the table
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE translator_history ENABLE ROW LEVEL SECURITY"))
    return engine


def save(session_id: str, rows: list) -> None:
    """Save a list of translation rows."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    records = [{**row, "session_id": session_id, "created_at": now} for row in rows]
    with _engine(_database_url()).begin() as conn:
        conn.execute(history_table.insert(), records)
