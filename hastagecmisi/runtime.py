"""Komut satırı ve masaüstü başlatıcısının ortak parçaları."""
from __future__ import annotations

import os
import socket

from . import db


def default_db() -> str:
    pd = os.environ.get("PROGRAMDATA")
    if pd:
        return os.path.join(pd, "HastaGecmisi", "index.sqlite")
    return os.path.join(os.path.expanduser("~/.hastagecmisi"), "index.sqlite")


def lan_urls(port: int) -> list[str]:
    """Telefonun açacağı adresler; IP adresi önce (telefonlar bilgisayar adını çoğu zaman çözemez)."""
    urls = []
    try:  # UDP 'bağlantı' paket göndermez; yalnızca yerel IP'yi öğrenir
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            urls.append(f"http://{s.getsockname()[0]}:{port}")
    except OSError:
        pass
    urls.append(f"http://{socket.gethostname()}:{port}")
    return urls


def scan_summary(conn, folder: str, reader, progress=None) -> dict:
    res = db.scan_folder(conn, folder, reader, progress=progress)
    out = {"imported": 0, "skipped": 0, "removed": 0, "failed": []}
    for p, st in res.items():
        if st.startswith("failed"):
            out["failed"].append(f"{os.path.relpath(p, folder)}: {st}")
        else:
            out[st] += 1
    return out
