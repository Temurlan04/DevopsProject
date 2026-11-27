import pytest


@pytest.mark.asyncio
async def test_full_payment_webhook_idempotency_ticket_validation_and_refund(client, seeded_data):
    event_id = str(seeded_data["event"].id)
    seat_id = str(seeded_data["seats"][2].id)

    # 1. Book seat
    bk = await client.post(
        "/api/v1/bookings",
        json={"event_id": event_id, "seats": [{"seat_id": seat_id}]},
        headers=seeded_data["cust_headers"],
    )
    assert bk.status_code == 201
    booking_id = bk.json()["data"]["id"]

    # 2. Create payment
    pay = await client.post(
        "/api/v1/payments",
        json={"booking_id": booking_id},
        headers=seeded_data["cust_headers"],
    )
    assert pay.status_code == 201
    payment_id = pay.json()["data"]["id"]
    tx_id = pay.json()["data"]["transaction_id"]

    # 3. Webhook success + idempotency check
    wh_payload = {"event_id": "evt_unique_1", "provider": "mock", "transaction_id": tx_id, "status": "successful"}
    wh1 = await client.post("/api/v1/payments/webhook", json=wh_payload)
    assert wh1.status_code == 200
    assert wh1.json()["data"]["idempotent_replay"] is False

    wh2 = await client.post("/api/v1/payments/webhook", json=wh_payload)
    assert wh2.status_code == 200
    assert wh2.json()["data"]["idempotent_replay"] is True

    # 4. Ticket generated + PDF download
    tickets_res = await client.get("/api/v1/tickets", headers=seeded_data["cust_headers"])
    assert tickets_res.status_code == 200
    tickets = tickets_res.json()["data"]
    assert len(tickets) == 1
    ticket = tickets[0]

    pdf_res = await client.get(f"/api/v1/tickets/{ticket['id']}/download", headers=seeded_data["cust_headers"])
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"

    # 5. Validate & use ticket, then verify duplicate scan rejected
    val1 = await client.post(
        "/api/v1/tickets/validate",
        json={"code": ticket["qr_code"], "event_id": event_id, "mark_as_used": True},
        headers=seeded_data["org_headers"],
    )
    assert val1.status_code == 200
    assert val1.json()["data"]["valid"] is True

    val2 = await client.post(
        "/api/v1/tickets/validate",
        json={"code": ticket["qr_code"], "event_id": event_id, "mark_as_used": True},
        headers=seeded_data["org_headers"],
    )
    assert val2.status_code == 200
    assert val2.json()["data"]["valid"] is False

    # 6. Refund payment
    ref = await client.post(f"/api/v1/payments/{payment_id}/refund", headers=seeded_data["admin_headers"])
    assert ref.status_code == 200
    assert ref.json()["data"]["status"] == "refunded"


@pytest.mark.asyncio
async def test_failed_payment_releases_seats(client, seeded_data):
    event_id = str(seeded_data["event"].id)
    seat_id = str(seeded_data["seats"][3].id)

    bk = await client.post("/api/v1/bookings", json={"event_id": event_id, "seats": [{"seat_id": seat_id}]}, headers=seeded_data["cust_headers"])
    booking_id = bk.json()["data"]["id"]
    pay = await client.post("/api/v1/payments", json={"booking_id": booking_id}, headers=seeded_data["cust_headers"])
    tx_id = pay.json()["data"]["transaction_id"]

    wh = await client.post("/api/v1/payments/webhook", json={"event_id": "evt_fail_1", "provider": "mock", "transaction_id": tx_id, "status": "failed"})
    assert wh.status_code == 200

    bk_after = await client.get(f"/api/v1/bookings/{booking_id}", headers=seeded_data["cust_headers"])
    assert bk_after.json()["data"]["status"] == "expired"
