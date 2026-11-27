from datetime import datetime, timedelta, timezone
import pytest


@pytest.mark.asyncio
async def test_create_and_publish_event(client, seeded_data):
    now = datetime.now(timezone.utc)
    create_res = await client.post(
        "/api/v1/events",
        headers=seeded_data["org_headers"],
        json={
            "venue_id": str(seeded_data["venue"].id),
            "title": "Rock Festival 2026",
            "description": "An awesome rock festival with multiple bands.",
            "category": "Music",
            "start_datetime": (now + timedelta(days=20)).isoformat(),
            "end_datetime": (now + timedelta(days=20, hours=4)).isoformat(),
            "ticket_categories": [
                {
                    "name": "Standard",
                    "seat_type": "standard",
                    "price": "60.00",
                    "currency": "USD",
                    "quantity": 100,
                    "sale_start": now.isoformat(),
                    "sale_end": (now + timedelta(days=20)).isoformat(),
                }
            ],
        },
    )
    assert create_res.status_code == 201
    event_id = create_res.json()["data"]["id"]
    assert create_res.json()["data"]["status"] == "draft"

    pub_res = await client.post(f"/api/v1/events/{event_id}/publish", headers=seeded_data["org_headers"])
    assert pub_res.status_code == 200
    assert pub_res.json()["data"]["status"] == "published"


@pytest.mark.asyncio
async def test_seat_availability(client, seeded_data):
    event_id = seeded_data["event"].id
    res = await client.get(f"/api/v1/events/{event_id}/seats")
    assert res.status_code == 200
    seats = res.json()["data"]
    assert len(seats) == 4
    assert all(s["status"] == "available" for s in seats)
