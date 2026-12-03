import csv
import io
from datetime import datetime

import anvil.server
from anvil.tables import app_tables

# Different export sources format the Date column differently: manual
# WooCommerce exports use UK day/month/year (e.g. "03/08/2026 11:58"),
# while scheduled/plugin exports have been seen using ISO-style
# "YYYY-MM-DD HH:MM:SS" (e.g. "2026-12-02 20:50:37"). Try each known shape.
DATE_FORMATS = [
    "%d/%m/%Y %H:%M",
    "%d/%m/%Y %H:%M:%S",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
]
REQUIRED_COLUMNS = {"Order", "Date", "Status", "Coupons Used", "Total"}


def _parse_order_date(raw):
    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(raw, date_format)
        except ValueError:
            continue
    raise ValueError(f"Unrecognised date: {raw!r}")


@anvil.server.callable(require_user=True)
def import_orders_csv(csv_file):
    text = csv_file.get_bytes().decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))

    missing_columns = REQUIRED_COLUMNS - set(reader.fieldnames or [])
    if missing_columns:
        return {
            "created": 0,
            "updated": 0,
            "errors": [
                {"row": 1, "reason": f"Missing column(s): {', '.join(sorted(missing_columns))}"}
            ],
        }

    created = 0
    updated = 0
    errors = []

    for row_number, row in enumerate(reader, start=2):
        order_number = (row.get("Order") or "").strip()
        if not order_number:
            errors.append({"row": row_number, "reason": "Missing order number"})
            continue

        try:
            order_date = _parse_order_date(row["Date"].strip())
        except ValueError as exc:
            errors.append({"row": row_number, "reason": str(exc)})
            continue

        try:
            total = float(row["Total"].strip())
        except ValueError:
            errors.append({"row": row_number, "reason": f"Unrecognised total: {row['Total']!r}"})
            continue

        coupons = [c.strip() for c in (row.get("Coupons Used") or "").split(",") if c.strip()]
        status = (row.get("Status") or "").strip()

        existing = app_tables.orders.get(order_number=order_number)
        if existing:
            existing.update(order_date=order_date, status=status, total=total, coupons=coupons)
            updated += 1
        else:
            app_tables.orders.add_row(
                order_number=order_number,
                order_date=order_date,
                status=status,
                total=total,
                coupons=coupons,
            )
            created += 1

    return {"created": created, "updated": updated, "errors": errors}
