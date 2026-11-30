"""Per-user-month markdown store for receipts.

Layout:
    data/receipts/<user_id>/<YYYY-MM>.md

Each user gets their own subfolder so files never collide and per-user
operations (list / backup / delete) are trivial.
"""
import os
from datetime import datetime
from typing import List, Dict

DATA_DIR = os.getenv("DATA_DIR", "data/receipts")

_HEADER_TEMPLATE = """# Receipts — {month} — User {user_id}

| # | Date | Vendor | Items | Total (RM) | Category |
|---|------|--------|-------|------------|----------|
"""


def _user_dir(user_id: int) -> str:
    path = os.path.join(DATA_DIR, str(user_id))
    os.makedirs(path, exist_ok=True)
    return path


def _file_path(user_id: int, year_month: str) -> str:
    return os.path.join(_user_dir(user_id), f"{year_month}.md")


def _current_year_month() -> str:
    return datetime.now().strftime("%Y-%m")


def _readable_month(year_month: str) -> str:
    return datetime.strptime(year_month, "%Y-%m").strftime("%B %Y")


def _format_items(items) -> str:
    if not items:
        return "-"
    if isinstance(items, list):
        return "; ".join(str(i) for i in items[:5])
    return str(items)


def _escape_pipe(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def append_receipt(user_id: int, receipt: Dict, year_month: str = None) -> str:
    """Append a receipt row to user's current-month MD file. Returns file path."""
    ym = year_month or _current_year_month()
    path = _file_path(user_id, ym)

    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(_HEADER_TEMPLATE.format(month=_readable_month(ym), user_id=user_id))

    existing = read_receipts(user_id, ym)
    next_num = len(existing) + 1

    row = "| {n} | {date} | {vendor} | {items} | {total} | {category} |\n".format(
        n=next_num,
        date=_escape_pipe(receipt.get("date") or "?"),
        vendor=_escape_pipe(receipt.get("vendor") or "?"),
        items=_escape_pipe(_format_items(receipt.get("items"))),
        total=f"{float(receipt.get('total') or 0):.2f}",
        category=_escape_pipe(receipt.get("category") or "Other"),
    )

    with open(path, "a", encoding="utf-8") as f:
        f.write(row)

    return path


def read_receipts(user_id: int, year_month: str = None) -> List[Dict]:
    """Read all receipts for a user-month. Returns list of dicts."""
    ym = year_month or _current_year_month()
    path = _file_path(user_id, ym)
    if not os.path.exists(path):
        return []

    receipts = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line.startswith("|") or line.startswith("| #") or line.startswith("|---"):
                continue
            cols = [c.strip() for c in line.strip("|").split("|")]
            if len(cols) < 6:
                continue
            try:
                receipts.append({
                    "num": int(cols[0]),
                    "date": cols[1],
                    "vendor": cols[2],
                    "items": cols[3],
                    "total": float(cols[4]),
                    "category": cols[5],
                })
            except (ValueError, IndexError):
                continue
    return receipts


def get_month_total(user_id: int, year_month: str = None) -> float:
    return sum(r["total"] for r in read_receipts(user_id, year_month))


def get_file_path(user_id: int, year_month: str = None) -> str:
    ym = year_month or _current_year_month()
    return _file_path(user_id, ym)


def delete_receipt(user_id: int, num: int, year_month: str = None) -> bool:
    """Delete the receipt with the given row number and renumber remaining rows.

    Returns True if a row was removed, False if no such row exists.
    """
    ym = year_month or _current_year_month()
    rows = read_receipts(user_id, ym)
    target = next((r for r in rows if r["num"] == num), None)
    if not target:
        return False

    remaining = [r for r in rows if r["num"] != num]
    path = _file_path(user_id, ym)
    with open(path, "w", encoding="utf-8") as f:
        f.write(_HEADER_TEMPLATE.format(month=_readable_month(ym), user_id=user_id))
        for i, r in enumerate(remaining, start=1):
            f.write(
                "| {n} | {date} | {vendor} | {items} | {total:.2f} | {category} |\n".format(
                    n=i,
                    date=_escape_pipe(r["date"]),
                    vendor=_escape_pipe(r["vendor"]),
                    items=_escape_pipe(r["items"]),
                    total=r["total"],
                    category=_escape_pipe(r["category"]),
                )
            )
    return True
