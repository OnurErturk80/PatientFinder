"""Masaüstü başlatıcı: siyah pencere yok, sistem tepsisinde ikon.

Çift tıklama (kısayol veya HastaGecmisi.pyw) -> program zaten açıksa yalnızca tarayıcıyı açar;
değilse Access klasörünü tarar, yerel sunucuyu başlatır, tarayıcıyı açar ve tepsiye yerleşir.

    pythonw HastaGecmisi.pyw              normal açılış
    pythonw HastaGecmisi.pyw --arkaplan   Windows açılışı: tarayıcı açılmaz, tepside bekler
    python -m hastagecmisi.launcher --kurulum   masaüstü kısayolunu oluşturur
"""
from __future__ import annotations

import base64
import json
import logging
import os
import queue
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

from . import auth as auth_mod
from . import db
from .runtime import default_db, lan_urls, scan_summary

APP_NAME = "Hasta Geçmişi"
PORT = 8765
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PYW = os.path.join(ROOT, "HastaGecmisi.pyw")
log = logging.getLogger("hastagecmisi.launcher")


# ---------------------------------------------------------------- ayarlar ve tek örnek

class Settings:
    """Veri klasöründeki ayarlar.json. Hasta verisi içermez."""

    def __init__(self, path: str):
        self.path = path
        self.folder: str | None = None
        self.lan = False
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
            self.folder, self.lan = d.get("folder"), bool(d.get("lan"))
        except (OSError, ValueError):
            pass

    def migrate_from(self, klasor_txt: str) -> None:
        """Eski baslat.bat'ın hatırladığı klasörü devral."""
        if self.folder or not os.path.exists(klasor_txt):
            return
        try:
            with open(klasor_txt, encoding="utf-8", errors="replace") as f:
                old = f.readline().strip().strip('"')
        except OSError:
            return
        if old and os.path.isdir(old):
            self.folder = old
            self.save()

    def save(self) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"folder": self.folder, "lan": self.lan}, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)


class SingleInstance:
    """İşletim sistemi düzeyinde dosya kilidi; program kapanınca (çökse bile) kendiliğinden kalkar."""

    def __init__(self, path: str):
        self.path, self._f = path, None

    def acquire(self) -> bool:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        f = open(self.path, "a+")
        try:
            if sys.platform == "win32":
                import msvcrt

                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            f.close()
            return False
        self._f = f
        return True

    def release(self) -> None:
        if self._f:
            self._f.close()
            self._f = None


def running_here(port: int = PORT, timeout: float = 1.0) -> bool:
    """Bu bilgisayarda Hasta Geçmişi sunucusu bu portta yanıt veriyor mu?"""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ping", timeout=timeout) as r:
            return json.load(r).get("app") == "hastagecmisi"
    except Exception:
        return False


# ---------------------------------------------------------------- sunucu

class Controller:
    """Tarama ve sunucu yaşam döngüsü. Arayüz kodu içermez (test edilebilir)."""

    def __init__(self, settings: Settings, db_path: str, reader, port: int = PORT):
        self.settings, self.port, self.reader = settings, port, reader
        self.db_path = db_path
        self.pin_path = os.path.join(os.path.dirname(db_path), "pin.json")
        self.conn = db.connect(db_path)
        self._scan_lock = threading.Lock()
        self._server = None
        self._thread = None
        self.last_scan: dict | None = None
        self.scan_state = {"scanning": False, "done": 0, "total": 0}

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def _progress(self, done: int, total: int) -> None:
        self.scan_state.update(done=done, total=total)

    def scan(self) -> dict:
        """Ayrı bağlantıyla tarar; bu sırada sunucu aramaya yanıt vermeyi sürdürür."""
        with self._scan_lock:
            self.scan_state.update(scanning=True, done=0, total=0)
            conn = db.connect(self.db_path)
            try:
                self.last_scan = scan_summary(conn, self.settings.folder, self.reader, self._progress)
            finally:
                conn.close()
                self.scan_state["scanning"] = False
            return self.last_scan

    def start(self, timeout: float = 15.0) -> None:
        import uvicorn

        from .app import create_app

        lan = self.settings.lan and auth_mod.has_pin(self.pin_path)
        auth = auth_mod.Auth(self.pin_path) if lan else None
        app = create_app(self.conn, self.scan, auth, trust_local=True, status=lambda: dict(self.scan_state))
        cfg = uvicorn.Config(app, host="0.0.0.0" if lan else "127.0.0.1", port=self.port,
                             log_level="warning", log_config=None)
        self._server = uvicorn.Server(cfg)
        self._thread = threading.Thread(target=self._server.run, name="sunucu", daemon=True)
        self._thread.start()
        end = time.monotonic() + timeout
        while not self._server.started:
            if not self._thread.is_alive():
                raise RuntimeError(f"Sunucu başlatılamadı. {self.port} numaralı port başka bir programca "
                                   "kullanılıyor olabilir.")
            if time.monotonic() > end:
                raise RuntimeError("Sunucu zamanında başlamadı.")
            time.sleep(0.05)

    def stop(self) -> None:
        if self._server:
            self._server.should_exit = True
            self._thread.join(timeout=10)
            self._server = self._thread = None

    def restart(self) -> None:
        self.stop()
        self.start()

    @property
    def lan_active(self) -> bool:
        return bool(self._server and self._server.config.host == "0.0.0.0")


