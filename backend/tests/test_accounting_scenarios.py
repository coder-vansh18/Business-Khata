from datetime import date
from decimal import Decimal


def _register_and_auth(client, email="owner@khata.in", opening_cash="1000.00", opening_bank="5000.00"):
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Ramesh Jewellers",
            "password": "securepassword123",
            "preferred_language": "en",
            "business_name": "Ramesh Stones & Beads",
            "opening_cash": opening_cash,
            "opening_bank": opening_bank,
        },
    )
    assert res.status_code == 200, res.text
    data = res.json()
    headers = {
        "Authorization": f"Bearer {data['access_token']}",
        "X-Business-Id": data["active_business_id"],
    }
    return headers, data


def test_scenarios_a_to_d_credit_and_payments(client):
    """
    Tests Scenario A (Credit Sale ₹10,000),
    Scenario B (Partial Collection ₹4,000 via UPI),
    Scenario C (Credit Purchase ₹5,000),
    Scenario D (Supplier Payment ₹2,000 in Cash).
    """
    headers, _ = _register_and_auth(client, opening_cash="10000.00", opening_bank="20000.00")
    today = date.today().isoformat()

    cust = client.post(
        "/api/v1/contacts",
        headers=headers,
        json={"name": "Asha Dealers", "roles": ["customer"], "phone": "9876543210"},
    ).json()
    supp = client.post(
        "/api/v1/contacts",
        headers=headers,
        json={"name": "Jaipur Stone House", "roles": ["supplier"], "phone": "9123456789"},
    ).json()

    # Scenario A: Credit Sale ₹10,000
    sale_res = client.post(
        "/api/v1/transactions/sales",
        headers=headers,
        json={
            "transaction_date": today,
            "contact_id": cust["id"],
            "items": [{"item_name": "Artificial Necklace", "unit": "Pieces", "quantity": "10", "rate": "1000"}],
            "paid_amount": "0",
            "payment_method": "credit",
        },
    )
    assert sale_res.status_code == 200
    dash = client.get("/api/v1/dashboard", headers=headers).json()
    assert Decimal(dash["total_sales_month"]) == Decimal("10000.00")
    assert Decimal(dash["customer_receivables"]) == Decimal("10000.00")
    assert Decimal(dash["cash_balance"]) == Decimal("10000.00")
    assert Decimal(dash["bank_balance"]) == Decimal("20000.00")

    # Scenario B: Partial Collection ₹4,000 via UPI
    pay_in = client.post(
        "/api/v1/transactions/payments/received",
        headers=headers,
        json={
            "payment_date": today,
            "contact_id": cust["id"],
            "amount": "4000",
            "payment_method": "upi",
            "linked_invoice_id": sale_res.json()["id"],
        },
    )
    assert pay_in.status_code == 200
    dash = client.get("/api/v1/dashboard", headers=headers).json()
    assert Decimal(dash["customer_receivables"]) == Decimal("6000.00")
    assert Decimal(dash["bank_balance"]) == Decimal("24000.00")
    assert Decimal(dash["total_sales_month"]) == Decimal("10000.00")

    # Scenario C: Credit Purchase ₹5,000
    pur_res = client.post(
        "/api/v1/transactions/purchases",
        headers=headers,
        json={
            "transaction_date": today,
            "contact_id": supp["id"],
            "items": [{"item_name": "Semi-Precious Beads", "unit": "Packets", "quantity": "50", "rate": "100"}],
            "paid_amount": "0",
            "payment_method": "credit",
        },
    )
    assert pur_res.status_code == 200
    dash = client.get("/api/v1/dashboard", headers=headers).json()
    assert Decimal(dash["total_purchases_month"]) == Decimal("5000.00")
    assert Decimal(dash["supplier_payables"]) == Decimal("5000.00")
    assert Decimal(dash["cash_balance"]) == Decimal("10000.00")
    assert Decimal(dash["bank_balance"]) == Decimal("24000.00")

    # Scenario D: Supplier Payment ₹2,000 in Cash
    pay_out = client.post(
        "/api/v1/transactions/payments/made",
        headers=headers,
        json={
            "payment_date": today,
            "contact_id": supp["id"],
            "amount": "2000",
            "payment_method": "cash",
            "linked_invoice_id": pur_res.json()["id"],
        },
    )
    assert pay_out.status_code == 200
    dash = client.get("/api/v1/dashboard", headers=headers).json()
    assert Decimal(dash["supplier_payables"]) == Decimal("3000.00")
    assert Decimal(dash["cash_balance"]) == Decimal("8000.00")
    assert Decimal(dash["total_purchases_month"]) == Decimal("5000.00")


