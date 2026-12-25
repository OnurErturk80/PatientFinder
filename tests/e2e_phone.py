"""Telefon uygulaması uçtan uca testi (Chromium). Google ve Drive taklit edilir; .accdb dosyaları gerçektir.
Kullanım: python tests/e2e_phone.py ÖRNEK_KLASÖR   (içinde 2023/MART.accdb, 2024/OCAK.accdb)"""
import functools
import http.server
import json
import os
import shutil
import sys
import tempfile
import threading

from playwright.sync_api import sync_playwright

SAMPLE = sys.argv[1]
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs")
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_address[1]}/index.html"

FILES = {"fMART": ("MART.accdb", "2023/MART.accdb", "y23"), "fOCAK": ("OCAK.accdb", "2024/OCAK.accdb", "y24")}
TREE = {"ROOTFOLDER1234567": [{"id": "y23", "name": "2023", "mimeType": "application/vnd.google-apps.folder"},
                              {"id": "y24", "name": "2024", "mimeType": "application/vnd.google-apps.folder"}],
        "y23": [{"id": "fMART", "name": "MART.accdb", "mimeType": "x", "modifiedTime": "2025-01-01T00:00:00Z", "md5Checksum": "a"}],
        "y24": [{"id": "fOCAK", "name": "OCAK.accdb", "mimeType": "x", "modifiedTime": "2025-02-01T00:00:00Z", "md5Checksum": "b"}]}
downloads, auth_seen = [], []

GSI = "window.google={accounts:{oauth2:{initTokenClient:c=>({requestAccessToken:()=>c.callback({access_token:'tok123'})}),revoke:()=>{}}}};"


def drive(route):
    req = route.request
    auth_seen.append(req.headers.get("authorization"))
    u = req.url
    if "alt=media" in u:
        fid = u.split("/files/")[1].split("?")[0]
        downloads.append(fid)
        return route.fulfill(status=200, body=open(os.path.join(SAMPLE, FILES[fid][1]), "rb").read(),
                             headers={"access-control-allow-origin": "*"})
    q = u.split("q=")[1].split("&")[0]
    parent = q.replace("%27", "'").split("'")[1]
    route.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"},
                  body=json.dumps({"files": TREE[parent]}))


