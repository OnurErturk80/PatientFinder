import os
import shutil

from fastapi.testclient import TestClient

from hastagecmisi import db, inventory, matching
from hastagecmisi.app import create_app
from hastagecmisi.normalize import norm
from hastagecmisi.synthetic import json_reader, make_dataset


def ev(kind, count, st="embryo"):
    return {"kind": kind, "count": count, "sample_type": st, "id": 1, "path": "x", "src_ref": "r",
            "event_date": "2024-01-01", "month": "2024-01"}


def test_norm_turkish():
    assert norm("  YILMAZ\xa0Şükrü ") == "yilmaz sukru"
    assert norm("İbrahim ILGAZ") == "ibrahim ilgaz" and norm(None) == ""


def test_inventory_clean_and_conflicts():
    ok = inventory.compute([ev("freeze", 5), ev("thaw", 2), ev("use", 2)])["embryo"]
    assert ok["remaining"] == 3 and not ok["verify"]
    assert inventory.compute([ev("freeze", 1), ev("thaw", 3)])["embryo"]["verify"]
    assert inventory.compute([ev("thaw", 1)])["embryo"]["verify"]
    r = inventory.compute([ev("freeze", 4), ev("thaw", 1)])["embryo"]  # Access'te yalnızca freeze/thaw tutulur
    assert r["remaining"] == 3 and not r["verify"]
    assert inventory.compute([{**ev("freeze", 2), "conflict": True}])["embryo"]["verify"]
    assert inventory.compute([ev("freeze", None)])["embryo"]["verify"]


def _loaded(tmp_path):
    folder = str(tmp_path / "d")
    make_dataset(folder)
    conn = db.connect()
    return conn, folder, db.scan_folder(conn, folder, json_reader, exts=(".json",))


def test_incremental_import(tmp_path):
    conn, folder, first = _loaded(tmp_path)
    assert set(first.values()) == {"imported"}
    assert set(db.scan_folder(conn, folder, json_reader, exts=(".json",)).values()) == {"skipped"}
    p = os.path.join(folder, "2021-01.json")
    open(p, "a").write(" ")
    assert db.scan_folder(conn, folder, json_reader, exts=(".json",))[p] == "imported"
    n = conn.execute("SELECT COUNT(*) FROM cycle").fetchone()[0]
    assert n == 72  # yeniden aktarım kopya üretmedi


def test_failed_file_rolls_back(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text("{}")
    conn = db.connect()
    assert db.import_file(conn, str(p), json_reader).startswith("failed:")
    assert conn.execute("SELECT COUNT(*) FROM source_file").fetchone()[0] == 0


def test_search_couple_and_spouse(tmp_path):
    conn, *_ = _loaded(tmp_path)
    r = matching.search(conn, "yilmaz")
    assert r and all("yilmaz" in x["female"] + x["male"] for x in r)
    c = r[0]
    assert matching.search(conn, c["male"].split()[0] + " " + c["female"].split()[0])


def test_merge_decision_is_explicit_and_reversible(tmp_path):
    conn, *_ = _loaded(tmp_path)
    a, b = "ayse yilmaz|ali yilmaz", "ayse yilmaz|ali kaya"
    assert matching.merged_keys(conn, a) == {a}
    matching.decide(conn, a, b, "merge")
    assert matching.merged_keys(conn, a) == {a, b}
    matching.decide(conn, a, b, None)
    assert matching.merged_keys(conn, a) == {a}


def test_api_end_to_end(tmp_path):
    conn, *_ = _loaded(tmp_path)
    c = TestClient(create_app(conn))
    hit = c.get("/api/search", params={"q": "yilmaz"}).json()[0]
    p = c.get("/api/patient", params={"key": hit["key"]}).json()
    assert p["cycles"] and "inventory_lines" in p and p["note"]
    assert all(cy["source"]["file"] for cy in p["cycles"])
    assert c.get("/").status_code == 200
    assert c.get("/api/patient", params={"key": "x"}).status_code == 400


def test_lan_pin_auth(tmp_path):
    from hastagecmisi import auth as A
    pin = str(tmp_path / "pin.json")
    A.set_pin(pin, "123456")
    now = [1000.0]
    c = TestClient(create_app(db.connect(), None, A.Auth(pin, clock=lambda: now[0])), follow_redirects=False)
    assert c.get("/api/search?q=a").status_code == 401 and c.get("/").status_code == 307
    assert c.post("/api/login", json={"pin": "000000"}).status_code == 401
    assert c.post("/api/login", json={"pin": "123456"}).status_code == 200
    assert c.get("/api/search?q=a").status_code == 200
    now[0] += A.IDLE_SECONDS + 1  # boşta kalınca oturum biter
    assert c.get("/api/search?q=a").status_code == 401
    c2 = TestClient(create_app(db.connect(), None, A.Auth(pin)), follow_redirects=False)
    for _ in range(A.MAX_FAILS):
        c2.post("/api/login", json={"pin": "x"})
    assert c2.post("/api/login", json={"pin": "123456"}).status_code == 429  # doğru PIN bile kilitliyken geçmez
    try:
        A.set_pin(pin, "123")
        assert False
    except ValueError:
        pass


def test_display_names_and_fonts(tmp_path):
    from collections import Counter

    from hastagecmisi.matching import _display, search
    from hastagecmisi.patient import patient_view

    assert _display(Counter(["IŞIL İNCE"])) == "Işıl İnce" and _display(Counter(["ŞÜKRÜ YILMAZ"])) == "Şükrü Yılmaz"
    folder = str(tmp_path)
    make_dataset(folder)
    conn = db.connect()
    db.scan_folder(conn, folder, json_reader, exts=(".json",))
    r = search(conn, "yilmaz")[0]
    assert r["female_name"] == "Şule Yılmaz" and r["male_name"] == "Şükrü Yılmaz"
    p = patient_view(conn, r["key"])
    assert (p["female_name"], p["male_name"]) == ("Şule Yılmaz", "Şükrü Yılmaz")
    for x in search(conn, "isik"):
        for s in patient_view(conn, x["key"])["similar"]:
            assert "ı" in (s["female_name"] or "").lower() or "Işık" not in (s["female_name"] or "Işık")
    c = TestClient(create_app(conn))
    assert c.get("/fonts/atkinson-next-latin-ext.woff2").status_code == 200
    assert c.get("/fonts/../app.py").status_code == 404


def test_phone_page_uses_same_ui_files():
    """docs/ (telefon) ile hastagecmisi/web/ (bilgisayar) aynı görünüm ve çizim kodunu kullanır."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for rel in ("style.css", "render.js", "fonts/atkinson-next-latin.woff2", "fonts/atkinson-next-latin-ext.woff2"):
        a, b = os.path.join(root, "hastagecmisi", "web", rel), os.path.join(root, "docs", rel)
        assert open(a, "rb").read() == open(b, "rb").read(), f"{rel} farklı: docs/ kopyasını güncelleyin"
