import pytest
from app.api import companies
from app.services.enrichment.orsr import CompanyProfile

URL = "/api/companies"


def test_replay_history_filters_and_score(client, auth_headers):
    assert client.get(URL).status_code in (401, 403)
    client.headers.update(auth_headers)
    key = "00456789"
    for contact in ["A", "B"]:
        client.post("/api/leads", json={"company_name": "A", "ico": "00 456 789",
                                         "contact_name": contact}).raise_for_status()
    item = {"ico": key, "name": "Beta", "email": "info@example.org", "sector": "IT",
            "company_size": "10", "city": "Nitra", "notes": "Pošlite cenovú ponuku"}
    assert client.post(URL, json=item).json()["status"] == "created"
    assert client.post(URL, json=dict(item, ico="00 456 789")).json()["status"] == "unchanged"
    detail = URL + "/" + key
    score = client.post(detail + "/score").json()
    assert score["mode"] == "heuristic" and score["score"] >= 70
    params = dict(q="bet", city="Nitra", sector="IT", company_size="10",
                  source="manual", contact=True, min_score=70)
    assert len(client.get(URL, params=params).json()) == 1
    for field in ("city", "sector", "company_size", "source", "q"):
        assert not client.get(URL, params={**params, field: "other"}).json()
    assert client.post(URL + "?source=zrsr", json={"ico": key, "name": "A"}).json()["status"] == "updated"
    response = client.get(detail).json()
    assert len(response["contacts"]) == 2 and len(response["history"]) == 3
    assert response["company"]["email"] == item["email"]
    assert response["company"]["score"] is None
    assert response["history"][0]["changes"]["name"] == ["Beta", "A"]
    assert client.get(URL + "/123").status_code == 422
    assert client.get(URL + "/87650000").status_code == 404


def test_atomic_bulk(client, auth_headers):
    client.headers.update(auth_headers)

    def upload(text, query=""):
        return client.post(URL + "/import" + query, files={"file": ("d.csv", text)})

    data = "\ufeffIČO;Názov;Mesto;Telefón\n00011122;Alfa;Nitra;+421123\n"
    assert upload(data + "abc;Z;;\n").status_code == 422
    assert client.get(URL + "/00011122").status_code == 404
    assert upload(data, "?source=finstat").status_code == 422
    assert upload(data, "?source=finstat&licensed=true").json()["created"] == 1
    assert upload(data).json()["unchanged"] == 1
    assert upload("ico,name,city\n00011122,Alfa,Poprad").json()["updated"] == 1
    result = client.get(URL + "/00011122").json()
    assert result["company"]["phone"] == "+421123"
    assert result["history"][-1]["source"] == "finstat"
    for malformed in [b"\xff", "ico,name,name", "ico,name\n01234567,A,extra", "name"]:
        assert upload(malformed).status_code == 422
    assert upload(b"a" * (5 * 1024**2 + 1)).status_code == 413


@pytest.mark.parametrize("source", ["orsr", "ruz", "rpo"])
def test_refresh(client, auth_headers, monkeypatch, source):
    client.headers.update(auth_headers)
    key = {"orsr": "00555111", "ruz": "00555112", "rpo": "00555113"}[source]
    url = f"{URL}/{key}/refresh?source={source}"
    if source == "orsr":
        assert client.post(url).status_code == 503
        monkeypatch.setattr(companies.orsr, "mock", False)
        monkeypatch.setattr(companies.orsr, "get_by_ico",
                            lambda i: CompanyProfile("Demo", i, status="Načítané z ORSR"))
    else:
        func = "lookup_company" if source == "ruz" else "lookup_rpo"
        monkeypatch.setattr(companies, func, lambda i: {"ico": "wrong"})
        assert client.post(url).status_code == 502
        monkeypatch.setattr(companies, func, lambda i: {
            "ico": i, "company_name": "Demo", "source": "https://example.org"})
    assert client.post(url).json()["status"] == "created"
    assert client.get(URL + "/" + key).json()["history"][0]["source"] == source


def test_conflicting_duplicates_rollback(client, auth_headers):
    content = b"ico,name\n01234999,A\n01 234 999,B\n"
    r = client.post(URL + "/import", headers=auth_headers, files={"file": ("d.csv", content)})
    assert r.status_code == 422
    assert client.get(URL + "/01234999", headers=auth_headers).status_code == 404
