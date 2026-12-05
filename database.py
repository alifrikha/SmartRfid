"""SQLite persistence layer for the smart product intake dashboard.

The database file is created next to this module on first import/startup and is
seeded with ten realistic products (and a few history entries) when empty.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Iterator

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "products.db"

DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def now() -> str:
    return datetime.now().strftime(DATE_FORMAT)


def minutes_ago(minutes: int) -> str:
    return (datetime.now() - timedelta(minutes=minutes)).strftime(DATE_FORMAT)


# The three admin-facing notification states (plus the neutral ready state).
EVENTS: dict[str, dict[str, str]] = {
    "unclear_piece": {
        "event_type": "unclear_piece",
        "tone": "warning",
        "badge": "Pièce floue",
        "message": "Veuillez repositionner la pièce : elle n'est pas claire",
        "detail": "La lecture camera / RFID est ambiguë. Repositionnez la pièce puis relancez la capture.",
        "log_message": "Lecture floue : repositionnement de la pièce demandé par l'agent.",
    },
    "missing_info": {
        "event_type": "missing_info",
        "tone": "info",
        "badge": "Informations requises",
        "message": "Remplir les informations",
        "detail": "Des données sont partielles : complétez les champs du produit avant de l'enregistrer.",
        "log_message": "Informations partielles détectées : attente de saisie administrative.",
    },
    "product_added": {
        "event_type": "product_added",
        "tone": "success",
        "badge": "Ajouté",
        "message": "Success : Produit ajouté",
        "detail": "Le produit a été enregistré dans la base SQLite et ajouté à l'historique.",
        "log_message": "Nouveau produit ajouté à la base de données.",
    },
    "ready": {
        "event_type": "ready",
        "tone": "ready",
        "badge": "Prêt",
        "message": "Système prêt",
        "detail": "L'agent est en attente d'un nouvel événement camera / RFID.",
        "log_message": "Système remis à l'état prêt.",
    },
}

# Friendly aliases accepted from external camera / AI agent scripts.
EVENT_ALIASES: dict[str, str] = {
    "unclear": "unclear_piece",
    "unclear_piece": "unclear_piece",
    "reposition": "unclear_piece",
    "repositionner": "unclear_piece",
    "camera_unclear": "unclear_piece",
    "partial": "missing_info",
    "partial_data": "missing_info",
    "incomplete": "missing_info",
    "missing_info": "missing_info",
    "missing_information": "missing_info",
    "added": "product_added",
    "success": "product_added",
    "product_added": "product_added",
    "success_added": "product_added",
    "ready": "ready",
    "reset": "ready",
    "idle": "ready",
}

SEED_PRODUCTS: list[tuple[str, str, str, int, float, str, str]] = [
    ("Casque Bose QuietComfort 45", "RFID-AUD-1001", "Audio", 24, 329.99, "En stock", minutes_ago(35)),
    ("Clavier Logitech MX Mechanical", "SKU-PER-1002", "Périphériques", 15, 149.99, "En stock", minutes_ago(90)),
    ('Écran Dell UltraSharp 27" 4K', "SKU-ECR-1003", "Affichage", 8, 549.00, "Stock faible", minutes_ago(240)),
    ("Terminal RFID Zebra TC22", "RFID-ZEB-TC22", "RFID / Scan", 12, 899.00, "En stock", minutes_ago(720)),
    ("Samsung Galaxy S24 128 Go", "SKU-TEL-1005", "Téléphonie", 19, 799.99, "En stock", minutes_ago(1500)),
    ("Imprimante d'étiquettes Zebra ZD421", "SKU-IMP-1006", "Impression", 6, 329.00, "Stock faible", minutes_ago(2880)),
    ("Lenovo ThinkPad X1 Carbon Gen 11", "SKU-INF-1007", "Informatique", 11, 1399.00, "En stock", minutes_ago(6000)),
    ("Souris Logitech MX Master 3S", "SKU-PER-1008", "Périphériques", 32, 99.99, "En stock", minutes_ago(12000)),
    ("Scanner Honeywell Voyager 1202g", "RFID-HON-1202", "RFID / Scan", 14, 179.00, "En stock", minutes_ago(30000)),
    ("Casque de sécurité V-Gard", "SKU-SEC-1010", "Sécurité", 40, 29.90, "En stock", minutes_ago(50000)),
]


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """Yield a configured connection, commit on success, roll back on error."""
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create the schema and seed initial data. Safe to call on every startup."""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                name         TEXT NOT NULL,
                sku_or_rfid  TEXT NOT NULL UNIQUE,
                category     TEXT NOT NULL DEFAULT 'Non classé',
                quantity     INTEGER NOT NULL DEFAULT 0,
                price        REAL NOT NULL DEFAULT 0,
                status       TEXT NOT NULL DEFAULT 'En stock',
                created_at   TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS history_logs (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type   TEXT NOT NULL,
                message      TEXT NOT NULL,
                product_name TEXT,
                created_at   TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS agent_state (
                id          INTEGER PRIMARY KEY CHECK (id = 1),
                event_type  TEXT NOT NULL,
                tone        TEXT NOT NULL,
                badge       TEXT NOT NULL,
                message     TEXT NOT NULL,
                detail      TEXT NOT NULL,
                updated_at  TEXT NOT NULL
            )
            """
        )

        if conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
            conn.executemany(
                """INSERT INTO products
                   (name, sku_or_rfid, category, quantity, price, status, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                SEED_PRODUCTS,
            )
            conn.executemany(
                """INSERT INTO history_logs (event_type, message, product_name, created_at)
                   VALUES (?, ?, ?, ?)""",
                [
                    ("system_seed", "Base initialisée avec 10 produits de démonstration.", None, minutes_ago(50000)),
                    ("product_added", "Produit ajouté lors du seeding initial.", "Casque Bose QuietComfort 45", minutes_ago(35)),
                    ("ready", "Agent prêt à recevoir des événements camera / RFID.", None, minutes_ago(30)),
                ],
            )

        if conn.execute("SELECT id FROM agent_state WHERE id = 1").fetchone() is None:
            ready = EVENTS["ready"]
            conn.execute(
                """INSERT INTO agent_state (id, event_type, tone, badge, message, detail, updated_at)
                   VALUES (1, ?, ?, ?, ?, ?, ?)""",
                (ready["event_type"], ready["tone"], ready["badge"], ready["message"], ready["detail"], now()),
            )


def _as_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


def list_products(search: str = "") -> list[dict[str, Any]]:
    query = """SELECT id, name, sku_or_rfid, category, quantity, price, status, created_at
               FROM products"""
    params: tuple[Any, ...] = ()
    if search.strip():
        query += """ WHERE name LIKE ? OR sku_or_rfid LIKE ? OR category LIKE ? OR status LIKE ?"""
        term = f"%{search.strip()}%"
        params = (term, term, term, term)
    query += " ORDER BY id DESC"
    with get_connection() as conn:
        return [dict(row) for row in conn.execute(query, params).fetchall()]


def get_product(product_id: int) -> dict[str, Any] | None:
    with get_connection() as conn:
        return _as_dict(conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone())


def add_product(data: dict[str, Any]) -> dict[str, Any]:
    category = str(data.get("category") or "").strip() or "Non classé"
    status = str(data.get("status") or "").strip() or "En stock"
    with get_connection() as conn:
        cursor = conn.execute(
            """INSERT INTO products (name, sku_or_rfid, category, quantity, price, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                data["name"].strip(),
                data["sku_or_rfid"].strip(),
                category,
                int(data["quantity"]),
                float(data["price"]),
                status,
                now(),
            ),
        )
        return _as_dict(conn.execute("SELECT * FROM products WHERE id = ?", (cursor.lastrowid,)).fetchone())


def delete_product(product_id: int) -> dict[str, Any] | None:
    with get_connection() as conn:
        product = _as_dict(conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone())
        if product is None:
            return None
        conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        return product


def increment_stock(product_id: int, amount: int = 1) -> dict[str, Any] | None:
    with get_connection() as conn:
        conn.execute("UPDATE products SET quantity = quantity + ? WHERE id = ?", (amount, product_id))
        return _as_dict(conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone())


def log_event(event_type: str, message: str, product_name: str | None = None, created_at: str | None = None) -> dict[str, Any]:
    with get_connection() as conn:
        cursor = conn.execute(
            """INSERT INTO history_logs (event_type, message, product_name, created_at)
               VALUES (?, ?, ?, ?)""",
            (event_type, message, product_name, created_at or now()),
        )
        return _as_dict(conn.execute("SELECT * FROM history_logs WHERE id = ?", (cursor.lastrowid,)).fetchone())


def get_logs(limit: int = 100) -> list[dict[str, Any]]:
    with get_connection() as conn:
        return [
            dict(row)
            for row in conn.execute(
                "SELECT * FROM history_logs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        ]


def get_state() -> dict[str, Any]:
    with get_connection() as conn:
        row = _as_dict(conn.execute("SELECT * FROM agent_state WHERE id = 1").fetchone())
    if row is None:
        ready = EVENTS["ready"]
        return {**ready, "updated_at": now()}
    return row


def set_event(event_type: str, product_name: str | None = None, detail: str | None = None) -> dict[str, Any]:
    """Set the banner state from a known event key (or a friendly alias)."""
    key = EVENT_ALIASES.get(event_type, event_type)
    definition = EVENTS.get(key)
    if definition is None:
        raise ValueError(f"Unknown event type: {event_type}")
    if product_name is not None:
        product_name = str(product_name)
    if detail is not None:
        detail = str(detail)
    timestamp = now()
    with get_connection() as conn:
        conn.execute(
            """UPDATE agent_state
               SET event_type = ?, tone = ?, badge = ?, message = ?, detail = ?, updated_at = ?
               WHERE id = 1""",
            (
                definition["event_type"],
                definition["tone"],
                definition["badge"],
                definition["message"],
                detail or definition["detail"],
                timestamp,
            ),
        )
    log_event(
        definition["event_type"],
        definition["log_message"],
        product_name,
        timestamp,
    )
    return get_state()


def notify_product_added(product: dict[str, Any]) -> dict[str, Any]:
    """Set success banner + history entry after a real product insertion."""
    return set_event("product_added", product_name=product["name"])


def get_kpis() -> dict[str, Any]:
    week_ago = (datetime.now() - timedelta(days=7)).strftime(DATE_FORMAT)
    state = get_state()
    with get_connection() as conn:
        total = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        quantity = conn.execute("SELECT COALESCE(SUM(quantity), 0) FROM products").fetchone()[0]
        recent = conn.execute("SELECT COUNT(*) FROM products WHERE created_at >= ?", (week_ago,)).fetchone()[0]
        low_stock = conn.execute("SELECT COUNT(*) FROM products WHERE quantity < 10").fetchone()[0]
        last_log = conn.execute("SELECT created_at FROM history_logs ORDER BY id DESC LIMIT 1").fetchone()
    return {
        "total_products": total,
        "total_quantity": quantity,
        "recent_count": recent,
        "low_stock": low_stock,
        "state_badge": state["badge"],
        "state_message": state["message"],
        "last_event_at": last_log["created_at"] if last_log else "—",
    }
