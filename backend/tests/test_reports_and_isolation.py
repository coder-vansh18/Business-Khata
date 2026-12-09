from datetime import date
from decimal import Decimal


def _register(client, email, biz_name, opening_cash="1000.00"):
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Owner",
            "password": "password123",
            "business_name": biz_name,
            "opening_cash": opening_cash,
        },
    )
    assert res.status_code == 200
    d = res.json()
    return {"Authorization": f"Bearer {d['access_token']}", "X-Business-Id": d["active_business_id"]}, d


def test_business_isolation(client):
    h1, _ = _register(client, "biz1@khata.in", "Biz One")
    h2, d2 = _register(client, "biz2@khata.in", "Biz Two")

    c1 = client.post("/api/v1/contacts", headers=h1, json={"name": "Secret Party", "roles": ["customer"]}).json()
    # User 2 cannot see User 1's contact
    list2 = client.get("/api/v1/contacts", headers=h2).json()
    assert len(list2) == 0

    # User 2 trying to pass User 1's X-Business-Id gets 403
    bad_headers = {"Authorization": h2["Authorization"], "X-Business-Id": h1["X-Business-Id"]}
    res = client.get("/api/v1/contacts", headers=bad_headers)
    assert res.status_code == 403


def test_incomplete_cost_flag_and_reports_export(client):
    h, _ = _register(client, "rep@khata.in", "Report Jewels")
    today = date.today().isoformat()

    # Sale without any prior purchase lot -> has_incomplete_cost must be True
    sale = client.post(
        "/api/v1/transactions/sales",
        headers=h,
        json={
            "transaction_date": today,
            "items": [{"item_name": "Unstocked Bead", "unit": "Packets", "quantity": "5", "rate": "100"}],
            "paid_amount": "500",
            "payment_method": "cash",
        },
    ).json()
    assert sale["has_incomplete_cost"] is True
    assert Decimal(sale["total_cogs"]) == Decimal("0.00")

    # Reports JSON, PDF, and Excel
    rep = client.get("/api/v1/reports?preset=this_month", headers=h)
    assert rep.status_code == 200
    assert Decimal(rep.json()["summary"]["net_sales"]) == Decimal("500.00")

    pdf = client.get("/api/v1/reports/export/pdf?preset=this_month", headers=h)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"

    xlsx = client.get("/api/v1/reports/export/excel?preset=this_month", headers=h)
    assert xlsx.status_code == 200
    assert "spreadsheetml" in xlsx.headers["content-type"]


def test_offline_sync_batch_idempotency(client):
    h, _ = _register(client, "sync@khata.in", "Sync Traders")
    today = date.today().isoformat()

    batch = {
        "operations": [
            {
                "idempotency_key": "sync-exp-001",
                "operation_type": "expense",
                "payload": {
                    "expense_date": today,
                    "category": "Packaging",
                    "amount": "250.00",
                    "payment_method": "cash",
                },
            }
        ]
    }
    r1 = client.post("/api/v1/sync/batch", headers=h, json=batch).json()
    r2 = client.post("/api/v1/sync/batch", headers=h, json=batch).json()
    assert r1["results"][0]["status"] == "synced"
    assert r2["results"][0]["duplicate"] is True
    assert r1["results"][0]["resource_id"] == r2["results"][0]["resource_id"]
