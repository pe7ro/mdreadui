# mdreadui

A Markdown viewer that shows a file as it is written, and styles it. The `#` before a heading, the `**` around bold
text and the fences around code stay where they are, in grey, while the text they mark becomes a large heading, bold
text or code on a shaded background. Links can be clicked, and tables are drawn as tables with borders.

![mdreadui showing a Markdown file: headings, emphasis, a task list, a table, a quote and a code block](https://raw.githubusercontent.com/pe7ro/mdreadui/main/docs/screenshot.png)

It suits Markdown that you also write and edit, such as notes, READMEs and documentation. The window shows the file
line for line, so nothing is hidden or rearranged, and what you read is what you will find in an editor. It is one
Python file on Qt's own text view, with no web engine.

## Install

mdreadui needs Python 3.9 or newer. Install it with [pipx](https://pipx.pypa.io) or
[uv](https://docs.astral.sh/uv/), which give it an environment of its own and put the `mdreadui` command on your path:

```sh
pipx install mdreadui          # or: uv tool install mdreadui
```

That also installs PySide6, Qt's core, GUI and widget modules: about 80 MB to download, 240 MB on disk. mdreadui runs
on Linux and Windows, where its tests run with Python 3.9, 3.12 and 3.15. macOS is not tested.

- **Windows**: install Python from [python.org](https://www.python.org/downloads/) first, then pipx or uv as above, in
  a terminal. The command is then `mdreadui.exe` in `%USERPROFILE%\.local\bin` (`where.exe mdreadui` shows it). To
  open Markdown files with it from Explorer, pick it in "Open with", "Choose another app".
- **Linux desktop**: the package adds no menu entry or file association. In KDE's Dolphin, "Open With", "Other
  Application…" with the command `mdreadui` adds it to "Open With" for Markdown files, and can make it the default.
- **Without installing**: `mdreadui.py` also runs on its own wherever PySide6 6.5 or newer is installed, for example
  from your distribution (`python3-pyside6` on Fedora): `./mdreadui.py README.md`.

To update: `pipx upgrade mdreadui` or `uv tool upgrade mdreadui`.

## Use

```sh
mdreadui README.md notes.md    # one window per file
mdreadui                       # an empty window: open a file with Ctrl+O, or drop one on it
```

- Clicking a link opens it in the default browser, or in the default app for a local file. A link to another
  Markdown file opens that file in the same window, and a `#heading` link scrolls to the heading.
- The file is not watched for changes: F5 reloads it and keeps the scroll position.
- Ctrl+F finds text, Ctrl+wheel zooms, and the View menu has the colour styles, fonts and text smoothing.

## What it shows

- Headings larger and bold (levels 1–6, `#` and setext style), with the `#` characters in grey.
- Bold, italic, bold italic and struck-out text, the markers in grey.
- Inline code and fenced code blocks in a monospace font on a shaded background.
- Tables with borders, a shaded header row and the column alignment from `:--:`.
- Links in colour and underlined: inline, reference, `<autolinks>` and bare `https://` URLs. Images are shown as
  links of the same kind.
- Quotes in grey, list markers and task boxes in an accent colour.

## Colours, font and smoothing

All three are in the View menu; the toolbar's Colours button has the styles too.

- **Colours**: Light, Dark, Sepia, Sage (soft green), Warm dark (beige on near-black), and Dim amber, which is
  low contrast on purpose: orange text on grey. Ctrl+T and Ctrl+Shift+T step through them. The first start follows
  the desktop's light or dark scheme.
- **Font** for the text: the desktop's font, a serif (Noto Serif), Open Sans, Liberation Sans, or the monospace
  font. Only installed fonts are offered. Code stays monospace whatever is chosen.
- **Text smoothing**: "System default" draws text as the desktop says. On a desktop set to subpixel rendering
  (fontconfig's `rgba`), letters get coloured edges; "Greyscale" smooths them without colour, and "Off" draws sharp,
  unsmoothed letters.

## Keys

| Key | Action |
|-----|--------|
| Ctrl+O | open a file (or drop one on the window) |
| F5, Ctrl+R | reload the file, keeping the scroll position |
| Ctrl+T, Ctrl+Shift+T | next, previous colour style |
| Ctrl+= / Ctrl++, Ctrl+-, Ctrl+0 | zoom in, zoom out, reset; Ctrl+wheel zooms too |
| Ctrl+F | find; Enter / F3 next, Shift+Enter / Shift+F3 previous, Esc closes |
| Ctrl+Q | quit |

## Settings

The colour style, font, text smoothing, zoom and window size are remembered: on Linux in
`~/.config/mdreadui/mdreadui.conf`, on Windows in the registry under `HKEY_CURRENT_USER\Software\mdreadui\mdreadui`,
on macOS where Qt keeps an app's settings.

## Limits

- The colour styles colour the document only; the menus, toolbar and find bar follow the desktop's theme.
- The file is not reloaded on its own; use Reload.
- No syntax highlighting in code blocks.
- Indented (four-space) code blocks and inline HTML are shown as plain text.
- No back/forward history for followed links.

## Changes and problems

What changed in each release is in the [changelog](https://github.com/pe7ro/mdreadui/blob/main/CHANGELOG.md).
Report problems and ideas in the [issues](https://github.com/pe7ro/mdreadui/issues).

## Development

```sh
QT_QPA_PLATFORM=offscreen python3 -m unittest -v test_mdreadui
```

The tests run offscreen, in under a second. GitHub Actions runs them on Linux and Windows for every push to `main` and
every pull request, and also builds the package, installs it and runs them against the installed copy. `sample.md`
uses every styled feature; open it to look at the styling.

## License

GNU General Public License, version 3 or later (GPL-3.0-or-later); see
[LICENSE](https://github.com/pe7ro/mdreadui/blob/main/LICENSE).
