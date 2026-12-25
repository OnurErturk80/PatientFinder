import json
import os
import socket
import urllib.request

from fastapi.testclient import TestClient

from hastagecmisi import auth as auth_mod
from hastagecmisi import db, launcher
from hastagecmisi.app import create_app
from hastagecmisi.synthetic import json_reader


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_settings_roundtrip_and_migration(tmp_path):
    path = str(tmp_path / "veri" / "ayarlar.json")
    old = tmp_path / "klasor.txt"
    access = tmp_path / "Access Dosyaları"
    access.mkdir()
    old.write_text(f'"{access}"\n', encoding="utf-8")
    s = launcher.Settings(path)
    assert s.folder is None and s.lan is False
    s.migrate_from(str(old))
    assert s.folder == str(access)
    s.lan = True
    s.save()
    again = launcher.Settings(path)
    assert again.folder == str(access) and again.lan is True
    other = tmp_path / "başka"
    other.mkdir()
    old.write_text(str(other), encoding="utf-8")
    again.migrate_from(str(old))  # kayıtlı klasör varsa eski dosya ezmez
    assert again.folder == str(access)


def test_settings_tolerates_broken_file(tmp_path):
    p = tmp_path / "ayarlar.json"
    p.write_text("{bozuk", encoding="utf-8")
    assert launcher.Settings(str(p)).folder is None


def test_single_instance(tmp_path):
    a = launcher.SingleInstance(str(tmp_path / "k"))
    b = launcher.SingleInstance(str(tmp_path / "k"))
    assert a.acquire()
    assert not b.acquire()
    a.release()
    assert b.acquire()
    b.release()


def test_shortcut_script_quotes_paths():
    ps = launcher.shortcut_script("Desktop", "Hasta Geçmişi", r"C:\Python\pythonw.exe",
                                  r'"C:\Users\O\'Neil\Masaüstü\HastaGecmisi.pyw"', r"C:\Users\O'Neil", r"C:\x.ico")
    assert "GetFolderPath('Desktop')" in ps
    assert r"'C:\Users\O''Neil'" in ps  # tek tırnak PowerShell'de ikilenir
    assert "'Hasta Geçmişi.lnk'" in ps


def test_icon(tmp_path):
    from PIL import Image

    p = launcher.write_ico(str(tmp_path / "a" / "i.ico"))
    assert Image.open(p).size[0] >= 16


def test_controller_start_stop_and_phone_mode(tmp_path):
    folder = tmp_path / "access"
    folder.mkdir()
    s = launcher.Settings(str(tmp_path / "ayarlar.json"))
    s.folder = str(folder)
    port = free_port()
    ctl = launcher.Controller(s, str(tmp_path / "index.sqlite"), json_reader, port=port)
    assert ctl.scan() == {"imported": 0, "skipped": 0, "removed": 0, "failed": []}
    assert not launcher.running_here(port)
    ctl.start()
    try:
        assert launcher.running_here(port) and not ctl.lan_active
        auth_mod.set_pin(ctl.pin_path, "123456")
        s.lan = True
        ctl.restart()
        assert ctl.lan_active
        # bilgisayarın kendisi PIN'siz kullanır
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/search?q=a", timeout=3) as r:
            assert r.status == 200 and isinstance(json.load(r), (list, dict))
        s.lan = False
        ctl.restart()
        assert not ctl.lan_active
    finally:
        ctl.stop()
    assert not launcher.running_here(port, timeout=0.3)


def test_lan_mode_still_requires_pin_from_other_devices(tmp_path):
    pin = str(tmp_path / "pin.json")
    auth_mod.set_pin(pin, "123456")
    c = TestClient(create_app(db.connect(), auth=auth_mod.Auth(pin), trust_local=True))  # istemci: 'testclient'
    assert c.get("/api/search?q=a").status_code == 401
    assert c.get("/api/ping").json() == {"app": "hastagecmisi"}


def test_unchanged_file_is_skipped_without_reading(tmp_path, monkeypatch):
    f = tmp_path / "2024-03.accdb"
    f.write_bytes(b"x" * 100)
    conn = db.connect(str(tmp_path / "i.sqlite"))
    assert db.import_file(conn, str(f), lambda p: ([], [])) == "imported"
    monkeypatch.setattr(db, "_sha256", lambda p: (_ for _ in ()).throw(AssertionError("dosya okundu")))
    assert db.import_file(conn, str(f), lambda p: ([], [])) == "skipped"


def test_touched_but_same_content_is_skipped(tmp_path):
    f = tmp_path / "2024-03.accdb"
    f.write_bytes(b"x" * 100)
    conn = db.connect(str(tmp_path / "i.sqlite"))
    db.import_file(conn, str(f), lambda p: ([], []))
    os.utime(f, (1, 1))
    assert db.import_file(conn, str(f), lambda p: ([], [])) == "skipped"
    assert conn.execute("SELECT mtime FROM source_file").fetchone()[0] == 1


def test_server_answers_while_scanning(tmp_path):
    import threading
    import time

    folder = tmp_path / "access"
    folder.mkdir()
    for i in range(3):
        (folder / f"2024-0{i + 1}.accdb").write_bytes(bytes([i]) * 10)
    gate = threading.Event()

    def slow_reader(path):
        gate.wait(10)
        return [], []

    s = launcher.Settings(str(tmp_path / "ayarlar.json"))
    s.folder = str(folder)
    port = free_port()
    ctl = launcher.Controller(s, str(tmp_path / "index.sqlite"), slow_reader, port=port)
    ctl.start()
    try:
        t = threading.Thread(target=ctl.scan)
        t.start()
        for _ in range(50):
            if ctl.scan_state["total"]:
                break
            time.sleep(0.05)
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=3) as r:
            assert json.load(r) == {"scanning": True, "done": 0, "total": 3}
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/search?q=a", timeout=3) as r:
            assert r.status == 200  # tarama sürerken arama yanıt verir
        gate.set()
        t.join(10)
        assert ctl.last_scan["imported"] == 3
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=3) as r:
            assert json.load(r) == {"scanning": False, "done": 3, "total": 3}
    finally:
        gate.set()
        ctl.stop()


def test_deleted_file_is_removed_but_offline_folder_is_left(tmp_path):
    import shutil
    from hastagecmisi.synthetic import make_dataset
    folder = tmp_path / "kayitlar"
    paths = make_dataset(str(folder), months=3)
    conn = db.connect(":memory:")
    scan = lambda: db.scan_folder(conn, str(folder), json_reader, exts=(".json",))
    assert list(scan().values()).count("imported") == 3
    n = lambda: conn.execute("SELECT COUNT(*) FROM source_file").fetchone()[0]
    os.remove(paths[0])
    assert scan()[paths[0]] == "removed" and n() == 2
    assert conn.execute("SELECT COUNT(*) FROM cycle WHERE file_id NOT IN (SELECT id FROM source_file)").fetchone()[0] == 0
    # Drive bağlı değil: klasör yok -> kayıtlara dokunulmaz
    shutil.rmtree(folder)
    assert "removed" not in scan().values() and n() == 2