with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH") or None)
    ctx = b.new_context()
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    ext = []
    console = []
    page.on("console", lambda m: console.append(m.text))
    page.on("request", lambda r: ext.append(r.url) if not r.url.startswith(("http://127.0.0.1", "data:")) else None)
    ctx.route("https://accounts.google.com/gsi/client", lambda r: r.fulfill(body=GSI, content_type="text/javascript"))
    ctx.route("https://www.googleapis.com/**", drive)
    page.goto(URL)
    page.wait_for_selector("#setup")

    # ---- 1. yol: telefondan dosya seçme (iPhone'da Dosyalar > Google Drive) ----
    mart, ocak = (os.path.join(SAMPLE, FILES[k][1]) for k in ("fMART", "fOCAK"))
    page.set_input_files("#pick", [mart])
    page.wait_for_selector("#q:not(.hide)", timeout=20000)
    assert "1 dosya eklendi" in page.inner_text("#syncinfo"), page.inner_text("#syncinfo")
    notes = os.path.join(tempfile.mkdtemp(), "not.txt")
    open(notes, "w").write("x")
    page.set_input_files("#pick", [mart, ocak, notes])  # aynı dosya tekrar seçilirse yeniden okunmaz
    page.wait_for_function("document.querySelector('#syncinfo').textContent.includes('zaten yüklüydü')")
    info = page.inner_text("#syncinfo")
    assert "2 dosya" in info and "1 dosya eklendi" in info and "1 dosya zaten" in info and "1 dosya Access" in info, info
    assert not errors, errors
    cover = page.inner_text("#cover")
    assert "2023 (1 ay)" in cover and "2024 (1 ay)" in cover, cover
    # başka klasördeki aynı adlı dosya (iPhone klasör adını vermez) öncekinin üstüne yazılmamalı
    # Drive'da güncellenmiş dosya (aynı ad, aynı ay, yeni tarih): eskisinin yerini alır
    newer = os.path.join(tempfile.mkdtemp(), "OCAK.accdb")
    shutil.copy(ocak, newer); os.utime(newer, (2e9, 2e9))
    page.set_input_files("#pick", [newer])
    page.wait_for_function("document.querySelector('#syncinfo').textContent.includes('güncellendi')")
    assert page.inner_text("#syncinfo").startswith("2 dosya"), page.inner_text("#syncinfo")
    # aynı ay için başka adlı dosya: ikisi de kalır, "Yüklü dosyalar" uyarır
    other = os.path.join(tempfile.mkdtemp(), "OCAK yedek.accdb")
    shutil.copy(ocak, other)
    page.set_input_files("#pick", [other])
    page.wait_for_function("document.querySelector('#syncinfo').textContent.startsWith('3 dosya')")
    page.fill("#q", "yilmaz")
    page.wait_for_selector(".res")
    assert page.locator(".res").count() == 1
    for q, want in (("10.03.2023", 1), ("03.2023", 2), ("2024", 1), ("2022", 0), ("01.2023 - 06.2024", 2), ("ayse 2024", 1), ("isil 2024", 0)):
        page.fill("#q", q)
        page.wait_for_timeout(450)
        assert page.locator(".res").count() == want, (q, want, page.locator(".res").count())
    page.fill("#q", "15.03.2023")
    page.wait_for_selector(".res")
    assert "Eşleşen tarih: 15 Mar 2023" in page.inner_text(".res"), page.inner_text(".res")
    page.fill("#q", "yilmaz")
    page.wait_for_selector(".res")
    page.click(".res")
    page.wait_for_selector(".who h1")
    txt = page.inner_text("#main")
    assert "2 tedavi" in txt and "1\nembriyo kaldı" in txt.replace("\r", ""), txt
    assert "dosya no 1001" in txt, txt
    full = page.text_content("#main")  # kapalı ayrıntılar dahil
    assert "notlarında embriyo/dondurma" in txt and "2 embriyo da notta yazıyor" in full
    assert "Dondurulan3" in full.replace(" ", "").replace("\n", "") and "Çözülen2" in full.replace(" ", "").replace("\n", "")
    # sayfa yenilenince veri yerel depodan gelir
    page.reload()
    page.wait_for_selector("#q:not(.hide)")
    page.fill("#q", "sahin")
    page.wait_for_selector(".res")
    assert downloads == [] and not ext, (downloads, ext)  # dosya yolu hiçbir dış adrese gitmez
    # tek dosya kaldırma: "Yüklü dosyalar" ekranı; aynı ay iki kez yüklüyse uyarır
    page.click("#manage")
    page.wait_for_selector("ul.files")
    assert page.locator("ul.files li").count() == 3
    assert page.locator(".dup").count() == 2, page.inner_text("#main")  # OCAK ve kopyası aynı ay
    page.once("dialog", lambda d: d.accept())
    page.locator("ul.files li", has=page.locator(".dup")).first.locator("button").click()
    page.wait_for_function("document.querySelectorAll('ul.files li').length === 2")
    assert page.locator(".dup").count() == 0
    assert page.inner_text("#syncinfo").startswith("2 dosya")
    page.once("dialog", lambda d: d.accept())
    page.click("#wipe")
    page.wait_for_selector("#setup")

    # ---- 2. yol: Google Drive eşitlemesi (isteğe bağlı) ----
    page.click("summary")
    page.fill("#cid", "test.apps.googleusercontent.com")
    page.fill("#fol", "https://drive.google.com/drive/folders/ROOTFOLDER1234567?usp=sharing")
    page.click("#save")
    try:
        page.wait_for_selector("#q:not(.hide)", timeout=20000)
    except Exception:
        print("SYNC:", page.inner_text("#syncinfo"), "| ERR:", page.inner_text("#errs"), "| JS:", errors, "| CONSOLE:", console)
        raise
    assert not errors, errors
    assert set(downloads) == {"fMART", "fOCAK"} and set(auth_seen) == {"Bearer tok123"}
    page.fill("#q", "yilmaz")
    page.wait_for_selector(".res")
    downloads.clear()
    page.click("#dosync")  # değişmeyen dosyalar yeniden indirilmez
    page.wait_for_function("document.querySelector('#dosync').disabled === false")
    assert downloads == [], downloads
    page.click("#manage")
    page.once("dialog", lambda d: d.accept())
    page.click("#wipe")
    page.wait_for_selector("#setup")
    # hiçbir istek Google dışına / Drive dışına gitmedi
    bad = [u for u in ext if not u.startswith(("https://accounts.google.com/", "https://www.googleapis.com/"))]
    assert not bad, bad
    print("E2E TAMAM: dosya seçme ve Drive eşitlemesi;", "| dış istek yalnızca Google:", sorted({u.split('/')[2] for u in ext}))
    b.close()
