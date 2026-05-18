import sqlite3
from pathlib import Path
from datetime import date, datetime
from typing import List, Optional, Dict, Tuple
from models import Transaction, MonthlySummary

DB_PATH = Path(__file__).parent / "data" / "finanzas.db"


def get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS transactions (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                date            TEXT    NOT NULL,
                description     TEXT    NOT NULL,
                raw_description TEXT,
                amount          REAL    NOT NULL,
                category        TEXT    NOT NULL,
                bank            TEXT    NOT NULL,
                source_file     TEXT,
                hash            TEXT    UNIQUE NOT NULL,
                imported_at     TEXT    DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_date     ON transactions(date);
            CREATE INDEX IF NOT EXISTS idx_category ON transactions(category);
            CREATE INDEX IF NOT EXISTS idx_amount   ON transactions(amount);

            CREATE TABLE IF NOT EXISTS category_overrides (
                pattern  TEXT PRIMARY KEY,
                category TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS import_log (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                filename    TEXT,
                bank        TEXT,
                imported_at TEXT DEFAULT (datetime('now')),
                inserted    INTEGER,
                duplicates  INTEGER
            );
        """)


def insert_transactions(txns: List[Transaction]) -> Tuple[int, int]:
    """Returns (inserted, duplicates)."""
    inserted = 0
    duplicates = 0
    with get_conn() as conn:
        for t in txns:
            try:
                conn.execute(
                    """INSERT INTO transactions
                       (date, description, raw_description, amount, category, bank, source_file, hash)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (str(t.date), t.description, t.raw_description,
                     t.amount, t.category, t.bank, t.source_file, t.hash)
                )
                inserted += 1
            except sqlite3.IntegrityError:
                duplicates += 1
    return inserted, duplicates


def log_import(filename: str, bank: str, inserted: int, duplicates: int) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO import_log (filename, bank, inserted, duplicates) VALUES (?, ?, ?, ?)",
            (filename, bank, inserted, duplicates)
        )


def get_transactions(
    year: Optional[int] = None,
    month: Optional[int] = None,
    category: Optional[str] = None,
    bank: Optional[str] = None,
    limit: Optional[int] = None,
) -> List[Transaction]:
    query = "SELECT * FROM transactions WHERE 1=1"
    params: list = []

    if year and month:
        start = f"{year}-{month:02d}-01"
        end_month = month + 1 if month < 12 else 1
        end_year = year if month < 12 else year + 1
        end = f"{end_year}-{end_month:02d}-01"
        query += " AND date >= ? AND date < ?"
        params += [start, end]
    elif year:
        query += " AND date >= ? AND date < ?"
        params += [f"{year}-01-01", f"{year+1}-01-01"]

    if category:
        query += " AND category = ?"
        params.append(category)
    if bank:
        query += " AND bank = ?"
        params.append(bank)

    query += " ORDER BY date DESC"
    if limit:
        query += f" LIMIT {limit}"

    with get_conn() as conn:
        rows = conn.execute(query, params).fetchall()

    return [_row_to_txn(r) for r in rows]


def get_monthly_summary(year: int, month: int) -> MonthlySummary:
    txns = get_transactions(year=year, month=month)
    income = sum(t.amount for t in txns if t.amount > 0)
    expenses = sum(t.amount for t in txns if t.amount < 0)

    by_cat: Dict[str, float] = {}
    for t in txns:
        if t.amount < 0:
            by_cat[t.category] = by_cat.get(t.category, 0) + abs(t.amount)

    return MonthlySummary(
        year=year,
        month=month,
        total_income=income,
        total_expenses=abs(expenses),
        balance=income + expenses,
        by_category=dict(sorted(by_cat.items(), key=lambda x: x[1], reverse=True)),
        transaction_count=len(txns),
    )


def get_available_months() -> List[Tuple[int, int]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT DISTINCT strftime('%Y', date) as y, strftime('%m', date) as m "
            "FROM transactions ORDER BY y DESC, m DESC"
        ).fetchall()
    return [(int(r["y"]), int(r["m"])) for r in rows]


def get_all_categories() -> List[str]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT DISTINCT category FROM transactions ORDER BY category"
        ).fetchall()
    return [r["category"] for r in rows]


def update_category(transaction_id: int, new_category: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE transactions SET category = ? WHERE id = ?",
            (new_category, transaction_id)
        )


def add_override(pattern: str, category: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO category_overrides (pattern, category) VALUES (?, ?)",
            (pattern.lower(), category)
        )


def get_overrides() -> Dict[str, str]:
    with get_conn() as conn:
        rows = conn.execute("SELECT pattern, category FROM category_overrides").fetchall()
    return {r["pattern"]: r["category"] for r in rows}


def get_stats() -> Dict:
    with get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) as n FROM transactions").fetchone()["n"]
        months = conn.execute(
            "SELECT COUNT(DISTINCT strftime('%Y-%m', date)) as n FROM transactions"
        ).fetchone()["n"]
        first = conn.execute("SELECT MIN(date) as d FROM transactions").fetchone()["d"]
        last = conn.execute("SELECT MAX(date) as d FROM transactions").fetchone()["d"]
        banks = conn.execute(
            "SELECT bank, COUNT(*) as n FROM transactions GROUP BY bank ORDER BY n DESC"
        ).fetchall()
    return {
        "total_transactions": total,
        "months_covered": months,
        "first_date": first,
        "last_date": last,
        "banks": [(r["bank"], r["n"]) for r in banks],
    }


def _row_to_txn(row: sqlite3.Row) -> Transaction:
    return Transaction(
        id=row["id"],
        date=date.fromisoformat(row["date"]),
        description=row["description"],
        raw_description=row["raw_description"] or "",
        amount=row["amount"],
        category=row["category"],
        bank=row["bank"],
        source_file=row["source_file"] or "",
    )
