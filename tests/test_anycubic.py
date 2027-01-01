import pytest

from drucker_dashboard.printers import aes, anycubic

# mit openssl erzeugt: Schluessel 0123456789abcdef, IV LOCALTOKEN123456
BLOB = "fRb1Ns4jZoyGOzdNAFL+sx1qFmuo7VLP/Ez8Y/ovwIS0tvKKyh6rU+SnCT6jvygqPp35/ZEMbS+dQ5Qq1UXp7eisGOTMCwSEnatWfNa7uB4="
TOKEN = "x" * 16 + "0123456789abcdef"


def test_aes_fips_vector_and_login_blob():
    keys = aes._expand_key(bytes(range(16)))
    cipher = bytes.fromhex("69c4e0d86a7b0430d8cdb78070b4c55a")
    assert aes._decrypt_block(cipher, keys).hex() == "00112233445566778899aabbccddeeff"
    assert anycubic.decrypt_login(BLOB, TOKEN, "LOCALTOKEN123456")["deviceId"] == "d"
    with pytest.raises(ValueError):
        anycubic.decrypt_login(BLOB, "y" * 32, "LOCALTOKEN123456")


def test_handshake_uses_configured_address(monkeypatch):
    urls = []

    def fake(url, data=None, headers=None, timeout=8):
        urls.append(url)
        if url.endswith("/info"):
            return 200, {"token": TOKEN, "ctrlInfoUrl": "http://10.9.9.9:18910/ctrl", "modelId": 20025}
        return 200, {"code": 200, "data": {"info": BLOB, "token": "LOCALTOKEN123456"}}

    monkeypatch.setattr(anycubic, "request_json", fake)
    login = anycubic.handshake("192.0.2.1", 18910)
    assert login["model_id"] == "20025" and login["port"] == 9883
    assert urls[1].startswith("http://192.0.2.1:18910/ctrl?")


def test_reports_update_status():
    conn = anycubic.AnycubicConnection({"id": "a", "ip": "192.0.2.1"})
    conn.apply_report(
        "info",
        {
            "state": "busy",
            "temp": {"curr_nozzle_temp": 215, "target_nozzle_temp": 220},
            "project": {"state": "printing", "progress": 40, "remain_time": 12, "filename": "a.gcode"},
            "urls": {"fileUploadurl": "http://10.9.9.9:18910/gcode_upload?s=T"},
        },
    )
    s = conn.status
    assert (s["gcode_state"], s["progress"], s["remaining_min"], s["nozzle_temp"]) == ("PRINTING", 40, 12, 215)
    conn.apply_report("info", {"state": "busy", "project": {"state": "printing", "pause": 1}})
    assert s["gcode_state"] == "PAUSED"
    conn.apply_report("info", {"state": "free"})
    assert s["gcode_state"] == "IDLE" and s["file_name"] == "-"
    conn.apply_report("print", {"taskid": "1"})  # reine Quittung
    assert s["progress"] == 0


def test_send_print_uploads_then_starts(monkeypatch, tmp_path):
    conn = anycubic.AnycubicConnection({"id": "a", "ip": "192.0.2.1"})
    conn._upload_url = "http://10.9.9.9:18910/gcode_upload?s=T"
    sent, published = {}, []

    class Reply:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b'{"code": 200}'

    def urlopen(req, timeout):
        sent.update(url=req.full_url, length=req.get_header("X-file-length"), body=req.data)
        return Reply()

    monkeypatch.setattr(anycubic.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(conn, "publish", lambda *a: published.append(a))
    f = tmp_path / "a.gcode"
    f.write_bytes(b"G28\n")
    conn.send_print(str(f), 'a".gcode')
    assert sent["url"] == "http://192.0.2.1:18910/gcode_upload?s=T" and sent["length"] == "4"
    assert b'filename="a_.gcode"' in sent["body"]
    kind, action, data = published[0]
    assert (kind, action, data["filename"], data["ams_settings"]["use_ams"]) == ("print", "start", "a_.gcode", False)
