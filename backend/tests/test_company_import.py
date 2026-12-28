import httpx
import pytest

from app.services.enrichment import ruz


def test_company_merge(client, auth_headers):
    def upload(rows):
        data = ("\ufeffcompany_name,IČO,email,sector,company_size\n" + rows).encode()
        response = client.post("/api/leads/import?merge_ico=true", headers=auth_headers,
                               files={"file": ("leads.csv", data, "text/csv")})
        assert response.status_code == 202
        return response.json()

    rows = ("A,00 123 456,a@example.org,IT,\n"
            "B,00123456,b@example.org,Food,10\n")
    assert upload(rows) == {"created": 1, "updated": 1, "skipped": 0, "errors": []}
    assert upload(rows)["skipped"] == 2
    assert upload("Z,123,,,\n")["errors"][0]["row"] == 1
    url = "/api/leads?ico=00123456&company_size=10&source=csv_import"
    found = client.get(url, headers=auth_headers).json()
    assert len(found) == 1
    assert (found[0]["email"], found[0]["sector"]) == ("a@example.org", "IT")
    for key in ("ico", "company_size", "source"):
        assert not client.get(url + "&" + key + "=other", headers=auth_headers).json()
    client.post("/api/leads", headers=auth_headers, json={"company_name": "C", "ico": "00123456"})
    assert len(upload(rows)["errors"]) == 2


@pytest.mark.parametrize("ids,detail,code", [
    ([], {}, 404), ([1, 2], {}, 409), ([1], {"id": 1, "ico": "12345678", "nazovUJ": "Firma"}, 502),
    ([1], {"id": 1, "ico": "00123456", "nazovUJ": "Firma"}, 200),
    ([1], {"id": 2, "ico": "00123456", "nazovUJ": "Firma"}, 502),
    (None, {}, 502),
])
def test_ruz(client, auth_headers, monkeypatch, ids, detail, code):
    def get(self, url, **kwargs):
        if ids is None:
            raise httpx.ConnectError("offline")
        data = {"id": ids} if url == "uctovne-jednotky" else detail
        return httpx.Response(200, json=data, request=httpx.Request("GET", ruz.API))

    monkeypatch.setattr(httpx.Client, "get", get)
    url = "/api/leads/ruz/00123456"
    assert client.request("GET", url).status_code in (401, 403)
    assert client.request("GET", url + "a", headers=auth_headers).status_code == 422
    response = client.request("GET", url, headers=auth_headers)
    assert response.status_code == code
    if code == 200:
        assert response.json()["source"].endswith("?id=1")
        assert response.json()["company_name"] == "Firma"


def test_merge_legacy_spaces(client, auth_headers):
    url = "/api/leads"
    original = client.post(url, headers=auth_headers, json={
        "company_name": "A", "ico": "00 123 457"
    }).json()
    result = client.post(url + "/import?merge_ico=true", headers=auth_headers,
                         files={"file": ("x.csv", b"name,ico,company_size\nA,00123457,10\n")})
    assert result.json()["updated"] == 1
    found = client.get(url + "?ico=00123457", headers=auth_headers).json()
    assert [row["id"] for row in found] == [original["id"]]


@pytest.mark.parametrize("status,identifier,expected", [
    (200, "00123456", 200), (200, "00123455", 502), (429, "", 429), (503, "", 502)
])
def test_rpo(client, auth_headers, monkeypatch, status, identifier, expected):
    def get(url, params, timeout):
        assert params == {"identifier": "00123456"}
        row = {"identifiers": [{"value": identifier}],
               "fullNames": [{"value": "Old", "validTo": "2010-01-01"}, {"value": "Firma"}],
               "other": "omit"}
        return httpx.Response(status, json={"results": [row]}, request=httpx.Request("GET", url))
    monkeypatch.setattr(httpx, "get", get)
    response = client.get("/api/leads/rpo/00123456", headers=auth_headers)
    assert response.status_code == expected
    if expected == 200:
        assert response.json()["company_name"] == "Firma"
        assert "other" not in response.json()
