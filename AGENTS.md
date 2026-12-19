# mdreadui: notes for agents

Rules, commands and traps for coding agents that work on this project.

## What this is

A Markdown viewer in one file, `mdreadui.py`, built on PySide6. It shows the source styled with the
Markdown characters kept; only tables are redrawn. Published on PyPI as `mdreadui`; the command
`mdreadui` calls `mdreadui:main` (`pyproject.toml`).

- `README.md` is for users: install, use, features, keys, settings, limits. It is also the PyPI
  page, so its links and its picture are absolute URLs into the GitHub repository; PyPI shows a
  new README only with the next release. `CHANGELOG.md` has a section per release. `sample.md`
  uses every styled feature. `test_mdreadui.py` holds the offscreen tests.
- The README's picture, `docs/screenshot.png`, is made by `docs/screenshot.py` from
  `docs/screenshot.md`; run it again after a change that shows in the window.
- It needs only PySide6 6.5 or newer (`QStyleHints.colorScheme` is 6.5).

## Rules

- `mdreadui.py` stays one standalone file: it must run as `./mdreadui.py` with nothing but PySide6.
- The source characters are never changed: the document's plain text equals the file, tables
  aside (`test_source_characters_are_kept`).
- Every character format derives from `Renderer.text_format()`, which carries the size, colour
  and text-smoothing strategy. A format built from scratch elsewhere loses the smoothing choice.
- Every colour style in `THEMES` has the same keys, and a label in `THEME_NAMES` in the same
  order (`test_themes_complete`).
- A change to features, keys or settings goes into `README.md` too.
- A change users notice gets a line under `## Unreleased` at the top of `CHANGELOG.md` (add the
  heading when it is missing).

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
  font to `monospace`.
- No headless render shows subpixel colour fringes, offscreen or on Wayland into a `QImage` or
  `grab()`. A text-smoothing change can be checked only on screen.
- The CI runners have few fonts (Ubuntu: DejaVu only), which changes layout timing and leaves
  fontconfig aliases such as `monospace` unresolved for `QFontDatabase.hasFamily`. To run the
  tests that way, point `FONTCONFIG_FILE` at a `fonts.conf` with a `<dir>` or two (such as the
  Liberation fonts' folders), a `<cachedir>` in the scratch folder and `<include
  ignore_missing="yes">/etc/fonts/conf.d</include>`.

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
  end. `Viewer.top_position` finishes the layout first; otherwise quick zoom steps land at the end
  of the file.

## Git and releases

- Everything in this repository is public: files, comments, commit messages, tags and release
  notes. Write what the code does and why; nothing about the maintainer's machine or tools, how
  something came about, or timelines. Ask the maintainer before adding background of that kind.
- Short imperative subjects; commits go to `main`. Stage files by name.
- Commit only when asked. Don't push, tag, rewrite history or upload to PyPI without the
  maintainer.
- The version is in `pyproject.toml`.
- A release: set the version, rename `## Unreleased` in `CHANGELOG.md` to `## X.Y.Z (date)`,
  commit, push, and wait for green CI; then tag `vX.Y.Z` with the same version (an annotated tag)
  and push the tag. `.github/workflows/release.yml` runs the tests again, checks the tag against
  the version, builds, uploads to PyPI by trusted publishing (GitHub environment `pypi`, no
  token) and creates the GitHub release with the same files and the version's changelog section
  as its notes; without that section it stops before the upload. PyPI never takes the same
  version twice, not even after a delete.
