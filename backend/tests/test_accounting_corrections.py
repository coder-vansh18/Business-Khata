from datetime import date
from decimal import Decimal


def _reg(client, email, cash="10000.00", bank="20000.00"):
    r = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Test Owner",
            "password": "Password123!",
            "business_name": "Test Khata Biz",
            "opening_cash": cash,
            "opening_bank": bank,
        },
    )
    assert r.status_code == 200
    d = r.json()
    return {"Authorization": f"Bearer {d['access_token']}", "X-Business-Id": d["active_business_id"]}


def test_sales_return_settlement_scenarios_a_b_c(client):
    today = date.today().isoformat()

    # Scenario A & B: Credit sale 10,000, UPI payment 4,000 (6,000 outstanding), return 2,000
    h = _reg(client, "ret_ab@khata.in")
    cust = client.post("/api/v1/contacts", headers=h, json={"name": "Cust AB", "roles": ["customer"]}).json()
    supp = client.post("/api/v1/contacts", headers=h, json={"name": "Supp AB", "roles": ["supplier"]}).json()

    client.post(
        "/api/v1/transactions/purchases",
        headers=h,
        json={
            "transaction_date": today,
            "contact_id": supp["id"],
            "items": [{"item_name": "Beads", "unit": "Packets", "quantity": "100", "rate": "60"}],
            "paid_amount": "0",
        },
    )
    sale = client.post(
        "/api/v1/transactions/sales",
        headers=h,
        json={
            "transaction_date": today,
            "contact_id": cust["id"],
            "items": [{"item_name": "Beads", "unit": "Packets", "quantity": "100", "rate": "100"}],
            "paid_amount": "0",
        },
    ).json()
    client.post(
        "/api/v1/transactions/payments/received",
        headers=h,
        json={
            "payment_date": today,
            "contact_id": cust["id"],
            "amount": "4000",
            "payment_method": "upi",
            "linked_invoice_id": sale["id"],
        },
    )

    # Scenario B: Attempting cash/bank refund while 6,000 is still owed must fail (400)
    bad_refund = client.post(
        "/api/v1/transactions/returns",
        headers=h,
        json={
            "return_date": today,
            "original_transaction_id": sale["id"],
            "items": [{"original_transaction_item_id": sale["items"][0]["id"], "returned_quantity": "20"}],
            "settlement_type": "cash_refund",
        },
    )
    assert bad_refund.status_code == 400

    # Scenario A: Adjust against outstanding receivable
    adj_ret = client.post(
        "/api/v1/transactions/returns",
        headers=h,
        json={
            "return_date": today,
            "original_transaction_id": sale["id"],
            "items": [{"original_transaction_item_id": sale["items"][0]["id"], "returned_quantity": "20"}],
            "settlement_type": "adjust_balance",
        },
    )
    assert adj_ret.status_code == 200
    dash = client.get("/api/v1/dashboard", headers=h).json()
    assert Decimal(dash["total_sales_month"]) == Decimal("8000.00")
    assert Decimal(dash["customer_receivables"]) == Decimal("4000.00")
    assert Decimal(dash["cash_balance"]) == Decimal("10000.00")
    assert Decimal(dash["bank_balance"]) == Decimal("24000.00")

    # Scenario C: Customer paid entire 10,000, returns 2,000 with cash refund
    h_c = _reg(client, "ret_c@khata.in")
    cust_c = client.post("/api/v1/contacts", headers=h_c, json={"name": "Cust C", "roles": ["customer"]}).json()
    sale_c = client.post(
        "/api/v1/transactions/sales",
        headers=h_c,
        json={
            "transaction_date": today,
            "contact_id": cust_c["id"],
            "items": [{"item_name": "Bangles", "unit": "Sets", "quantity": "100", "rate": "100"}],
            "paid_amount": "10000",
            "payment_method": "upi",
        },
    ).json()
    ret_c = client.post(
        "/api/v1/transactions/returns",
        headers=h_c,
        json={
            "return_date": today,
            "original_transaction_id": sale_c["id"],
            "items": [{"original_transaction_item_id": sale_c["items"][0]["id"], "returned_quantity": "20"}],
            "settlement_type": "cash_refund",
        },
    )
    assert ret_c.status_code == 200
    dash_c = client.get("/api/v1/dashboard", headers=h_c).json()
    ledger_c = client.get(f"/api/v1/contacts/{cust_c['id']}/ledger", headers=h_c).json()
    assert Decimal(dash_c["total_sales_month"]) == Decimal("8000.00")
    assert Decimal(dash_c["cash_balance"]) == Decimal("8000.00")
    assert Decimal(dash_c["customer_receivables"]) == Decimal("0.00")
    assert Decimal(ledger_c["closing_balance"]) == Decimal("0.00")


