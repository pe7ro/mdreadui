#!/usr/bin/env python3
# Copyright (C) 2026 pe7ro
# SPDX-License-Identifier: GPL-3.0-or-later
"""Markdown viewer that keeps the Markdown characters and styles them.

Every source line is shown as one line, with its characters unchanged: `#` stays before a heading, `**` around bold
text, the fences around code. Only tables are redrawn, as bordered tables.

    mdreadui [FILE...]
"""

import re
import sys
import time
from pathlib import Path

from PySide6.QtCore import QByteArray, QPoint, QSettings, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (QAction, QActionGroup, QColor, QDesktopServices, QFont, QFontDatabase, QGuiApplication,
                           QIcon, QImage, QKeySequence, QPainter, QPalette, QPixmap, QShortcut, QTextBlockFormat,
                           QTextCharFormat, QTextCursor, QTextDocument, QTextFrameFormat, QTextTableFormat)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QApplication, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMenu,
                               QTextBrowser, QTextEdit, QToolButton, QVBoxLayout, QWidget)

# Colour styles, in menu order. Every style has the same keys.
THEMES = {
    "light": dict(bg="#ffffff", text="#1f2328", muted="#59636e", marker="#8c959f", accent="#bc4c00",
                  link="#0969da", code_bg="#f6f8fa", inline_bg="#eaedf0", border="#c8d1da", header_bg="#eef1f4",
                  find="#fff1a8", find_current="#ffb84d"),
    "dark": dict(bg="#0d1117", text="#e6edf3", muted="#9198a1", marker="#6e7681", accent="#f0883e",
                 link="#4493f8", code_bg="#161b22", inline_bg="#262c36", border="#3d444d", header_bg="#1c2128",
                 find="#5c4a00", find_current="#9e6a03"),
    "sepia": dict(bg="#f4ecd8", text="#433422", muted="#6e5c47", marker="#9c8b73", accent="#a3480c",
                  link="#2b6390", code_bg="#ebe1c8", inline_bg="#e3d6b8", border="#cbb995", header_bg="#e9dcc0",
                  find="#f5d76e", find_current="#e9a23b"),
    "sage": dict(bg="#dfe8d6", text="#283528", muted="#526150", marker="#83937e", accent="#8f4f10",
                 link="#235b85", code_bg="#d4dfca", inline_bg="#c9d6bd", border="#afc0a3", header_bg="#d0dcc4",
                 find="#efe08a", find_current="#e3ad4c"),
    "night": dict(bg="#1c1a17", text="#d4c4a8", muted="#a09480", marker="#6f665a", accent="#e09450",
                  link="#86a9c9", code_bg="#25221e", inline_bg="#312d27", border="#4a443b", header_bg="#2b2722",
                  find="#574515", find_current="#8a6512"),
    # Low contrast on purpose: the body text is 4.8:1 against the background. A darker orange falls below 4:1.
    "ember": dict(bg="#333333", text="#d98e44", muted="#a8875f", marker="#7d6f62", accent="#c4a25a",
                  link="#8ea8a4", code_bg="#2c2c2c", inline_bg="#424242", border="#555555", header_bg="#3d3d3d",
                  find="#2e4a48", find_current="#3f6b67"),
}
THEME_NAMES = {"light": "Light", "dark": "Dark", "sepia": "Sepia", "sage": "Sage", "night": "Warm dark",
               "ember": "Dim amber"}
# Body fonts: (key, label, families tried in order). None is the desktop's font, "mono" its fixed font. Code is
# always in the fixed font.
FONTS = (
    ("system", "System", None),
    ("serif", "Serif", ("Noto Serif", "Liberation Serif", "STIX Two Text")),
    ("open-sans", "Open Sans", ("Open Sans",)),
    ("liberation-sans", "Liberation Sans", ("Liberation Sans",)),
    ("mono", "Monospace", "mono"),
)
# Text smoothing: (label, font style strategy). The desktop's own setting may draw subpixel (coloured) edges.
SMOOTHING = {
    "system": ("System default", None),
    "grey": ("Greyscale (no colour fringes)", QFont.StyleStrategy.NoSubpixelAntialias),
    "off": ("Off", QFont.StyleStrategy.NoAntialias),
}
HEADING_SCALE = (2.0, 1.6, 1.3, 1.15, 1.0, 0.9)
MD_SUFFIXES = {".md", ".markdown", ".mdown", ".mkd"}
FILE_FILTER = "Markdown (*.md *.markdown *.mdown *.mkd *.txt);;All files (*)"
HINT = "# mdreadui\n\nOpen a file with **Ctrl+O**, or drop one on this window.\n"
ZOOM_MIN, ZOOM_MAX, ZOOM_STEP = 0.5, 3.0, 1.1
# The native format is a file on Linux but the registry on Windows and a property list on macOS, which
# QSettings.setPath cannot move; the tests switch to IniFormat to keep their settings in a temporary folder.
SETTINGS_FORMAT = QSettings.Format.NativeFormat
PROPORTIONAL = QTextBlockFormat.LineHeightTypes.ProportionalHeight.value

