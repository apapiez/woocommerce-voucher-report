import anvil
from anvil.tables import app_tables

from Woocommerce_Coupon_Analysis.csv_import import import_orders_csv


def _csv_media(text):
    return anvil.BlobMedia("text/csv", text.encode("utf-8"), name="orders.csv")


def test_accepts_both_known_date_formats(logged_in_user):
    csv_text = (
        "Order,Date,Status,Coupons Used,Total\n"
        "1001,03/08/2026 11:58,Processing,save10,50.75\n"
        "1002,2026-12-02 20:50:37,Processing,save10,20.00\n"
    )

    result = import_orders_csv(_csv_media(csv_text))

    assert result["errors"] == []
    assert result["created"] == 2

    row_1 = app_tables.orders.get(order_number="1001")
    row_2 = app_tables.orders.get(order_number="1002")
    assert row_1["order_date"].strftime("%Y-%m-%d %H:%M") == "2026-08-03 11:58"
    assert row_2["order_date"].strftime("%Y-%m-%d %H:%M") == "2026-12-02 20:50"


def test_unparseable_date_is_reported_without_aborting_the_whole_import(logged_in_user):
    csv_text = (
        "Order,Date,Status,Coupons Used,Total\n"
        "2001,not-a-date,Processing,save10,10.00\n"
        "2002,03/08/2026 11:58,Processing,save10,10.00\n"
    )

    result = import_orders_csv(_csv_media(csv_text))

    assert result["created"] == 1
    assert len(result["errors"]) == 1
    assert result["errors"][0]["row"] == 2
    assert "not-a-date" in result["errors"][0]["reason"]
    assert app_tables.orders.get(order_number="2002") is not None
    assert app_tables.orders.get(order_number="2001") is None
