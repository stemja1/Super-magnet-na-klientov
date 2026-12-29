def test_insights(client, auth_headers):
    r = client.post(
        "/api/transcription/insights",
        json={"transcript": "Zákazník má záujem o produkt a čaká na cenovú ponuku."},
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert "summary" in r.json()


def test_transcribe_file_sandbox(client, auth_headers, monkeypatch):
    monkeypatch.delenv("WHISPER_MODEL", raising=False)
    r = client.post(
        "/api/transcription/transcribe",
        files={"file": ("call.wav", b"RIFFdummyaudiobytes", "audio/wav")},
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert r.json()["mode"] == "sandbox"


def test_insights_empty_rejected(client, auth_headers):
    r = client.post("/api/transcription/insights", json={"transcript": "  "}, headers=auth_headers)
    assert r.status_code == 400


def test_missing_model(client, auth_headers, monkeypatch, tmp_path):
    monkeypatch.setenv("WHISPER_MODEL", str(tmp_path / "missing.bin"))
    r = client.post("/api/transcription/transcribe", headers=auth_headers,
                    files={"file": ("sample.wav", b"RIFF", "audio/wav")})
    assert r.status_code == 503
    assert "SANDBOX" not in r.text and "missing.bin" not in r.text


def test_broken_whisper(client, auth_headers, monkeypatch, tmp_path):
    model = tmp_path / "model.bin"
    model.touch()
    monkeypatch.setenv("WHISPER_MODEL", str(model))
    monkeypatch.setenv("WHISPER_CLI", str(tmp_path / "absent.exe"))
    r = client.post("/api/transcription/transcribe", headers=auth_headers,
                    files={"file": ("sample.wav", b"RIFF", "audio/wav")})
    assert r.status_code == 503
    assert "absent.exe" not in r.text and "SANDBOX" not in r.text
