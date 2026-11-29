"""
SQLite cache for GST lookup results.
Stores every successful lookup to avoid repeated API calls.
"""
import sqlite3
import threading
from copy import copy
from datetime import datetime
from typing import Optional
from config import DB_PATH
from providers.base import GSTResult


_db_initialized = False
_init_lock = threading.Lock()
_mem_lock = threading.RLock()
_mem_cache: dict[str, GSTResult] = {}
_local = threading.local()


def _get_conn() -> sqlite3.Connection:
    """Return a thread-local persistent SQLite connection with WAL mode."""
    global _db_initialized
    conn = getattr(_local, "conn", None)
    if conn is None:
        conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        _local.conn = conn
    if not _db_initialized:
        with _init_lock:
            if not _db_initialized:
                _init_db_conn(conn)
                _db_initialized = True
    return conn


def _init_db_conn(conn: sqlite3.Connection):
    """Create tables if they don't exist using an existing connection."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS gst_cache (
            gstin       TEXT PRIMARY KEY,
            legal_name  TEXT,
            trade_name  TEXT,
            status      TEXT,
            pan         TEXT,
            state       TEXT,
            pincode     TEXT,
            address     TEXT,
            constitution TEXT,
            registration_date TEXT,
            taxpayer_type TEXT,
            source      TEXT,
            created_at  TEXT,
            updated_at  TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS search_history (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            gstin       TEXT NOT NULL,
            searched_at TEXT NOT NULL,
            source      TEXT,
            success     INTEGER DEFAULT 1
        )
    """)
    conn.commit()


def init_db():
    """Create tables if they don't exist."""
    _get_conn()


def get_cached(gstin: str) -> Optional[GSTResult]:
    """Retrieve a cached result by GSTIN (in-memory first, then SQLite)."""
    with _mem_lock:
        mem_hit = _mem_cache.get(gstin)
        if mem_hit is not None:
            return copy(mem_hit)

    conn = _get_conn()
    row = conn.execute("SELECT * FROM gst_cache WHERE gstin = ?", (gstin,)).fetchone()
    if row:
        res = GSTResult(
            gstin=row["gstin"],
            legal_name=row["legal_name"] or "",
            trade_name=row["trade_name"] or "",
            status=row["status"] or "",
            pan=row["pan"] or "",
            state=row["state"] or "",
            pincode=row["pincode"] or "",
            address=row["address"] or "",
            constitution=row["constitution"] or "",
            registration_date=row["registration_date"] or "",
            taxpayer_type=row["taxpayer_type"] or "",
            source=row["source"] or "cache",
        )
        with _mem_lock:
            _mem_cache[gstin] = copy(res)
        return res
    return None


def save_to_cache(result: GSTResult):
    """Insert or update a GST result in both in-memory cache and SQLite."""
    with _mem_lock:
        _mem_cache[result.gstin] = copy(result)

    now = datetime.now().isoformat()
    conn = _get_conn()
    conn.execute("""
        INSERT INTO gst_cache (
            gstin, legal_name, trade_name, status, pan, state,
            pincode, address, constitution, registration_date,
            taxpayer_type, source, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(gstin) DO UPDATE SET
            legal_name=excluded.legal_name,
            trade_name=excluded.trade_name,
            status=excluded.status,
            pan=excluded.pan,
            state=excluded.state,
            pincode=excluded.pincode,
            address=excluded.address,
            constitution=excluded.constitution,
            registration_date=excluded.registration_date,
            taxpayer_type=excluded.taxpayer_type,
            source=excluded.source,
            updated_at=excluded.updated_at
    """, (
        result.gstin, result.legal_name, result.trade_name,
        result.status, result.pan, result.state, result.pincode,
        result.address, result.constitution, result.registration_date,
        result.taxpayer_type, result.source, now, now,
    ))
    conn.commit()


def log_search(gstin: str, source: str, success: bool):
    """Log a search attempt in history."""
    conn = _get_conn()
    conn.execute(
        "INSERT INTO search_history (gstin, searched_at, source, success) VALUES (?, ?, ?, ?)",
        (gstin, datetime.now().isoformat(), source, int(success)),
    )
    conn.commit()


def get_history(limit: int = 100) -> list[dict]:
    """Get recent search history."""
    conn = _get_conn()
    rows = conn.execute(
        """SELECT h.gstin, h.searched_at, h.source, h.success,
                  c.legal_name, c.trade_name, c.status
           FROM search_history h
           LEFT JOIN gst_cache c ON h.gstin = c.gstin
           ORDER BY h.id DESC LIMIT ?""",
        (limit,),
    ).fetchall()
    return [dict(r) for r in rows]


def get_all_cached() -> list[dict]:
    """Get all cached results."""
    conn = _get_conn()
    rows = conn.execute("SELECT * FROM gst_cache ORDER BY updated_at DESC").fetchall()
    return [dict(r) for r in rows]


def get_cache_stats() -> dict:
    """Get cache statistics."""
    conn = _get_conn()
    total = conn.execute("SELECT COUNT(*) FROM gst_cache").fetchone()[0]
    searches = conn.execute("SELECT COUNT(*) FROM search_history").fetchone()[0]
    return {"cached_gstins": total, "total_searches": searches}
