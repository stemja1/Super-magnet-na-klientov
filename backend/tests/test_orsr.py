from app.services.enrichment.orsr import OrsrConnector


def test_mock_profile_by_ico():
    conn = OrsrConnector(mock=True)
    prof = conn.get_by_ico("12345678")
    assert prof.ico == "12345678"
    assert prof.status == "Platný"
    assert "s.r.o." in prof.name


def test_real_connector_falls_back_gracefully(monkeypatch):
    def offline(*args, **kwargs):
        raise OSError("offline")
    monkeypatch.setattr("urllib.request.urlopen", offline)
    # With mock disabled but no network, connector must not raise.
    conn = OrsrConnector(mock=False)
    prof = conn.get_by_ico("00000000")
    assert prof.ico == "00000000"
    assert prof.name  # non-empty name (demo or fallback)


def test_result_link():
    link = '<a href="vypis.asp?ID=1&amp;SID=2&amp;P=0" class="link">Žilina &amp; syn</a>'
    assert OrsrConnector._parse_name(link) == "Žilina & syn"


def test_verified_detail(monkeypatch):
    from io import BytesIO
    import pytest
    search = '<a href="vypis.asp?ID=1&amp;SID=2&amp;P=0">Firma</a>'
    for page, detail, valid in [
        (search, "Firma IČO: 00 012 345", True),
        (search, "Firma IČO: 00 012 346", False),
        (search, "Iná IČO: 00 012 345", False),
        (search + search.replace("ID=1", "ID=2"), "", False),
    ]:
        pages = iter([page, detail])
        monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: BytesIO(next(pages).encode("cp1250")))
        if valid:
            assert OrsrConnector(False)._fetch("00012345").name == "Firma"
        else:
            with pytest.raises(ValueError):
                OrsrConnector(False)._fetch("00012345")