# Block syntax, matched one source line at a time.
ATX = re.compile(r"^( {0,3}#{1,6})(?=\s|$)(.*)$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
SETEXT = re.compile(r"^ {0,3}(=+|-+)\s*$")
HR = re.compile(r"^ {0,3}([-*_])(\s*\1){2,}\s*$")
QUOTE = re.compile(r"^(?: {0,3}> ?)+")
LIST = re.compile(r"^(\s*)([-*+]|\d{1,9}[.)])( +|\t|$)(\[[ xX]\](?= |$))?")
TABLE_DELIM = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
REF_DEF = re.compile(r"^( {0,3}\[([^\]]+)\]:\s*)(<[^>]*>|\S+)(.*)$")

# Inline syntax. The patterns after CODE_SPAN run on a copy of the line in which characters already claimed by an
# earlier match are replaced by "\0", so a URL's underscores are not read as emphasis, and so on.
CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")
ESCAPE = re.compile(r"\\[!-/:-@\[-`{-~]")
LINK = re.compile(r"!?\[([^\]]*)\]\(\s*(<[^>]*>|[^\s)]*)(?:\s+(?:\"[^\"]*\"|'[^']*'))?\s*\)")
REF_LINK = re.compile(r"!?\[([^\]\0]+)\](?:\[([^\]\0]*)\])?(?![(:])")
AUTOLINK = re.compile(r"<((?:https?|ftp)://[^>\s]+|mailto:[^>\s]+)>")
BARE_URL = re.compile(r"(?<![\w/.@])(?:https?://|www\.)[^\s<>\0]*[^\s<>\0.,;:!?'\")\]*_]")
EMPHASIS = (
    (re.compile(r"(\*\*\*)(?=\S)(.+?)(?<=\S)(\*\*\*)"), "bi"),
    (re.compile(r"(\*\*)(?=\S)(.+?)(?<=\S)(\*\*)"), "b"),
    (re.compile(r"(?<!\w)(__)(?=\S)(.+?)(?<=\S)(__)(?!\w)"), "b"),
    (re.compile(r"(\*)(?=[^\s*])(.+?)(?<=[^\s*])(\*)"), "i"),
    (re.compile(r"(?<!\w)(_)(?=\S)(.+?)(?<=\S)(_)(?!\w)"), "i"),
    (re.compile(r"(~~)(?=\S)(.+?)(?<=\S)(~~)"), "s"),
)

# Character attributes of a run.
BOLD, ITALIC, STRIKE, CODE, MARK, LINKED, MONO, ACCENT = (1 << k for k in range(8))
EMPHASIS_BITS = {"b": BOLD, "i": ITALIC, "s": STRIKE, "bi": BOLD | ITALIC}


def ref_key(label):
    return " ".join(label.split()).lower()


def slugify(text):
    """GitHub's heading anchor: the text without Markdown characters, lower case, spaces as hyphens."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"[*`~]", "", text).strip().lower()
    return re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", text))


def inline_runs(text, refs=None):
    """Split a line into runs [(text, attribute bits, href or None)] that share one format."""
    n = len(text)
    bits, href, free = [0] * n, [None] * n, [True] * n

    def mark(a, b, flag, url=None, claim=True):
        for k in range(a, b):
            bits[k] |= flag
            if url is not None:
                href[k] = url
            if claim:
                free[k] = False

    def masked():
        return "".join(c if f else "\0" for c, f in zip(text, free))

    def link(a, b, ta, tb, url):
        mark(a, ta, MARK, url)
        mark(ta, tb, LINKED, url, claim=False)
        mark(tb, b, MARK, url)

    for m in CODE_SPAN.finditer(text):
        a, b, d = m.start(), m.end(), len(m.group(1))
        mark(a, b, CODE)
        mark(a, a + d, MARK)
        mark(b - d, b, MARK)
    for m in ESCAPE.finditer(masked()):
        mark(m.start(), m.start() + 1, MARK)
        mark(m.start() + 1, m.end(), 0)
    for m in LINK.finditer(masked()):
        link(m.start(), m.end(), *m.span(1), m.group(2).strip("<>"))
    if refs:
        for m in REF_LINK.finditer(masked()):
            url = refs.get(ref_key(m.group(2) or m.group(1)))
            if url is not None:
                link(m.start(), m.end(), *m.span(1), url)
    for m in AUTOLINK.finditer(masked()):
        link(m.start(), m.end(), *m.span(1), m.group(1))
    for m in BARE_URL.finditer(masked()):
        url = m.group()
        link(m.start(), m.end(), m.start(), m.end(), url if "://" in url else "http://" + url)
    for rx, kind in EMPHASIS:
        for m in rx.finditer(masked()):
            mark(m.start(), m.end(), EMPHASIS_BITS[kind], claim=False)
            mark(m.start(), m.end(1), MARK)
            mark(m.start(3), m.end(), MARK)

    runs = []
    for k, ch in enumerate(text):
        if runs and runs[-1][1] == bits[k] and runs[-1][2] == href[k]:
            runs[-1][0] += ch
        else:
            runs.append([ch, bits[k], href[k]])
    return [tuple(r) for r in runs]


def font_choices():
    """The body fonts that are installed: {key: (menu label, family)}, in menu order."""
    found = {}
    for key, label, candidates in FONTS:
        if candidates is None:
            family = QApplication.font().family()
        elif candidates == "mono":
            family = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont).family()
        else:
            family = next((f for f in candidates if QFontDatabase.hasFamily(f)), None)
        if family:
            found[key] = (label if label == family else f"{label} ({family})", family)
    return found


def open_settings():
    return QSettings(SETTINGS_FORMAT, QSettings.Scope.UserScope, "mdreadui", "mdreadui")


def split_row(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", s)]


def cell_alignment(delim):
    left, right = delim.startswith(":"), delim.endswith(":")
    if left and right:
        return Qt.AlignmentFlag.AlignHCenter
    return Qt.AlignmentFlag.AlignRight if right else Qt.AlignmentFlag.AlignLeft


class Renderer:
    """Builds a QTextDocument from Markdown source, one block per source line."""

    def __init__(self, theme, point_size, family=None, strategy=None):
        """family is the body font (default: the desktop's); strategy a QFont.StyleStrategy for all text, or None."""
        self.t = {k: QColor(v) for k, v in theme.items()}
        self.pt = point_size
        self.family = family or QApplication.font().family()
        self.strategy = strategy
        self.mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont).family()

    def build(self, text):
        lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        refs = {}
        for line in lines:
            if m := REF_DEF.match(line):
                refs.setdefault(ref_key(m.group(2)), m.group(3).strip("<>"))

        doc = QTextDocument()
        doc.setUndoRedoEnabled(False)
        doc.setDocumentMargin(24)
        font = QFont(self.family, round(self.pt))
        if self.strategy is not None:
            font.setStyleStrategy(self.strategy)
        doc.setDefaultFont(font)
        self.cur = QTextCursor(doc)
        self.reuse = True  # the cursor's block is empty and unused: fill it instead of adding one
        self.slugs = {}

        fence, i = None, 0
        while i < len(lines):
            line = lines[i]
            nxt = lines[i + 1] if i + 1 < len(lines) else None
            if fence:
                closing = FENCE.match(line)
                if closing and closing.group(1)[0] == fence[0] and len(closing.group(1)) >= len(fence) \
                        and not line[closing.end():].strip():
                    fence = None
                self.code_line(line, marker=fence is None)
                if fence is None:
                    self.end_frame()
            elif m := FENCE.match(line):
                fence = m.group(1)
                self.code_frame()
                self.code_line(line, marker=True)
            elif m := ATX.match(line):
                self.heading(len(m.group(1).strip()), [(m.group(1), MARK, None)], m.group(2), refs)
            elif nxt is not None and "|" in line and "|" in nxt and TABLE_DELIM.match(nxt):
                j = i + 2
                while j < len(lines) and "|" in lines[j] and lines[j].strip():
                    j += 1
                self.table(line, nxt, lines[i + 2:j], refs)
                i = j
                continue
            elif HR.match(line):
                self.line([(line, MARK, None)])
            elif nxt is not None and line.strip() and SETEXT.match(nxt) \
                    and not (LIST.match(line) or QUOTE.match(line) or REF_DEF.match(line)):
                self.heading(1 if nxt.strip()[0] == "=" else 2, [], line, refs)
                self.line([(nxt, MARK, None)])
                i += 2
                continue
            elif m := QUOTE.match(line):
                self.line([(m.group(), MARK, None)] + inline_runs(line[m.end():], refs), self.text_format("muted"))
            elif m := LIST.match(line):
                prefix = [(m.group(1), MONO, None), (m.group(2), ACCENT, None), (m.group(3), 0, None)]
                if m.group(4):
                    prefix.append((m.group(4), ACCENT | MONO, None))
                self.line([r for r in prefix if r[0]] + inline_runs(line[m.end():], refs))
            elif m := REF_DEF.match(line):
                url = m.group(3).strip("<>")
                self.line([(m.group(1), MARK, None), (m.group(3), LINKED, url), (m.group(4), MARK, None)])
            else:
                indent = len(line) - len(line.lstrip())
                self.line(([(line[:indent], MONO, None)] if indent else []) + inline_runs(line[indent:], refs))
            i += 1
        return doc

    # Formats

    def text_format(self, color="text", size=None):
        """The base of every character format in the document."""
        f = QTextCharFormat()
        f.setFontPointSize(size or self.pt)
        f.setForeground(self.t[color])
        if self.strategy is not None:
            f.setFontStyleStrategy(self.strategy)
        return f

    def char_format(self, base, bits, href):
        f = QTextCharFormat(base)
        if bits & BOLD:
            f.setFontWeight(QFont.Weight.Bold)
        if bits & ITALIC:
            f.setFontItalic(True)
        if bits & STRIKE:
            f.setFontStrikeOut(True)
        if bits & (CODE | MONO):
            f.setFontFamilies([self.mono])
        if bits & CODE:
            f.setFontPointSize(base.fontPointSize() * 0.9)
            f.setBackground(self.t["inline_bg"])
        if href is not None:
            f.setAnchor(True)
            f.setAnchorHref(href)
        if bits & LINKED:
            f.setForeground(self.t["link"])
            f.setFontUnderline(True)
        if bits & ACCENT:
            f.setForeground(self.t["accent"])
        if bits & MARK:
            f.setForeground(self.t["marker"])
        return f

    def block_format(self, line_height=130):
        f = QTextBlockFormat()
        f.setLineHeight(line_height, PROPORTIONAL)
        return f

    # Blocks

    def new_block(self, block_format, char_format):
        if self.reuse:
            self.cur.setBlockFormat(block_format)
            self.cur.setBlockCharFormat(char_format)
            self.reuse = False
        else:
            self.cur.insertBlock(block_format, char_format)

    def put(self, cursor, runs, base, anchor=None):
        for k, (s, bits, href) in enumerate(runs):
            f = self.char_format(base, bits, href)
            if anchor and k == 0:
                f.setAnchor(True)
                f.setAnchorNames([anchor])
            cursor.insertText(s, f)

    def line(self, runs, base=None, block_format=None):
        base = base or self.text_format()
        self.new_block(block_format or self.block_format(), base)
        self.put(self.cur, runs, base)

    def heading(self, level, prefix, rest, refs):
        size = self.pt * HEADING_SCALE[level - 1]
        base = self.text_format("muted" if level == 6 else "text", size)
        base.setFontWeight(QFont.Weight.Bold)
        bf = self.block_format(115)
        bf.setTopMargin(round(size * 0.5))
        bf.setBottomMargin(round(size * 0.2))
        slug = slugify(rest)
        count = self.slugs.get(slug, 0)
        self.slugs[slug] = count + 1
        self.new_block(bf, base)
        self.put(self.cur, prefix + inline_runs(rest, refs), base, anchor=f"{slug}-{count}" if count else slug)

    def code_frame(self):
        # Like a table, a frame goes after the cursor's block and gets an empty block after it.
        ff = QTextFrameFormat()
        ff.setBackground(self.t["code_bg"])
        ff.setPadding(round(self.pt * 0.8))
        ff.setTopMargin(4)
        ff.setBottomMargin(4)
        self.cur.insertFrame(ff)
        self.reuse = True

    def end_frame(self):
        self.cur.movePosition(QTextCursor.MoveOperation.End)
        self.reuse = True

    def code_line(self, text, marker=False):
        base = self.text_format("marker" if marker else "text", self.pt * 0.9)
        base.setFontFamilies([self.mono])
        self.new_block(self.block_format(100), base)
        if text:
            self.cur.insertText(text, base)

    def table(self, head, delim, body, refs):
        aligns = [cell_alignment(c) for c in split_row(delim)]
        rows = [split_row(head)] + [split_row(r) for r in body]
        tf = QTextTableFormat()
        tf.setBorder(1)
        tf.setBorderStyle(QTextFrameFormat.BorderStyle.BorderStyle_Solid)
        tf.setBorderBrush(self.t["border"])
        tf.setBorderCollapse(True)
        tf.setCellSpacing(0)
        tf.setCellPadding(round(self.pt * 0.6))
        tf.setHeaderRowCount(1)
        tf.setTopMargin(4)
        tf.setBottomMargin(4)
        # A table goes after the cursor's block, and Qt adds an empty block after it, which the next line fills.
        table = self.cur.insertTable(len(rows), len(aligns), tf)
        for r, row in enumerate(rows):
            base = self.text_format()
            if r == 0:
                base.setFontWeight(QFont.Weight.Bold)
            for c, align in enumerate(aligns):
                cell = table.cellAt(r, c)
                if r == 0:
                    cf = cell.format().toTableCellFormat()
                    cf.setBackground(self.t["header_bg"])
                    cell.setFormat(cf)
                cursor = cell.firstCursorPosition()
                bf = self.block_format(120)
                bf.setAlignment(align)
                cursor.setBlockFormat(bf)
                self.put(cursor, inline_runs(row[c], refs) if c < len(row) else [], base)
        self.end_frame()


class Browser(QTextBrowser):
    """The document view; Ctrl+wheel zooms the viewer instead of only the default font."""

    zoom_steps = Signal(int)

    def __init__(self):
        super().__init__()
        self._wheel = 0

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self._wheel += event.angleDelta().y()
            while abs(self._wheel) >= 120:
                step = 1 if self._wheel > 0 else -1
                self._wheel -= 120 * step
                self.zoom_steps.emit(step)
            event.accept()
        else:
            super().wheelEvent(event)


class Viewer(QMainWindow):
    def __init__(self, path=None):
        super().__init__()
        self.settings = open_settings()
        self.theme = self.settings.value("theme", "", type=str)
        if self.theme not in THEMES:
            if self.settings.contains("dark"):  # the setting before there were more than two styles
                dark = self.settings.value("dark", type=bool)
            else:
                dark = QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
            self.theme = "dark" if dark else "light"
        self.fonts = font_choices()
        self.font_key = self.settings.value("font", "system", type=str)
        if self.font_key not in self.fonts:
            self.font_key = "system"
        self.smoothing = self.settings.value("smoothing", "system", type=str)
        if self.smoothing not in SMOOTHING:
            self.smoothing = "system"
        self.zoom = min(max(self.settings.value("zoom", 1.0, type=float), ZOOM_MIN), ZOOM_MAX)
        self.base_pt = max(QApplication.font().pointSizeF(), 9) * 1.1
        self.path, self.text, self.doc = None, HINT, None
        self.matches, self.current = [], -1

        self.view = Browser()
        self.view.setFrameShape(QFrame.Shape.NoFrame)
        self.view.setOpenLinks(False)
        self.view.setAcceptDrops(False)
        self.view.viewport().setAcceptDrops(False)
        self.view.anchorClicked.connect(self.follow)
        self.view.highlighted.connect(lambda url: self.statusBar().showMessage(url.toString()))
        self.view.zoom_steps.connect(self.zoom_by)
        self.setAcceptDrops(True)

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.view)
        layout.addWidget(self.make_find_bar())
        self.setCentralWidget(central)
        self.make_actions()
        self.statusBar()

        if not self.restoreGeometry(self.settings.value("geometry", b"")):
            self.resize(900, 1000)
        if path:
            self.open(path)
        else:
            self.render()

    # Setup

    def action(self, text, slot, keys=(), icon=None):
        a = QAction(text, self)
        if icon:
            a.setIcon(QIcon.fromTheme(icon))
        a.setShortcuts([QKeySequence(k) for k in keys])
        a.triggered.connect(slot)
        self.addAction(a)
        return a

    def make_actions(self):
        open_ = self.action("&Open…", self.open_dialog, ["Ctrl+O"], "document-open")
        reload = self.action("&Reload", self.reload, ["F5", "Ctrl+R"], "view-refresh")
        quit_ = self.action("&Quit", self.close, ["Ctrl+Q"], "application-exit")
        colours, self.theme_actions = self.choice_menu("&Colours", THEME_NAMES, self.theme, self.set_theme)
        colours.setIcon(QIcon.fromTheme("color-management"))
        colours.addSeparator()
        colours.addActions([self.action("&Next style", lambda: self.cycle_theme(1), ["Ctrl+T"]),
                            self.action("&Previous style", lambda: self.cycle_theme(-1), ["Ctrl+Shift+T"])])
        fonts, self.font_actions = self.choice_menu(
            "F&ont", {k: label for k, (label, _) in self.fonts.items()}, self.font_key, self.set_font)
        smoothing, self.smoothing_actions = self.choice_menu(
            "Text &smoothing", {k: label for k, (label, _) in SMOOTHING.items()}, self.smoothing, self.set_smoothing)
        zoom_in = self.action("Zoom &in", lambda: self.zoom_by(1), ["Ctrl+=", "Ctrl++"], "zoom-in")
        zoom_out = self.action("Zoom &out", lambda: self.zoom_by(-1), ["Ctrl+-"], "zoom-out")
        zoom_reset = self.action("&Reset zoom", self.zoom_reset, ["Ctrl+0"], "zoom-original")
        find = self.action("&Find…", self.open_find, ["Ctrl+F"], "edit-find")
        find_next = self.action("Find &next", lambda: self.find_step(1), ["F3"])
        find_prev = self.action("Find &previous", lambda: self.find_step(-1), ["Shift+F3"])

        menu = self.menuBar().addMenu("&File")
        menu.addActions([open_, reload])
        menu.addSeparator()
        menu.addAction(quit_)
        menu = self.menuBar().addMenu("&View")
        for sub in (colours, fonts, smoothing):
            menu.addMenu(sub)
        menu.addSeparator()
        menu.addActions([zoom_in, zoom_out, zoom_reset])
        menu.addSeparator()
        menu.addActions([find, find_next, find_prev])

        bar = self.addToolBar("Main")
        bar.setObjectName("main-toolbar")
        bar.setMovable(False)
        bar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        bar.addActions([open_, reload, colours.menuAction(), zoom_out, zoom_in, find])
        bar.widgetForAction(colours.menuAction()).setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)

    def choice_menu(self, title, labels, current, slot):
        """A submenu of exclusive choices {key: label}; returns it and its actions by key."""
        menu = QMenu(title, self)
        group = QActionGroup(menu)
        actions = {}
        for key, label in labels.items():
            a = menu.addAction(label)
            a.setCheckable(True)
            a.setChecked(key == current)
            a.triggered.connect(lambda checked=False, k=key: slot(k))
            group.addAction(a)
            actions[key] = a
        return menu, actions

    def make_find_bar(self):
        self.find_bar = QWidget()
        row = QHBoxLayout(self.find_bar)
        row.setContentsMargins(6, 4, 6, 4)
        self.find_edit = QLineEdit()
        self.find_edit.setPlaceholderText("Find")
        self.find_edit.setClearButtonEnabled(True)
        self.find_edit.textChanged.connect(lambda: self.find_all(jump=True))
        self.find_edit.returnPressed.connect(self.find_return)
        self.find_label = QLabel()
        row.addWidget(self.find_edit, 1)
        for text, tip, slot in (("▲", "Previous (Shift+Enter)", lambda: self.find_step(-1)),
                                ("▼", "Next (Enter)", lambda: self.find_step(1)),
                                ("✕", "Close (Esc)", self.close_find)):
            button = QToolButton()
            button.setText(text)
            button.setToolTip(tip)
            button.clicked.connect(slot)
            row.addWidget(button)
            if text == "▼":
                row.addWidget(self.find_label)
        QShortcut(QKeySequence(Qt.Key.Key_Escape), self.find_bar, self.close_find,
                  context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.find_bar.hide()
        return self.find_bar

    # Files

    def open_dialog(self):
        start = str(self.path.parent) if self.path else self.settings.value("dir", str(Path.home()))
        name, _ = QFileDialog.getOpenFileName(self, "Open Markdown file", start, FILE_FILTER)
        if name:
            self.open(name)

    def open(self, path, fragment=""):
        self.path = Path(path).absolute()
        self.settings.setValue("dir", str(self.path.parent))
        self.setWindowTitle(f"{self.path.name} — mdreadui")
        self.load()
        self.render()
        self.view.verticalScrollBar().setValue(0)
        if fragment:
            QTimer.singleShot(0, lambda: self.view.scrollToAnchor(fragment))

    def load(self):
        try:
            self.text = self.path.read_bytes().decode("utf-8-sig", errors="replace")
            return True
        except OSError as e:
            self.text = f"# Cannot open the file\n\n`{self.path}`\n\n{e.strerror or e}\n"
            return False

    def reload(self):
        if self.path:
            ok = self.load()
            self.render(keep="value")
            self.statusBar().showMessage(f"Reloaded at {time.strftime('%H:%M:%S')}" if ok else "Cannot read the file",
                                         4000)

    def follow(self, url):
        if not url.scheme() and not url.path() and url.hasFragment():
            self.view.scrollToAnchor(url.fragment())
            return
        if url.isRelative() and self.path:
            url = QUrl.fromLocalFile(str(self.path.parent) + "/").resolved(url)
        if url.isLocalFile() and Path(url.toLocalFile()).suffix.lower() in MD_SUFFIXES \
                and Path(url.toLocalFile()).is_file():
            self.open(url.toLocalFile(), url.fragment())
        else:
            QDesktopServices.openUrl(url)

    def dragEnterEvent(self, event):
        if any(u.isLocalFile() for u in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            if url.isLocalFile():
                self.open(url.toLocalFile())
                event.acceptProposedAction()
                return

    def closeEvent(self, event):
        self.settings.setValue("geometry", self.saveGeometry())
        self.settings.setValue("theme", self.theme)
        self.settings.setValue("font", self.font_key)
        self.settings.setValue("smoothing", self.smoothing)
        self.settings.remove("dark")
        self.settings.setValue("zoom", self.zoom)
        super().closeEvent(event)

    # Rendering, style and zoom

    def top_position(self):
        # Qt lays a new document out in steps on a timer, and a hit test past the part laid out so far gives the
        # document's end. size() finishes the layout.
        self.view.document().size()
        return self.view.cursorForPosition(QPoint(0, 0)).position()

    def render(self, keep=None):
        """Builds the document again. keep="value" restores the scrollbars, keep="top" the text at the top."""
        vbar, hbar = self.view.verticalScrollBar(), self.view.horizontalScrollBar()
        values, top = (vbar.value(), hbar.value()), self.top_position()
        theme = THEMES[self.theme]
        palette = self.view.palette()
        palette.setColor(QPalette.ColorRole.Base, QColor(theme["bg"]))
        palette.setColor(QPalette.ColorRole.Text, QColor(theme["text"]))
        self.view.setPalette(palette)
        self.doc = Renderer(theme, self.base_pt * self.zoom, self.fonts[self.font_key][1],
                            SMOOTHING[self.smoothing][1]).build(self.text)
        self.view.setDocument(self.doc)
        self.find_all()

        def restore():
            if keep == "value":
                vbar.setValue(values[0])
                hbar.setValue(values[1])
            elif keep == "top":
                cursor = QTextCursor(self.doc)
                cursor.setPosition(min(top, self.doc.characterCount() - 1))
                vbar.setValue(vbar.value() + self.view.cursorRect(cursor).top())

        if keep:
            restore()
            QTimer.singleShot(0, restore)  # again once the layout has settled

    def set_theme(self, key):
        self.theme = key
        self.theme_actions[key].setChecked(True)
        self.render(keep="value")

    def cycle_theme(self, step):
        keys = list(THEMES)
        self.set_theme(keys[(keys.index(self.theme) + step) % len(keys)])
        self.statusBar().showMessage(THEME_NAMES[self.theme], 2000)

    def set_font(self, key):
        self.font_key = key
        self.font_actions[key].setChecked(True)
        self.render(keep="top")  # the line heights change, as with zoom

    def set_smoothing(self, key):
        self.smoothing = key
        self.smoothing_actions[key].setChecked(True)
        self.render(keep="top")

    def zoom_by(self, steps):
        zoom = min(max(self.zoom * ZOOM_STEP ** steps, ZOOM_MIN), ZOOM_MAX)
        self.set_zoom(1.0 if abs(zoom - 1.0) < 0.02 else zoom)

    def zoom_reset(self):
        self.set_zoom(1.0)

    def set_zoom(self, zoom):
        if zoom != self.zoom:
            self.zoom = zoom
            self.render(keep="top")
        self.statusBar().showMessage(f"Zoom {round(self.zoom * 100)} %", 2000)

    # Search

    def open_find(self):
        self.find_bar.show()
        self.find_edit.setFocus()
        self.find_edit.selectAll()
        self.find_all(jump=True)

    def close_find(self):
        self.find_bar.hide()
        self.find_all()
        self.view.setFocus()

    def find_return(self):
        self.find_step(-1 if QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier else 1)

    def find_all(self, jump=False):
        """Collects all matches. With jump, makes the first match at or below the top of the view the current one."""
        pattern = "" if self.find_bar.isHidden() else self.find_edit.text()
        self.matches = []
        if pattern:
            cursor = QTextCursor(self.doc)
            while not (cursor := self.doc.find(pattern, cursor)).isNull():
                self.matches.append(cursor)
        if not self.matches:
            self.current = -1
        elif jump:
            top = self.top_position()
            self.current = next((k for k, c in enumerate(self.matches) if c.selectionStart() >= top), 0)
        else:
            self.current = min(max(self.current, 0), len(self.matches) - 1)
        self.show_matches(jump)

    def find_step(self, step):
        if self.find_bar.isHidden():
            self.open_find()
        elif self.matches:
            self.current = (self.current + step) % len(self.matches)
            self.show_matches(True)

    def show_matches(self, scroll):
        theme = THEMES[self.theme]
        selections = []
        for k, cursor in enumerate(self.matches):
            fmt = QTextCharFormat()
            fmt.setBackground(QColor(theme["find_current" if k == self.current else "find"]))
            sel = QTextEdit.ExtraSelection()
            sel.cursor, sel.format = cursor, fmt
            selections.append(sel)
        self.view.setExtraSelections(selections)
        has_pattern = not self.find_bar.isHidden() and self.find_edit.text()
        self.find_label.setText(f"{self.current + 1}/{len(self.matches)}" if has_pattern else "")
        if scroll and self.current >= 0:
            cursor = QTextCursor(self.doc)
            cursor.setPosition(self.matches[self.current].selectionStart())
            rect, height = self.view.cursorRect(cursor), self.view.viewport().height()
            if rect.top() < 0 or rect.bottom() > height:
                vbar = self.view.verticalScrollBar()
                vbar.setValue(vbar.value() + rect.top() - height // 3)


# The app's icon: a page with the Markdown mark over a table, beside a bold B, in the colours of the Sepia style:
# dark brown lines, rust and blue on paper. Below 32 pixels the small one, without the B and the table, which would
# only blur.
ICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">
<rect x="12" y="12" width="232" height="232" rx="46" fill="#f4ecd8" stroke="#3d3326" stroke-width="8"/>
<g stroke="#3d3326" stroke-width="6" stroke-linejoin="round">
<rect x="42" y="128" width="172" height="80" rx="5" fill="#fffaf0"/>
<rect x="42" y="128" width="172" height="20" fill="#c8552d"/>
<rect x="128" y="148" width="43" height="30" fill="#2b6390"/>
<rect x="85" y="178" width="43" height="30" fill="#2b6390"/>
<path d="M85,128 V208 M128,128 V208 M171,128 V208 M42,178 H214" fill="none"/>
<rect x="42" y="128" width="172" height="80" rx="5" fill="none" stroke-width="7"/>
</g>
<g fill="#fffaf0"><circle cx="139.5" cy="163" r="3.5"/><circle cx="149.5" cy="163" r="3.5"/>
<circle cx="159.5" cy="163" r="3.5"/></g>
<path d="M54,96 V44 H72 A12.5,12.5 0 0 1 72,69 H54 M72,69 H74 A13.5,13.5 0 0 1 74,96 H54" fill="none"
 stroke="#3d3326" stroke-width="12" stroke-linejoin="round"/>
<path d="M44,113 C60,109 80,107 100,108" fill="none" stroke="#c8552d" stroke-width="6" stroke-linecap="round"/>
<path d="M102,35 H166 L190,59 V136 H102 Z" fill="#fffaf0" stroke="#3d3326" stroke-width="7" stroke-linejoin="round"/>
<path d="M166,35 V59 H190" fill="#ebe1c8" stroke="#3d3326" stroke-width="6" stroke-linejoin="round"/>
<path d="M116,60 H150 M116,76 H174 M116,92 H174 M116,108 H146" stroke="#3d3326" stroke-width="6"
 stroke-linecap="round"/>
<rect x="152" y="86" width="62" height="42" rx="10" fill="#c8552d"/>
<path d="M164,117 V97 L174,109 L184,97 V117 M200,97 V116 M193,109 L200,117 L207,109" fill="none" stroke="#fffaf0"
 stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round"/>
</svg>"""
ICON_SVG_SMALL = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
<rect x="1.25" y="1.25" width="21.5" height="21.5" rx="5" fill="#f4ecd8" stroke="#3d3326" stroke-width="1.5"/>
<path d="M4.75,3.75 H12.5 L16.25,7.5 V18.25 H4.75 Z" fill="#fffaf0" stroke="#3d3326" stroke-width="1.5"
 stroke-linejoin="round"/>
<path d="M7,8.5 H11 M7,11.5 H12" stroke="#3d3326" stroke-width="1.5" stroke-linecap="round"/>
<rect x="9.5" y="12.5" width="12" height="8" rx="2" fill="#c8552d"/>
<path d="M11.5,18.5 V14.5 L13.25,16.5 L15,14.5 V18.5 M18.5,14.5 V18.25 M17,17 L18.5,18.5 L20,17" fill="none"
 stroke="#fffaf0" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/>
</svg>"""


def app_icon():
    icon = QIcon()
    for svg, sizes in ((ICON_SVG_SMALL, (16, 22, 24)), (ICON_SVG, (32, 48, 64, 128, 256))):
        renderer = QSvgRenderer(QByteArray(svg.encode()))
        for size in sizes:
            image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
            image.fill(Qt.GlobalColor.transparent)
            painter = QPainter(image)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            renderer.render(painter)
            painter.end()
            icon.addPixmap(QPixmap.fromImage(image))
    return icon


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("mdreadui")
    app.setDesktopFileName("mdreadui")
    app.setWindowIcon(app_icon())
    windows = [Viewer(path) for path in sys.argv[1:] or [None]]
    for window in windows:
        window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