# ---------------------------------------------------------------- Windows kısayolları

def _ps_quote(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def shortcut_script(folder_kind: str, name: str, target: str, args: str, workdir: str, icon: str) -> str:
    """WScript.Shell ile .lnk oluşturan PowerShell betiği. folder_kind: 'Desktop' | 'Startup'."""
    return (
        f"$d=[Environment]::GetFolderPath({_ps_quote(folder_kind)});"
        f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d {_ps_quote(name + '.lnk')}));"
        f"$s.TargetPath={_ps_quote(target)};$s.Arguments={_ps_quote(args)};"
        f"$s.WorkingDirectory={_ps_quote(workdir)};$s.IconLocation={_ps_quote(icon)};"
        f"$s.Description={_ps_quote(APP_NAME)};$s.Save()"
    )


def _run_ps(script: str) -> None:
    enc = base64.b64encode(script.encode("utf-16-le")).decode()  # Türkçe karakterli yollar için
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", enc],
                   check=True, capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def pythonw() -> str:
    exe = sys.executable
    cand = os.path.join(os.path.dirname(exe), "pythonw.exe")
    return cand if os.path.exists(cand) else exe


def startup_link() -> str:
    return os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs",
                        "Startup", APP_NAME + ".lnk")


def make_shortcut(folder_kind: str, icon: str, extra_args: str = "") -> None:
    if sys.platform != "win32":
        raise RuntimeError("Kısayollar yalnızca Windows'ta oluşturulur.")
    args = f'"{PYW}"' + (f" {extra_args}" if extra_args else "")
    _run_ps(shortcut_script(folder_kind, APP_NAME, pythonw(), args, ROOT, icon))


def set_autostart(on: bool, icon: str) -> None:
    if on:
        make_shortcut("Startup", icon, "--arkaplan")
    elif os.path.exists(startup_link()):
        os.remove(startup_link())


# ---------------------------------------------------------------- simge

