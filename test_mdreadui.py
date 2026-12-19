"""Offscreen checks of the renderer and the viewer window.

    QT_QPA_PLATFORM=offscreen python3 -m unittest -v test_mdreadui
"""

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings, QUrl  # noqa: E402
from PySide6.QtGui import QColor, QFont, QTextCursor, QTextFrameFormat, QTextTable  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])

import mdreadui  # noqa: E402

# A file format on every platform, so that setUp can move the settings into a temporary folder.
mdreadui.SETTINGS_FORMAT = QSettings.Format.IniFormat
HERE = Path(__file__).parent
PT = 10.0
LIGHT = mdreadui.THEMES["light"]


def build(text, theme="light"):
    return mdreadui.Renderer(mdreadui.THEMES[theme], PT).build(text)


def format_at(doc, text, offset=0):
    """The character format at the first occurrence of text, plus offset."""
    found = doc.find(text)
    assert not found.isNull(), text
    cursor = QTextCursor(doc)
    cursor.setPosition(found.selectionStart() + offset + 1)
    return cursor.charFormat()


def color(fmt):
    return fmt.foreground().color().name()


def tables(doc):
    return [f for f in doc.rootFrame().childFrames() if isinstance(f, QTextTable)]


class RendererTest(unittest.TestCase):
    def test_source_characters_are_kept(self):
        source = "\n".join(line for line in (HERE / "sample.md").read_text().split("\n")
                           if not line.startswith("|"))
        self.assertEqual(build(source).toPlainText(), source)

    def test_heading(self):
        doc = build("# Title\n\n###### Small\n")
        hash_, title = format_at(doc, "# Title"), format_at(doc, "Title")
        self.assertEqual(color(hash_), LIGHT["marker"])
        self.assertEqual(color(title), LIGHT["text"])
        for fmt in (hash_, title):
            self.assertAlmostEqual(fmt.fontPointSize(), PT * 2.0)
            self.assertEqual(fmt.fontWeight(), QFont.Weight.Bold)
        self.assertAlmostEqual(format_at(doc, "Small").fontPointSize(), PT * 0.9)
        self.assertEqual(color(format_at(doc, "Small")), LIGHT["muted"])

    def test_setext_heading(self):
        doc = build("Title\n=====\n\nSub\n---\n")
        self.assertAlmostEqual(format_at(doc, "Title").fontPointSize(), PT * 2.0)
        self.assertAlmostEqual(format_at(doc, "Sub").fontPointSize(), PT * 1.6)
        self.assertEqual(color(format_at(doc, "=====")), LIGHT["marker"])

    def test_emphasis_includes_markers(self):
        doc = build("a **b** *c* ~~d~~ __e__ _f_ ***g***\n")
        for marker, text, check in (("**b", "b*", "fontWeight"), ("*c", "c*", "fontItalic"),
                                    ("~~d", "d~", "fontStrikeOut"), ("__e", "e_", "fontWeight"),
                                    ("_f", "f_", "fontItalic"), ("***g", "g*", "fontItalic")):
            m, t = format_at(doc, marker), format_at(doc, text)
            self.assertTrue(getattr(m, check)(), marker)
            self.assertTrue(getattr(t, check)(), text)
            self.assertEqual(color(m), LIGHT["marker"], marker)
            self.assertEqual(color(t), LIGHT["text"], text)
        self.assertEqual(format_at(doc, "g*").fontWeight(), QFont.Weight.Bold)

    def test_no_false_emphasis(self):
        doc = build("2 * 3 * 4, snake_case_name, path_to_ file and \\*star\\*\n")
        for text in ("3", "case", "to", "star"):
            fmt = format_at(doc, text)
            self.assertFalse(fmt.fontItalic(), text)
            self.assertNotEqual(fmt.fontWeight(), QFont.Weight.Bold, text)

    def test_code_block(self):
        doc = build("x\n\n```py\ncode **x**\n```\nafter\n")
        fmt = format_at(doc, "code")
        self.assertIn(mdreadui.Renderer(LIGHT, PT).mono, fmt.fontFamilies())
        self.assertNotEqual(format_at(doc, "x**").fontWeight(), QFont.Weight.Bold)
        self.assertEqual(color(format_at(doc, "```py")), LIGHT["marker"])
        frame = doc.find("code").currentFrame()
        self.assertEqual(frame.frameFormat().background().color().name(), LIGHT["code_bg"])
        self.assertIsNot(doc.find("after").currentFrame(), frame)

    def test_inline_code(self):
        doc = build("use `a*b*c` here\n")
        fmt = format_at(doc, "a*b")
        self.assertEqual(fmt.background().color().name(), LIGHT["inline_bg"])
        self.assertFalse(format_at(doc, "b*c").fontItalic())

    def test_table(self):
        doc = build("Before\n\n| A | B | C |\n|---|:-:|--:|\n| **x** | y | a \\| b |\n\nAfter\n")
        [table] = tables(doc)
        fmt = table.format()
        self.assertEqual(fmt.border(), 1)
        self.assertEqual(fmt.borderStyle(), QTextFrameFormat.BorderStyle.BorderStyle_Solid)
        self.assertEqual(fmt.borderBrush().color().name(), LIGHT["border"])
        self.assertEqual((table.rows(), table.columns()), (2, 3))
        self.assertEqual(table.cellAt(0, 0).format().background().color().name(), LIGHT["header_bg"])
        self.assertEqual(format_at(doc, "A").fontWeight(), QFont.Weight.Bold)

        def cell(r, c):
            return table.cellAt(r, c).firstCursorPosition().block()
        self.assertEqual(cell(1, 0).text(), "**x**")
        self.assertEqual(cell(1, 2).text(), "a \\| b")
        self.assertTrue(cell(1, 1).blockFormat().alignment() & mdreadui.Qt.AlignmentFlag.AlignHCenter)
        self.assertTrue(cell(1, 2).blockFormat().alignment() & mdreadui.Qt.AlignmentFlag.AlignRight)
        self.assertTrue(doc.toPlainText().endswith("After\n"))

    def test_links(self):
        doc = build("[text](http://a.example/x) ![img](pic.png) [refd][ref] [ref] <https://auto.example>"
                    " https://bare.example/y.\n\n[ref]: http://r.example \"Title\"\n")
        for text, href in (("text", "http://a.example/x"), ("(http://a", "http://a.example/x"),
                           ("img", "pic.png"), ("refd", "http://r.example"), ("ref] <", "http://r.example"),
                           ("auto", "https://auto.example"), ("bare", "https://bare.example/y"),
                           ("http://r.example", "http://r.example")):
            fmt = format_at(doc, text)
            self.assertTrue(fmt.isAnchor(), text)
            self.assertEqual(fmt.anchorHref(), href, text)
        self.assertFalse(format_at(doc, "y.", 1).isAnchor())
        self.assertTrue(format_at(doc, "text").fontUnderline())
        self.assertEqual(color(format_at(doc, "(http://a")), LIGHT["marker"])

    def test_link_colors(self):
        for theme in mdreadui.THEMES:
            self.assertEqual(color(format_at(build("[x](y)", theme), "x")), mdreadui.THEMES[theme]["link"])

    def test_themes_complete(self):
        self.assertEqual(list(mdreadui.THEME_NAMES), list(mdreadui.THEMES))
        for name, theme in mdreadui.THEMES.items():
            self.assertEqual(theme.keys(), LIGHT.keys(), name)
            for key, value in theme.items():
                self.assertTrue(QColor.isValidColorName(value), f"{name}.{key}")

    def test_font_family(self):
        doc = mdreadui.Renderer(LIGHT, PT, family="Some Family").build("# Head\n\ntext `code`\n")
        self.assertEqual(doc.defaultFont().family(), "Some Family")
        self.assertIn(mdreadui.Renderer(LIGHT, PT).mono, format_at(doc, "code").fontFamilies())

    def test_smoothing(self):
        source = "# Head\n\ntext\n\n```\ncode\n```\n\n| A |\n|---|\n| cell |\n"
        grey = mdreadui.QFont.StyleStrategy.NoSubpixelAntialias
        doc = mdreadui.Renderer(LIGHT, PT, strategy=grey).build(source)
        self.assertEqual(doc.defaultFont().styleStrategy(), grey)
        for text in ("Head", "text", "code", "cell"):
            self.assertEqual(format_at(doc, text).fontStyleStrategy(), grey, text)
        plain = build(source)
        self.assertFalse(format_at(plain, "text").hasProperty(mdreadui.QTextCharFormat.Property.FontStyleStrategy))

    def test_heading_anchors(self):
        doc = build("## Hello, *World*!\n\n## Hello, World!\n")
        names = [doc.findBlockByNumber(n).begin().fragment().charFormat().anchorNames() for n in (0, 2)]
        self.assertEqual(names, [["hello-world"], ["hello-world-1"]])


class ViewerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)  # cleanups run last first, so this one after the viewers'
        self.dir = Path(tmp.name)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(self.dir / "settings"))
        self.file = self.dir / "doc.md"
        self.file.write_text("".join(f"Line {n} with a needle\n" if n % 100 == 0 else f"Line {n}\n"
                                     for n in range(400)))

    def viewer(self, path=None):
        v = mdreadui.Viewer(path)
        v.resize(800, 600)
        v.show()
        app.processEvents()
        self.addCleanup(v.deleteLater)
        # Written now: QSettings writes on a later event, which would make the deleted folder again.
        self.addCleanup(v.settings.sync)
        return v

    def test_reload_keeps_scroll(self):
        v = self.viewer(self.file)
        bar = v.view.verticalScrollBar()
        bar.setValue(1500)
        with self.file.open("a") as f:
            f.write("New last line\n")
        v.reload()
        app.processEvents()
        self.assertEqual(bar.value(), 1500)
        self.assertIn("New last line", v.doc.toPlainText())

    def test_zoom_keeps_top_text(self):
        v = self.viewer(self.file)
        v.view.verticalScrollBar().setValue(3000)
        block = v.doc.findBlock(v.top_position()).blockNumber()
        v.zoom_by(3)
        app.processEvents()
        self.assertGreater(v.zoom, 1.3)
        self.assertLessEqual(abs(v.doc.findBlock(v.top_position()).blockNumber() - block), 1)

    def settings(self):
        return mdreadui.open_settings()

    def test_theme_switch(self):
        self.settings().setValue("dark", True)
        v = self.viewer(self.file)
        self.assertEqual(v.theme, "dark")  # the old setting carries over
        v.set_theme("sepia")
        self.assertEqual(v.view.palette().color(mdreadui.QPalette.ColorRole.Base).name(),
                         mdreadui.THEMES["sepia"]["bg"])
        self.assertTrue(v.theme_actions["sepia"].isChecked())
        v.close()
        settings = self.settings()
        self.assertEqual(settings.value("theme"), "sepia")
        self.assertFalse(settings.contains("dark"))
        self.assertEqual(self.viewer(self.file).theme, "sepia")

    def test_theme_cycle(self):
        v = self.viewer(self.file)
        keys = list(mdreadui.THEMES)
        start = keys.index(v.theme)
        [next_style] = [a for a in v.actions() if a.shortcut().toString() == "Ctrl+T"]
        next_style.trigger()
        self.assertEqual(v.theme, keys[(start + 1) % len(keys)])
        self.assertTrue(v.theme_actions[v.theme].isChecked())
        self.assertEqual(sum(a.isChecked() for a in v.theme_actions.values()), 1)
        for _ in keys:
            v.cycle_theme(-1)
        self.assertEqual(v.theme, keys[(start + 1) % len(keys)])

    def test_font_and_smoothing(self):
        v = self.viewer(self.file)
        self.assertIn("system", v.fonts)
        self.assertIn("mono", v.fonts)
        for key, (label, family) in v.fonts.items():
            # The desktop's own fonts can be fontconfig aliases such as "monospace", which hasFamily knows only
            # when fontconfig's first choice for them is installed.
            if key not in ("system", "mono"):
                self.assertTrue(mdreadui.QFontDatabase.hasFamily(family), label)
        key = next(k for k in v.fonts if k != "system")
        v.font_actions[key].trigger()
        self.assertEqual(v.doc.defaultFont().family(), v.fonts[key][1])
        v.smoothing_actions["grey"].trigger()
        self.assertEqual(v.doc.defaultFont().styleStrategy(), mdreadui.QFont.StyleStrategy.NoSubpixelAntialias)
        v.close()
        self.assertEqual((self.settings().value("font"), self.settings().value("smoothing")), (key, "grey"))

    def test_find(self):
        v = self.viewer(self.file)
        v.open_find()
        v.find_edit.setText("NEEDLE")
        self.assertEqual(v.find_label.text(), "1/4")
        v.find_step(1)
        self.assertEqual(v.find_label.text(), "2/4")
        v.find_step(-1)
        v.find_step(-1)
        self.assertEqual(v.find_label.text(), "4/4")
        self.assertEqual(len(v.view.extraSelections()), 4)
        v.reload()
        self.assertEqual(v.find_label.text(), "4/4")
        v.close_find()
        self.assertEqual(v.view.extraSelections(), [])

    def test_app_icon(self):
        icon = mdreadui.app_icon()
        self.assertEqual({s.width() for s in icon.availableSizes()}, {16, 22, 24, 32, 48, 64, 128, 256})
        for size in (16, 256):
            image = icon.pixmap(size).toImage()
            self.assertEqual(image.width(), size)
            self.assertEqual(image.pixelColor(size // 2, size // 2).alpha(), 255, size)
            self.assertEqual(image.pixelColor(0, 0).alpha(), 0, size)  # outside the rounded corner

    def test_missing_file(self):
        v = self.viewer(self.dir / "missing.md")
        self.assertIn("Cannot open", v.doc.toPlainText())

    def test_no_file_shows_hint(self):
        self.assertIn("Ctrl+O", self.viewer().doc.toPlainText())

    def test_local_markdown_link_opens_in_window(self):
        other = self.dir / "other.md"
        other.write_text("# Other\n")
        v = self.viewer(self.file)
        v.follow(QUrl("other.md#other"))
        self.assertEqual(v.path, other)
        self.assertIn("# Other", v.doc.toPlainText())


if __name__ == "__main__":
    unittest.main()
