from app.db.session import SessionLocal
from app.models.lead import Lead


def test_pipeline(client, auth_headers):
    url = "/api/leads/pipeline"
    assert client.get(url).status_code in (401, 403)
    with SessionLocal() as db:
        db.add_all([Lead(company_name=f"Demo {i}") for i in range(55)])
        db.commit()
    client.headers.update(auth_headers)
    rows = client.get(url).json()
    assert len(rows) >= 55
    card = rows[0]
    assert card["stage"] == "new" and card["revision"] == 0
    path = url + "/" + str(card["id"])
    payload = {"stage": "won", "revision": 0}
    assert client.put(path, json=dict(payload, stage="bad")).status_code == 422
    assert client.put(path, json=payload).status_code == 200
    assert client.put(path, json=dict(payload, stage="lost")).status_code == 409
    updated = client.get(url).json()
    assert len(updated) == len(rows)
    assert updated[0] == dict(card, stage="won", revision=1)
    assert client.put(path, json={"stage": "lost", "revision": 1}).status_code == 200
    assert client.get(url).json()[0]["stage"] == "lost"
    assert client.put(url + "/99999999", json=payload).status_code == 404