def icon_image(size: int = 64):
    from PIL import Image, ImageDraw

    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r = size // 5
    d.rounded_rectangle((0, 0, size - 1, size - 1), radius=r, fill=(18, 108, 120, 255))
    w, m = size // 6, size // 2
    d.rectangle((m - w // 2, size // 5, m + w // 2, size - size // 5), fill="white")
    d.rectangle((size // 5, m - w // 2, size - size // 5, m + w // 2), fill="white")
    return im


def write_ico(path: str) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    icon_image(256).save(path, sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (256, 256)])
    return path


# ---------------------------------------------------------------- pencereler (tkinter, tek iş parçacığı)

class UI:
    """Tüm tkinter çağrıları tek bir iş parçacığında çalışır; diğer iş parçacıkları call() ile ister."""

    def __init__(self):
        self._q: queue.Queue = queue.Queue()
        self._ready = threading.Event()
        self._t = threading.Thread(target=self._loop, name="pencereler", daemon=True)
        self._t.start()
        self._ready.wait()

    def _loop(self):
        import tkinter as tk

        self.tk = tk
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title(APP_NAME)
        try:
            from PIL import ImageTk

            self._icon = ImageTk.PhotoImage(icon_image(64))
            self.root.iconphoto(True, self._icon)
        except Exception:
            pass
        self._ready.set()
        self._poll()
        self.root.mainloop()

    def _poll(self):
        while True:
            try:
                fn, box, done = self._q.get_nowait()
            except queue.Empty:
                break
            try:
                box.append(fn())
            except Exception as e:  # pencere hatası programı düşürmesin
                log.exception("Pencere hatası")
                box.append(e)
            done.set()
        self.root.after(80, self._poll)

    def call(self, fn, wait: bool = True):
        box, done = [], threading.Event()
        self._q.put((fn, box, done))
        if wait:
            done.wait()
            r = box[0]
            if isinstance(r, Exception):
                raise r
            return r

    def quit(self):
        self.call(self.root.quit, wait=False)

    # --- hazır pencereler
    def info(self, text: str, title: str = APP_NAME):
        from tkinter import messagebox

        return self.call(lambda: messagebox.showinfo(title, text, parent=self.root))

    def error(self, text: str, title: str = APP_NAME):
        from tkinter import messagebox

        return self.call(lambda: messagebox.showerror(title, text, parent=self.root))

    def yesno(self, text: str, title: str = APP_NAME) -> bool:
        from tkinter import messagebox

        return self.call(lambda: messagebox.askyesno(title, text, parent=self.root))

    def ask_folder(self, initial: str | None = None) -> str | None:
        from tkinter import filedialog

        def f():
            p = filedialog.askdirectory(parent=self.root, initialdir=initial or os.path.expanduser("~"),
                                        title="Access dosyalarının bulunduğu klasörü seçin", mustexist=True)
            return os.path.normpath(p) if p else None

        return self.call(f)

    def ask_pin(self) -> str | None:
        from tkinter import messagebox, simpledialog

        def f():
            while True:
                a = simpledialog.askstring(APP_NAME, "Telefon erişimi için bir PIN belirleyin\n(en az 6 karakter):",
                                           show="•", parent=self.root)
                if a is None:
                    return None
                if len(a) < 6:
                    messagebox.showerror(APP_NAME, "PIN en az 6 karakter olmalı.", parent=self.root)
                    continue
                b = simpledialog.askstring(APP_NAME, "PIN'i tekrar yazın:", show="•", parent=self.root)
                if b is None:
                    return None
                if a == b:
                    return a
                messagebox.showerror(APP_NAME, "İki PIN aynı değil. Tekrar deneyin.", parent=self.root)

        return self.call(f)

    def show_phone(self, urls: list[str]):
        """QR kodlu bağlantı penceresi; açık kalır, tepsiyi bekletmez."""

        def f():
            tk = self.tk
            w = tk.Toplevel(self.root)
            w.title(f"{APP_NAME} — Telefonla bağlan")
            w.configure(bg="white", padx=24, pady=18)
            w.resizable(False, False)
            tk.Label(w, text="Telefonun kamerasıyla okutun", font=("Segoe UI", 14, "bold"), bg="white").pack()
            try:
                import qrcode
                from PIL import ImageTk

                q = qrcode.QRCode(border=2, box_size=8)
                q.add_data(urls[0])
                q.make()
                w._qr = ImageTk.PhotoImage(q.make_image(fill_color="black", back_color="white").get_image())
                tk.Label(w, image=w._qr, bg="white").pack(pady=10)
            except Exception:
                log.exception("QR oluşturulamadı")
            for u in urls:
                e = tk.Entry(w, font=("Segoe UI", 12), justify="center", relief="flat", bg="#eef3f4")
                e.insert(0, u)
                e.configure(state="readonly")
                e.pack(fill="x", pady=2)
            tk.Label(w, bg="white", justify="left", wraplength=380, font=("Segoe UI", 10), text=(
                "• Telefon aynı Wi-Fi ağına bağlı olmalı.\n"
                "• Windows Güvenlik Duvarı sorarsa YALNIZCA 'Özel ağlar'ı işaretleyin.\n"
                "• Bağlantı şifresizdir (HTTP); misafir/ortak Wi-Fi'de kullanmayın.\n"
                "• Telefonda tarayıcı menüsünden 'Ana ekrana ekle' diyebilirsiniz.")).pack(pady=(12, 8))
            tk.Button(w, text="Kapat", command=w.destroy, width=12).pack()
            w.lift()
            w.attributes("-topmost", True)
            w.after(300, lambda: w.attributes("-topmost", False))

        self.call(f, wait=False)


# ---------------------------------------------------------------- tepsi uygulaması

class TrayApp:
    def __init__(self, ctl: Controller, ui: UI, ico_path: str, open_browser: bool):
        self.ctl, self.ui, self.ico_path, self.open_browser = ctl, ui, ico_path, open_browser
        self.status = "Hazırlanıyor…"
        self.icon = None

    # --- menü eylemleri
    def open(self, *_):
        webbrowser.open(self.ctl.url)

    def rescan(self, *_):
        threading.Thread(target=self._rescan, daemon=True).start()

    def _rescan(self, announce: bool = True):
        self._set_status("Access dosyaları okunuyor…")
        try:
            r = self.ctl.scan()
        except Exception as e:
            log.exception("Tarama hatası")
            self._set_status("Tarama hatası")
            self.ui.error(f"Access klasörü taranamadı:\n{e}")
            return
        self._set_status(f"Hazır · {r['imported']} yeni dosya" if r["imported"] else "Hazır")
        if r["failed"]:
            self.ui.error("Bazı dosyalar okunamadı:\n\n" + "\n".join(r["failed"][:15]))
        elif announce:
            self._notify(f"Tarama bitti: {r['imported']} yeni, {r['skipped']} değişmemiş dosya"
                         + (f", {r['removed']} silinen dosya çıkarıldı." if r.get("removed") else "."))

    def toggle_phone(self, *_):
        threading.Thread(target=self._toggle_phone, daemon=True).start()

    def _toggle_phone(self):
        s = self.ctl.settings
        if s.lan:
            s.lan = False
        else:
            if not auth_mod.has_pin(self.ctl.pin_path):
                pin = self.ui.ask_pin()
                if not pin:
                    return
                auth_mod.set_pin(self.ctl.pin_path, pin)
            s.lan = True
        s.save()
        self._restart()
        if self.ctl.lan_active:
            self.ui.show_phone(lan_urls(self.ctl.port))
        self._refresh_menu()

    def show_phone(self, *_):
        self.ui.show_phone(lan_urls(self.ctl.port))

    def change_pin(self, *_):
        def f():
            pin = self.ui.ask_pin()
            if pin:
                auth_mod.set_pin(self.ctl.pin_path, pin)
                self._restart()  # eski oturumlar düşsün
                self.ui.info("PIN değiştirildi. Telefonda yeniden giriş yapmanız gerekecek.")

        threading.Thread(target=f, daemon=True).start()

    def change_folder(self, *_):
        def f():
            p = self.ui.ask_folder(self.ctl.settings.folder)
            if p and p != self.ctl.settings.folder:
                self.ctl.settings.folder = p
                self.ctl.settings.save()
                self._rescan()

        threading.Thread(target=f, daemon=True).start()

    def toggle_autostart(self, *_):
        try:
            set_autostart(not os.path.exists(startup_link()), self.ico_path)
        except Exception as e:
            log.exception("Otomatik başlatma")
            self.ui.error(f"Ayar değiştirilemedi:\n{e}")
        self._refresh_menu()

    def quit(self, *_):
        self._set_status("Kapanıyor…")
        self.ctl.stop()
        self.ui.quit()
        self.icon.stop()

    # --- yardımcılar
    def _restart(self):
        self._set_status("Yeniden başlatılıyor…")
        try:
            self.ctl.restart()
            self._set_status("Hazır")
        except Exception as e:
            log.exception("Yeniden başlatma")
            self.ui.error(str(e))

    def _set_status(self, s: str):
        self.status = s
        if self.icon:
            self.icon.title = f"{APP_NAME} — {s}"[:120]
            self._refresh_menu()

    def _notify(self, text: str):
        try:
            self.icon.notify(text, APP_NAME)
        except Exception:
            pass

    def _refresh_menu(self):
        try:
            self.icon.update_menu()
        except Exception:
            pass

    def _menu(self):
        import pystray
        from pystray import MenuItem as I

        win = sys.platform == "win32"
        return pystray.Menu(
            I(lambda _: self.status, None, enabled=False),
            pystray.Menu.SEPARATOR,
            I("Aç", self.open, default=True),
            I("Yeni dosyaları tara", self.rescan),
            pystray.Menu.SEPARATOR,
            I("Telefon erişimi", self.toggle_phone, checked=lambda _: self.ctl.settings.lan),
            I("Telefonla bağlan (QR)", self.show_phone, visible=lambda _: self.ctl.lan_active),
            I("PIN'i değiştir", self.change_pin, visible=lambda _: self.ctl.lan_active),
            pystray.Menu.SEPARATOR,
            I("Access klasörünü değiştir…", self.change_folder),
            I("Windows açılışında başlat", self.toggle_autostart,
              checked=lambda _: os.path.exists(startup_link()), visible=win),
            pystray.Menu.SEPARATOR,
            I("Çıkış", self.quit),
        )

    def _boot(self, icon):
        icon.visible = True
        try:
            self.ctl.start()  # önce sunucu: tarayıcı hemen açılır, tarama arkada sürer
        except Exception as e:
            log.exception("Açılış hatası")
            self.ui.error(f"Program başlatılamadı:\n\n{e}\n\nAyrıntı: {log_path()}")
            self.quit()
            return
        if self.open_browser:
            self.open()
        else:
            self._notify("Program hazır. Açmak için tepsideki simgeye çift tıklayın.")
        self._rescan(announce=False)
        r = self.ctl.last_scan
        if r and r["imported"]:
            self._notify(f"{r['imported']} yeni Access dosyası içeri alındı.")

    def run(self):
        import pystray

        self.icon = pystray.Icon("HastaGecmisi", icon_image(64), f"{APP_NAME} — {self.status}", self._menu())
        self.icon.run(setup=self._boot)


# ---------------------------------------------------------------- giriş noktası

def data_dir() -> str:
    return os.path.dirname(default_db())


def log_path() -> str:
    return os.path.join(data_dir(), "baslatici.log")


def _setup_logging() -> None:
    os.makedirs(data_dir(), exist_ok=True)
    h = logging.FileHandler(log_path(), encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.addHandler(h)
    root.setLevel(logging.INFO)
    if sys.stdout is None or sys.stderr is None:  # pythonw: konsol yok; yazılanlar kaybolmasın, çökmesin
        stream = open(log_path(), "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or stream
        sys.stderr = sys.stderr or stream


def install() -> int:
    """Kurulum: simge ve masaüstü kısayolu."""
    ico = write_ico(os.path.join(data_dir(), "HastaGecmisi.ico"))
    make_shortcut("Desktop", ico)
    print(f"Masaüstüne '{APP_NAME}' kısayolu eklendi.")
    return 0


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if "--kurulum" in argv:
        return install()
    background = "--arkaplan" in argv
    _setup_logging()

    lock = SingleInstance(os.path.join(data_dir(), "baslatici.kilit"))
    if not lock.acquire():  # ikinci çift tıklama: açık olanı göster
        for _ in range(60):
            if running_here():
                if not background:
                    webbrowser.open(f"http://127.0.0.1:{PORT}")
                return 0
            time.sleep(0.5)
        return 0

    ui = UI()
    try:
        if running_here():  # eski baslat.bat penceresi açık kalmış olabilir
            ui.info("Program başka bir pencerede zaten çalışıyor (eski siyah pencere olabilir).\n"
                    "O pencereyi kapatıp tekrar deneyin.")
            webbrowser.open(f"http://127.0.0.1:{PORT}")
            return 0
        settings = Settings(os.path.join(data_dir(), "ayarlar.json"))
        settings.migrate_from(os.path.join(ROOT, "klasor.txt"))
        if not settings.folder or not os.path.isdir(settings.folder):
            if settings.folder:
                ui.info(f"Kayıtlı Access klasörü bulunamadı:\n{settings.folder}\n\nLütfen yeniden seçin.")
            else:
                ui.info("Hoş geldiniz.\n\nAccess dosyalarınızın (.accdb / .mdb) bulunduğu klasörü seçin. "
                        "Program bu dosyaları yalnızca okur, değiştirmez.")
            p = ui.ask_folder(settings.folder)
            if not p:
                return 0
            settings.folder = p
            settings.save()

        from .access_mapping import make_reader

        ico = os.path.join(data_dir(), "HastaGecmisi.ico")
        if not os.path.exists(ico):
            write_ico(ico)
        ctl = Controller(settings, default_db(), make_reader("auto"))
        TrayApp(ctl, ui, ico, open_browser=not background).run()
        return 0
    except Exception as e:
        log.exception("Beklenmeyen hata")
        try:
            ui.error(f"Beklenmeyen hata:\n{e}\n\nAyrıntı: {log_path()}")
        except Exception:
            pass
        return 1
    finally:
        lock.release()


if __name__ == "__main__":
    sys.exit(main())