def test_scenarios_e_and_f_profit_and_sales_return(client):
    """
    Scenario E: Purchase 100 units @ ₹20, Sell 50 units @ ₹35 -> Sales ₹1,750, COGS ₹1,000, Gross Profit ₹750.
    Scenario F: Sales Return of 10 units -> Net Sales ₹1,400, Reversed Cost ₹200, Gross Profit ₹600.
    """
    headers, _ = _register_and_auth(client, email="profit@khata.in")
    today = date.today().isoformat()

    cust = client.post("/api/v1/contacts", headers=headers, json={"name": "Meera Gems", "roles": ["customer"]}).json()
    supp = client.post("/api/v1/contacts", headers=headers, json={"name": "Surat Beads", "roles": ["supplier"]}).json()

    client.post(
        "/api/v1/transactions/purchases",
        headers=headers,
        json={
            "transaction_date": today,
            "contact_id": supp["id"],
            "items": [{"item_name": "Stone Beads", "unit": "Packets", "quantity": "100", "rate": "20"}],
            "paid_amount": "0",
        },
    )

    sale = client.post(
        "/api/v1/transactions/sales",
        headers=headers,
        json={
            "transaction_date": today,
            "contact_id": cust["id"],
            "items": [{"item_name": "Stone Beads", "unit": "Packets", "quantity": "50", "rate": "35"}],
            "paid_amount": "0",
        },
    ).json()

    assert Decimal(sale["total_amount"]) == Decimal("1750.00")
    assert Decimal(sale["total_cogs"]) == Decimal("1000.00")
    assert Decimal(sale["gross_profit"]) == Decimal("750.00")
    assert sale["has_incomplete_cost"] is False

    # Scenario F: Customer returns 10 units
    ret = client.post(
        "/api/v1/transactions/returns",
        headers=headers,
        json={
            "return_date": today,
            "original_transaction_id": sale["id"],
            "items": [{"original_transaction_item_id": sale["items"][0]["id"], "returned_quantity": "10"}],
            "settlement_type": "adjust_balance",
            "reason": "Shade mismatch",
        },
    )
    assert ret.status_code == 200
    ret_data = ret.json()
    assert Decimal(ret_data["total_amount"]) == Decimal("350.00")
    assert Decimal(ret_data["total_cogs"]) == Decimal("200.00")

    dash = client.get("/api/v1/dashboard", headers=headers).json()
    assert Decimal(dash["total_sales_month"]) == Decimal("1400.00")
    assert Decimal(dash["gross_profit_month"]) == Decimal("600.00")
    assert Decimal(dash["customer_receivables"]) == Decimal("1400.00")


