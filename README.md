# mdreadui

A small Markdown viewer in one Python file, built with PySide6 (Qt). It shows the source text styled, with the
Markdown characters kept: `#` stays before a heading, `**` around bold text, the fences around code. Only tables are
redrawn, as tables with borders.

## Install and run

```sh
pipx install mdreadui          # or: uv tool install mdreadui
mdreadui README.md             # one window per file
mdreadui                       # an empty window; open a file or drop one on it
```

It needs Python 3.9 or newer and PySide6 6.5 or newer; the package pulls in `PySide6-Essentials` (Qt's core, GUI
and widget modules). Made and used on Linux (Fedora, KDE Plasma). The automatic tests run on Linux and Windows, with
Python 3.9, 3.12 and 3.15; macOS is not tested.

`mdreadui.py` also runs on its own wherever PySide6 is installed, for example with your distribution's package
(`python3-pyside6` on Fedora):

```sh
./mdreadui.py README.md
```

## What it shows

- Headings larger and bold (levels 1–6, `#` and setext style), with the `#` characters in grey.
- Bold, italic, bold italic and struck-out text, the markers in grey.
- Inline code and fenced code blocks in a monospace font on a shaded background.
- Tables with borders, a shaded header row and the column alignment from `:--:`.
- Links in colour and underlined: inline, reference, `<autolinks>` and bare `https://` URLs. Images are shown as
  links of the same kind.
- Quotes in grey, list markers and task boxes in an accent colour.
- Six colour styles, a choice of body fonts and of text smoothing (below).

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

Clicking a link opens it in the default browser, or the default app for a local file. A link to another Markdown
file opens that file in the same window, and a `#heading` link scrolls to the heading.

The colour style, font, text smoothing, zoom and window size are remembered: on Linux in
`~/.config/mdreadui/mdreadui.conf`, on Windows in the registry under `HKEY_CURRENT_USER\Software\mdreadui\mdreadui`,
on macOS where Qt keeps an app's settings.

## Limits

- The colour styles colour the document only; the menus, toolbar and find bar follow the desktop's theme.
- The file is not reloaded on its own; use Reload.
- No syntax highlighting in code blocks.
- Indented (four-space) code blocks and inline HTML are shown as plain text.
- No back/forward history for followed links.

## Tests

```sh
QT_QPA_PLATFORM=offscreen python3 -m unittest -v test_mdreadui
```

GitHub Actions runs them on Linux and Windows for every push to `main` and every pull request
(`.github/workflows/tests.yml`), and also builds the package, installs it and runs them against the installed copy.

`sample.md` uses every styled feature; open it to look at the styling.

## License

GNU General Public License, version 3 or later (GPL-3.0-or-later); see `LICENSE`.
