"""Hasta sayfası verisi: özet kartı, zaman çizelgesi, envanter."""
from __future__ import annotations

import re
from collections import Counter

from .normalize import norm
from .dedupe import latest_per_ident
from .inventory import for_patient
from .matching import _display, patient_keys, row_key, similar_candidates

NA = "bilgi yok"
# Notlarda dondurma/embriyo ifadesi: serbest metin, adet ayrıştırılmaz; yalnızca uyarı verilir
_HINT = re.compile(r"dondur|donuk|donmu|vitrif|cryo|cozdur|cozul|embriyo|blast|straw|tank", re.I)


def timeline(conn, keys: set[str]) -> list[dict]:
    rows = []
    for r in conn.execute("SELECT c.*, f.path, f.mtime FROM cycle c JOIN source_file f ON f.id=c.file_id "
                          "ORDER BY COALESCE(c.cycle_date, c.month), c.id"):
        if row_key(r) in keys:
            d = dict(r)
            d["source"] = {"file": d.pop("path"), "ref": d["src_ref"]}
            rows.append(d)
    rows = latest_per_ident(rows, lambda c: c["ident"] or None, compare=())
    return [{k: (v if v not in (None, "") else None) for k, v in d.items()} for d in rows]


def patient_view(conn, key: str) -> dict:
    keys = patient_keys(conn, key)
    cycles = timeline(conn, keys)
    months = sorted(c["month"] for c in cycles if c["month"])
    inv = for_patient(conn, key)
    header = [f"{len(cycles)} tedavi" + (f" · ilk kayıt {months[0]} · son kayıt {months[-1]}" if months else "")]
    hint = [c for c in cycles if _HINT.search(norm(f"{c.get('notes') or ''} {c.get('notes_conf') or ''}"))]
    lines = list(inv["lines"])
    if hint:
        lines.append(f"Doğrulanmalı: {len(hint)} kayıtın notlarında embriyo/dondurma ifadesi geçiyor; "
                     "bu notlar envanter hesabına katılmadı, tedavi kartlarında okuyun.")
    for c in cycles:
        c["notes_hint"] = c in hint
    names = {}
    for side in ("f", "m"):
        c = Counter(" ".join(x.strip() for x in (r.get(f"{side}_first"), r.get(f"{side}_last")) if x and x.strip())
                    for r in cycles)
        c.pop("", None)
        fallback = key.split("|")[0 if side == "f" else 1] if "|" in key else ""
        names[side] = _display(c) or _display(Counter([fallback])) if (c or fallback) else None
    return {"key": key, "merged_keys": sorted(keys), "header": header,
            "female_name": names["f"], "male_name": names["m"], "cycles": cycles,
            "inventory": inv["inventory"], "inventory_lines": lines, "note": inv["note"],
            "similar": similar_candidates(conn, key), "na": NA}