def test_scenario_g_multiple_purchase_lots_fifo(client):
    """
    Scenario G: Purchase 100 units @ ₹20 and 50 units @ ₹24.
    Sell 80 units @ ₹35 -> Wait: 100 units @ 20 covers 80 units?
    Wait: in the prompt's example, 60 from Purchase 1 + 20 from Purchase 2 if 40 were already sold,
    OR if we sell 120 units (100 @ 20 + 20 @ 24) = 2000 + 480 = 2480!
    Let's test both: first sell 40 @ 35 (from Lot 1), then sell 80 @ 35 (60 from Lot 1 @ 20 + 20 from Lot 2 @ 24 = 1680)!
    """
    headers, _ = _register_and_auth(client, email="fifo@khata.in")
    today = date.today().isoformat()

    supp = client.post("/api/v1/contacts", headers=headers, json={"name": "Lot Supplier", "roles": ["supplier"]}).json()
    cust = client.post("/api/v1/contacts", headers=headers, json={"name": "Lot Customer", "roles": ["customer"]}).json()

    # Lot 1: 100 @ 20
    client.post(
        "/api/v1/transactions/purchases",
        headers=headers,
        json={
            "transaction_date": "2026-12-01",
            "contact_id": supp["id"],
            "items": [{"item_name": "Crystal Beads", "unit": "Packets", "quantity": "100", "rate": "20"}],
            "paid_amount": "0",
        },
    )
    # Lot 2: 50 @ 24
    client.post(
        "/api/v1/transactions/purchases",
        headers=headers,
        json={
            "transaction_date": "2026-12-02",
            "contact_id": supp["id"],
            "items": [{"item_name": "Crystal Beads", "unit": "Packets", "quantity": "50", "rate": "24"}],
            "paid_amount": "0",
        },
    )

    # First sell 40 from Lot 1 (leaves 60 in Lot 1)
    s1 = client.post(
        "/api/v1/transactions/sales",
        headers=headers,
        json={
            "transaction_date": today,
            "contact_id": cust["id"],
            "items": [{"item_name": "Crystal Beads", "unit": "Packets", "quantity": "40", "rate": "35"}],
            "paid_amount": "0",
        },
    ).json()
    assert Decimal(s1["total_cogs"]) == Decimal("800.00")

    # Now sell 80: 60 from Lot 1 (₹1,200) + 20 from Lot 2 (₹480) = ₹1,680 COGS, ₹1,120 Gross Profit
    s2 = client.post(
        "/api/v1/transactions/sales",
        headers=headers,
        json={
            "transaction_date": today,
            "contact_id": cust["id"],
            "items": [{"item_name": "Crystal Beads", "unit": "Packets", "quantity": "80", "rate": "35"}],
            "paid_amount": "0",
        },
    ).json()
    assert Decimal(s2["total_amount"]) == Decimal("2800.00")
    assert Decimal(s2["total_cogs"]) == Decimal("1680.00")
    assert Decimal(s2["gross_profit"]) == Decimal("1120.00")


def test_idempotency_opening_balance_ledger_and_reversal(client):
    headers, _ = _register_and_auth(client, email="audit@khata.in", opening_cash="5000.00", opening_bank="10000.00")
    today = date.today().isoformat()

    cust = client.post(
        "/api/v1/contacts",
        headers=headers,
        json={"name": "Old Customer", "roles": ["customer"], "opening_receivable": "2500.00"},
    ).json()
    assert Decimal(cust["current_receivable"]) == Decimal("2500.00")

    # Idempotency check
    payload = {
        "transaction_date": today,
        "contact_id": cust["id"],
        "items": [{"item_name": "Gold Plated Bangle", "unit": "Sets", "quantity": "2", "rate": "500"}],
        "paid_amount": "300",
        "payment_method": "cash",
        "idempotency_key": "offline-key-123",
    }
    r1 = client.post("/api/v1/transactions/sales", headers=headers, json=payload)
    r2 = client.post("/api/v1/transactions/sales", headers=headers, json=payload)
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["id"] == r2.json()["id"]

    # Ledger check: 2500 opening + 1000 sale - 300 paid = 3200 closing
    ledger = client.get(f"/api/v1/contacts/{cust['id']}/ledger", headers=headers).json()
    assert Decimal(ledger["closing_balance"]) == Decimal("3200.00")

    # Daily khata check
    khata = client.get(f"/api/v1/daily-khata?target_date={today}", headers=headers).json()
    assert Decimal(khata["opening_cash"]) == Decimal("5000.00")
    assert Decimal(khata["cash_in"]) == Decimal("300.00")
    assert Decimal(khata["closing_cash"]) == Decimal("5300.00")

    # Cannot delete posted transaction
    del_res = client.delete(f"/api/v1/transactions/{r1.json()['id']}", headers=headers)
    assert del_res.status_code == 405

    # Reversal restores balances
    rev_res = client.post(
        f"/api/v1/transactions/{r1.json()['id']}/reverse",
        headers=headers,
        json={"reason": "Entered wrong party"},
    )
    assert rev_res.status_code == 200
    assert rev_res.json()["status"] == "reversed"

    khata_after = client.get(f"/api/v1/daily-khata?target_date={today}", headers=headers).json()
    assert Decimal(khata_after["closing_cash"]) == Decimal("5000.00")
