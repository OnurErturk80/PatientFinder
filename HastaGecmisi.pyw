"""Hasta Geçmişi: çift tıklayın (konsol penceresi açılmaz). Simgesi sistem tepsisinde görünür."""
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def _fatal(text: str) -> None:
    """Konsol olmadığından hatayı Windows uyarı penceresiyle göster ve dosyaya yaz."""
    try:
        with open(os.path.join(HERE, "baslatma_hatasi.txt"), "w", encoding="utf-8") as f:
            f.write(text)
    except OSError:
        pass
    msg = ("Hasta Geçmişi başlatılamadı.\n\nBileşenler eksik olabilir: KURULUM.bat dosyasını tekrar çalıştırın.\n\n"
           "Ayrıntı: program klasöründeki baslatma_hatasi.txt\n\n" + text[-600:])
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, msg, "Hasta Geçmişi", 0x10)
    else:
        print(msg, file=sys.stderr)


try:
    from hastagecmisi.launcher import main
except Exception:
    _fatal(traceback.format_exc())
    sys.exit(1)

sys.exit(main())
