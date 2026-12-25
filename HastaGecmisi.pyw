"""Hasta Geçmişi: çift tıklayın (konsol penceresi açılmaz). Simgesi sistem tepsisinde görünür."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from hastagecmisi.launcher import main  # noqa: E402

sys.exit(main())
