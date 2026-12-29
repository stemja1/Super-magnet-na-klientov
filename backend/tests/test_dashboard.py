from app.db.session import SessionLocal
from app.models.lead import Lead


def test_overview_all_pages(client, auth_headers):
    url = "/api/leads/overview"
    assert client.get(url).status_code in (401, 403)
    before = client.get(url, headers=auth_headers).json()
    with SessionLocal() as db:
        db.add_all([Lead(company_name=f"Demo {i}", score=i if i < 51 else None,
                         enriched=int(i == 1)) for i in range(52)])
        db.commit()
    response = client.get(url, headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == before["total"] + 52
    assert data["scored"] == before["scored"] + 51
    assert data["enriched"] == before["enriched"] + 1
    assert data["score_sum"] == before["score_sum"] + 1275
