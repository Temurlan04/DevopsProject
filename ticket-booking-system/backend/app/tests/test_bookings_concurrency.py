import asyncio
import pytest


@pytest.mark.asyncio
async def test_concurrent_seat_booking_prevents_double_booking(client, seeded_data):
    event_id = str(seeded_data["event"].id)
    seat_id = str(seeded_data["seats"][0].id)

    payload = {"event_id": event_id, "seats": [{"seat_id": seat_id}]}

    r1, r2 = await asyncio.gather(
        client.post("/api/v1/bookings", json=payload, headers=seeded_data["cust_headers"]),
        client.post("/api/v1/bookings", json=payload, headers=seeded_data["cust2_headers"]),
    )
    statuses = sorted([r1.status_code, r2.status_code])
    assert statuses == [201, 409]


@pytest.mark.asyncio
async def test_booking_expiration_releases_seat(client, seeded_data):
    event_id = str(seeded_data["event"].id)
    seat_id = str(seeded_data["seats"][1].id)

    create_res = await client.post(
        "/api/v1/bookings",
        json={"event_id": event_id, "seats": [{"seat_id": seat_id}]},
        headers=seeded_data["cust_headers"],
    )
    assert create_res.status_code == 201
    booking_id = create_res.json()["data"]["id"]

    exp_res = await client.post(f"/api/v1/bookings/{booking_id}/expire", headers=seeded_data["cust_headers"])
    assert exp_res.status_code == 200
    assert exp_res.json()["data"]["status"] == "expired"

    # Seat is available again for another customer
    rebook = await client.post(
        "/api/v1/bookings",
        json={"event_id": event_id, "seats": [{"seat_id": seat_id}]},
        headers=seeded_data["cust2_headers"],
    )
    assert rebook.status_code == 201
