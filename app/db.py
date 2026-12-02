"""SQLite: rate limit per IP og tokenlogg for kostnadskontroll."""

import hashlib
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

DB_FIL = Path(__file__).resolve().parent.parent / "data" / "rs.db"
GRATIS_PER_DOGN = int(os.environ.get("RS_GRATIS_PER_DOGN", "5"))
# IP-er lagres bare som saltet hash, kun for kvoten, og slettes etter 48 timer.
# Saltet settes i /etc/reklamesjekk/env (RS_IP_SALT); uten det brukes et tilfeldig salt per oppstart.
SALT = os.environ.get("RS_IP_SALT") or os.urandom(16).hex()
KVOTE_OPPBEVARING = timedelta(hours=48)


def _kobling() -> sqlite3.Connection:
    k = sqlite3.connect(DB_FIL, timeout=10)
    k.execute("PRAGMA journal_mode=WAL")
    return k


def init() -> None:
    with _kobling() as k:
        k.executescript(
            """
            CREATE TABLE IF NOT EXISTS sjekker (
                id INTEGER PRIMARY KEY,
                tid TEXT NOT NULL,
                ip_hash TEXT NOT NULL,
                status TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS sjekker_ip_tid ON sjekker(ip_hash, tid);
            CREATE TABLE IF NOT EXISTS bruk (
                id INTEGER PRIMARY KEY,
                tid TEXT NOT NULL,
                ip_hash TEXT NOT NULL,
                modell TEXT,
                input_tokens INTEGER,
                output_tokens INTEGER,
                cache_read_tokens INTEGER,
                cache_write_tokens INTEGER,
                stop_reason TEXT,
                tegn INTEGER
            );
            """
        )


def ip_hash(ip: str) -> str:
    return hashlib.sha256((SALT + ip).encode()).hexdigest()[:32]


def _naa() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def gjenstaende(ih: str) -> int:
    grense = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="seconds")
    with _kobling() as k:
        (n,) = k.execute(
            "SELECT COUNT(*) FROM sjekker WHERE ip_hash=? AND tid>? AND status='ok'",
            (ih, grense),
        ).fetchone()
    return max(0, GRATIS_PER_DOGN - n)


def registrer_sjekk(ih: str, status: str) -> None:
    grense = (datetime.now(timezone.utc) - KVOTE_OPPBEVARING).isoformat(timespec="seconds")
    with _kobling() as k:
        k.execute("INSERT INTO sjekker(tid, ip_hash, status) VALUES (?,?,?)", (_naa(), ih, status))
        k.execute("DELETE FROM sjekker WHERE tid<?", (grense,))


def logg_bruk(bruk: dict, tegn: int) -> None:
    """Anonym bruksstatistikk: ingen IP og ingen tekst."""
    with _kobling() as k:
        k.execute(
            """INSERT INTO bruk(tid, ip_hash, modell, input_tokens, output_tokens,
               cache_read_tokens, cache_write_tokens, stop_reason, tegn)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (
                _naa(),
                "",
                bruk.get("modell"),
                bruk.get("input_tokens"),
                bruk.get("output_tokens"),
                bruk.get("cache_read_tokens"),
                bruk.get("cache_write_tokens"),
                bruk.get("stop_reason"),
                tegn,
            ),
        )
