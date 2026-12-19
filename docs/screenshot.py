"""Renders docs/screenshot.png, the README's picture, from docs/screenshot.md.

    python3 docs/screenshot.py

Offscreen, in the dark colour style, through KDE's platform theme with the Breeze style, Breeze Dark colours and
icons, which the Qt that PySide6 uses must have. A config folder of its own holds those settings, so the desktop's
own stay out.
"""
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
with tempfile.TemporaryDirectory() as tmp:
    colours = Path("/usr/share/color-schemes/BreezeDark.colors").read_text()
    Path(tmp, "kdeglobals").write_text("[General]\nColorScheme=BreezeDark\n\n[Icons]\nTheme=breeze-dark\n\n" + colours)
    os.environ.update(QT_QPA_PLATFORM="offscreen", QT_QPA_PLATFORMTHEME="kde", XDG_CONFIG_HOME=tmp)
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication

    app = QApplication([])
    app.setStyle("Breeze")
    import mdreadui

    mdreadui.SETTINGS_FORMAT = QSettings.Format.IniFormat
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, tmp)
    view = mdreadui.Viewer(HERE / "screenshot.md")
    view.set_theme("dark")
    view.resize(860, 720)
    view.show()
    for _ in range(5):
        app.processEvents()
    view.grab().save(str(HERE / "screenshot.png"))
    view.settings.sync()
