# Markdown Viewer sample

This file uses every feature the viewer styles. Jump to [the tables](#tables) or [the links](#links-and-images).

## Emphasis

Plain text with **bold**, *italic*, ***bold italic***, __bold too__, _italic too_ and ~~struck out~~.
Nested: **bold with *italic* inside** and *italic with `code` inside*.
Not emphasis: 2 * 3 * 4, snake_case_name, and an escaped \*star\*.

Setext heading, level 1
=======================

Setext heading, level 2
-----------------------

### Level 3
#### Level 4
##### Level 5
###### Level 6

## Code

Inline `code`, and ``code with a ` backtick``.

```python
def greet(name: str) -> str:
    """Return a greeting."""
    return f"Hello, {name}!"  # **not bold** inside code
```

~~~
A tilde fence, with a very long line that has to wrap when the window is narrower than the line, so it shows how code wraps.
~~~

## Tables

| Feature | Status | Notes |
|---------|:------:|------:|
| Headings | done | `#` kept |
| **Bold** and *italic* | done | markers kept |
| Pipe \| inside | ok | escaped |
| Link in a cell | [docs](https://doc.qt.io/) | right aligned |

## Lists and quotes

- First item
- Second item with **bold**
  - Nested item
    - Deeper item
1. Numbered
2. Numbered again
- [ ] An open task
- [x] A done task

> A quote with *italic* text.
> > A nested quote.

---

## Links and images

- Inline: [Qt for Python](https://doc.qt.io/qtforpython-6/ "Qt docs")
- Reference: [the CommonMark spec][spec] and [spec]
- Autolink: <https://commonmark.org>
- Bare: https://github.com/ and www.python.org.
- Local file: [README](README.md)
- Image, opened like a link: ![a diagram](https://upload.wikimedia.org/wikipedia/commons/4/48/Markdown-mark.svg)

[spec]: https://spec.commonmark.org/ "CommonMark"

***

The end.