def test_incomplete_fifo_cost_reconciliation_and_profit_reporting(client):
    h = _reg(client, "reconcile@khata.in")
    today = date.today().isoformat()

    cust = client.post("/api/v1/contacts", headers=h, json={"name": "Buyer", "roles": ["customer"]}).json()
    supp = client.post("/api/v1/contacts", headers=h, json={"name": "Seller", "roles": ["supplier"]}).json()

    # 1. Sale of 50 packets without purchase lot
    sale = client.post(
        "/api/v1/transactions/sales",
        headers=h,
        json={
            "transaction_date": today,
            "contact_id": cust["id"],
            "items": [{"item_name": "Stone Beads", "unit": "Packets", "quantity": "50", "rate": "35"}],
            "paid_amount": "0",
        },
    ).json()
    assert sale["has_incomplete_cost"] is True
    assert sale["cost_status"] == "incomplete"

    # Dashboard & Reports must NOT present this as verified gross profit
    dash = client.get("/api/v1/dashboard", headers=h).json()
    assert Decimal(dash["verified_gross_profit"]) == Decimal("0.00")
    assert Decimal(dash["provisional_gross_profit"]) == Decimal("1750.00")
    assert Decimal(dash["incomplete_cost_sales"]) == Decimal("1750.00")
    assert dash["incomplete_cost_count"] == 1

    # 2. Enter purchase invoice afterwards (50 @ 20)
    client.post(
        "/api/v1/transactions/purchases",
        headers=h,
        json={
            "transaction_date": today,
            "contact_id": supp["id"],
            "items": [{"item_name": "Stone Beads", "unit": "Packets", "quantity": "50", "rate": "20"}],
            "paid_amount": "0",
        },
    )

    # 3. Reconcile cost
    rec = client.post(f"/api/v1/transactions/{sale['id']}/reconcile-cost", headers=h)
    assert rec.status_code == 200
    rec_data = rec.json()
    assert rec_data["has_incomplete_cost"] is False
    assert rec_data["cost_status"] == "reconciled"
    assert Decimal(rec_data["total_cogs"]) == Decimal("1000.00")
    assert Decimal(rec_data["gross_profit"]) == Decimal("750.00")

    # 4. Duplicate reconciliation must fail
    rec2 = client.post(f"/api/v1/transactions/{sale['id']}/reconcile-cost", headers=h)
    assert rec2.status_code == 400

    # 5. Dashboard & Reports now show verified GP = 750.00 and provisional = 0.00
    dash2 = client.get("/api/v1/dashboard", headers=h).json()
    assert Decimal(dash2["verified_gross_profit"]) == Decimal("750.00")
    assert Decimal(dash2["provisional_gross_profit"]) == Decimal("0.00")
    assert dash2["incomplete_cost_count"] == 0

    logs = client.get("/api/v1/audit-logs", headers=h).json()
    assert any(l["action"] == "reconcile_cost" for l in logs)


def test_supplier_return_reconciliation(client):
    h = _reg(client, "supp_ret@khata.in")
    today = date.today().isoformat()
    supp = client.post("/api/v1/contacts", headers=h, json={"name": "Jaipur Supplier", "roles": ["supplier"]}).json()

    pur = client.post(
        "/api/v1/transactions/purchases",
        headers=h,
        json={
            "transaction_date": today,
            "contact_id": supp["id"],
            "items": [{"item_name": "Crystal", "unit": "Packets", "quantity": "100", "rate": "100"}],
            "paid_amount": "0",
        },
    ).json()
    client.post(
        "/api/v1/transactions/payments/made",
        headers=h,
        json={
            "payment_date": today,
            "contact_id": supp["id"],
            "amount": "4000",
            "payment_method": "cash",
            "linked_invoice_id": pur["id"],
        },
    )
    client.post(
        "/api/v1/transactions/returns",
        headers=h,
        json={
            "return_date": today,
            "original_transaction_id": pur["id"],
            "items": [{"original_transaction_item_id": pur["items"][0]["id"], "returned_quantity": "20"}],
            "settlement_type": "adjust_balance",
        },
    )
    dash = client.get("/api/v1/dashboard", headers=h).json()
    ledger = client.get(f"/api/v1/contacts/{supp['id']}/ledger", headers=h).json()
    assert Decimal(dash["supplier_payables"]) == Decimal("4000.00")
    assert Decimal(ledger["closing_balance"]) == Decimal("-4000.00")


def test_cash_refund_and_insufficient_cash_validation(client):
    today = date.today().isoformat()

    # 1. Business with only ₹500 cash and ₹10,000 bank
    h = _reg(client, "cash_val@khata.in", cash="500.00", bank="10000.00")
    cust = client.post("/api/v1/contacts", headers=h, json={"name": "Cash Refund Cust", "roles": ["customer"]}).json()

    # Fully paid ₹10,000 invoice via UPI
    sale = client.post(
        "/api/v1/transactions/sales",
        headers=h,
        json={
            "transaction_date": today,
            "contact_id": cust["id"],
            "items": [{"item_name": "Gold Necklace", "unit": "Pieces", "quantity": "10", "rate": "1000"}],
            "paid_amount": "10000",
            "payment_method": "upi",
        },
    ).json()

    # Attempt ₹2,000 cash refund when only ₹500 cash is available -> MUST FAIL (400)
    bad_cash_refund = client.post(
        "/api/v1/transactions/returns",
        headers=h,
        json={
            "return_date": today,
            "original_transaction_id": sale["id"],
            "items": [{"original_transaction_item_id": sale["items"][0]["id"], "returned_quantity": "2"}],
            "settlement_type": "cash_refund",
        },
    )
    assert bad_cash_refund.status_code == 400
    assert "Insufficient cash" in bad_cash_refund.json()["detail"]

    # Bank/UPI refund of ₹2,000 succeeds cleanly (Bank: 10000 + 10000 - 2000 = 18000, Customer balance = 0)
    bank_refund = client.post(
        "/api/v1/transactions/returns",
        headers=h,
        json={
            "return_date": today,
            "original_transaction_id": sale["id"],
            "items": [{"original_transaction_item_id": sale["items"][0]["id"], "returned_quantity": "2"}],
            "settlement_type": "bank_refund",
        },
    )
    assert bank_refund.status_code == 200
    dash = client.get("/api/v1/dashboard", headers=h).json()
    assert Decimal(dash["cash_balance"]) == Decimal("500.00")
    assert Decimal(dash["bank_balance"]) == Decimal("18000.00")
    assert Decimal(dash["customer_receivables"]) == Decimal("0.00")
