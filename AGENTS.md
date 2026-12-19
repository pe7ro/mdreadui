# mdreadui: notes for agents

Read by Claude Code (through `CLAUDE.md`) and by any other agent that works in this project.

## What this is

A Markdown viewer in one file, `mdreadui.py`, built on PySide6. It shows the source styled with the
Markdown characters kept; only tables are redrawn. Published on PyPI as `mdreadui`; the command
`mdreadui` calls `mdreadui:main` (`pyproject.toml`).

- The icon is SVG in `mdreadui.py`, so the file stays standalone: `ICON_SVG` for 32 px and up,
  `ICON_SVG_SMALL` (no B, no table) for 16 to 24 px; `app_icon()` renders both with `QSvgRenderer`
  (QtSvg is part of PySide6-Essentials), which knows SVG Tiny 1.2 only: no filters, no CSS.
  Palette, the Sepia style's: dark brown `#3d3326`, rust `#c8552d` and blue `#2b6390` on paper
  `#f4ecd8`. Look at a change by saving `app_icon().pixmap(size)` at 16 to 256 px.
- `README.md` is for users: install, features, keys, settings, limits. `sample.md` uses every
  styled feature. `test_mdreadui.py` holds the offscreen tests.
- It needs only PySide6 6.5 or newer (`QStyleHints.colorScheme` is 6.5). On Fedora the system
  Python, `/usr/bin/python3`, has it through `python3-pyside6`. Never install anything without
  asking the maintainer.

## Rules

- `mdreadui.py` stays one standalone file: it must run as `./mdreadui.py` with nothing but PySide6.
- The source characters are never changed: the document's plain text equals the file, tables
  aside (`test_source_characters_are_kept`).
- Every character format derives from `Renderer.text_format()`, which carries the size, colour
  and text-smoothing strategy. A format built from scratch elsewhere loses the smoothing choice.
- Every colour style in `THEMES` has the same keys, and a label in `THEME_NAMES` in the same
  order (`test_themes_complete`).
- A change to features, keys or settings goes into `README.md` too.

## Running and checking

- Tests: `QT_QPA_PLATFORM=offscreen python3 -m unittest -v test_mdreadui` (under a second), with
  a Python that has PySide6. They point `QSettings` at a temporary folder, in `IniFormat` through
  `mdreadui.SETTINGS_FORMAT` (Windows' native format is the registry, which `setPath` cannot
  move); never touch the real `~/.config/mdreadui/mdreadui.conf` (it holds the user's style,
  font, zoom and window size).
- `./mdreadui.py` opens a window on the desktop. To look at a change, render offscreen instead: a
  `Viewer` with `QSettings.setPath` pointing at a scratch folder, `view.grab().save(png)`, in a
  scratch folder deleted after.
- Offscreen there is no desktop font: "System" resolves to the generic `Sans Serif` and the fixed
  font to `monospace`. On a Fedora KDE desktop they are Noto Sans and Noto Sans Mono.
- No headless render shows subpixel colour fringes, offscreen or on Wayland into a `QImage` or
  `grab()`. A text-smoothing change can be checked only on screen.
- The CI runners have few fonts (Ubuntu: DejaVu only), which changes layout timing and leaves
  fontconfig aliases such as `monospace` unresolved for `QFontDatabase.hasFamily`. To run the
  tests that way, point `FONTCONFIG_FILE` at a `fonts.conf` with a `<dir>` or two (such as the
  Liberation fonts' folders), a `<cachedir>` in the scratch folder and `<include
  ignore_missing="yes">/etc/fonts/conf.d</include>`. The first CI failures reproduced like this
  and not with the desktop's fonts.

## CI

`.github/workflows/tests.yml` runs on pushes to `main`, on pull requests and weekly:
- The tests on Ubuntu (offscreen) and Windows Server 2025 (the native `windows` platform: Qt's
  offscreen platform there may find no fonts), with Python 3.9, 3.12 and 3.15 and the newest
  PySide6 each allows, and with PySide6 6.5.0, the floor in `pyproject.toml`, on Python 3.9. The
  newest PySide6 differs only between 3.9 (6.10) and 3.10 on, so these cover the PySide6
  versions. Line coverage is in each job's log.
- A package job on both systems: build, `twine check --strict`, install the wheel into a fresh
  venv and run the tests against the installed module.

Python 3.9 and 3.12 run on Ubuntu 24.04, 3.15 on 26.04, which has no Python 3.9 build. A change
to the supported Python or PySide6 versions goes into the matrix, `requires-python` or the
dependency in `pyproject.toml`, and `README.md` together. PySide6 6.11 and later need Python
3.10, so 3.9 gets 6.10 at most.

## Traps

- Qt inserts a table or a frame after the cursor's block and adds an empty block after it;
  `Renderer.reuse` fills that block instead of adding another.
- Qt lays a `QTextEdit`'s document out lazily: 1000 characters at once, the rest in steps on a
  10 ms timer, and a hit test (`cursorForPosition`) past the part laid out gives the document's
  end. `Viewer.top_position` finishes the layout first; without that, quick zoom steps jumped to
  the end of the file.

## Git and releases

- Short imperative subjects; commits go to `main`. Stage files by name.
- Commit only when asked. Don't push, tag, rewrite history or upload to PyPI without the
  maintainer.
- The version is in `pyproject.toml`.
- A release: set the version, commit, push, and wait for green CI; then tag `vX.Y.Z` with the
  same version (an annotated tag) and push the tag. `.github/workflows/release.yml` runs the
  tests again, checks the tag against the version, builds, uploads to PyPI by trusted publishing
  (GitHub environment `pypi`, no token) and creates the GitHub release with the same files. PyPI
  never takes the same version twice, not even after a delete.
