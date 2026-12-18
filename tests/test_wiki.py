"""Tests for the wiki pages in wiki/, which a workflow publishes to GitHub."""

from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import re

import pytest

WIKI = Path(__file__).parent.parent / "wiki"
SPECIAL = {"Home", "_Sidebar", "_Footer"}
LINK = re.compile(r"\[(?:[^\]\[]|\[[^\]]*\])*\]\(([^)\s]+)\)")
LANGUAGE_LINK = re.compile(r"\[(English version|Deutsche Version)\]\(([^)#\s]+)\)")


class _AnchorParser(HTMLParser):
    """Collect explicit HTML targets alongside Markdown headings."""

    def __init__(self) -> None:
        super().__init__()
        self.anchors: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for key, value in attrs:
            if value and (key == "id" or (tag == "a" and key == "name")):
                self.anchors.add(value)


def _pages() -> dict[str, str]:
    return {path.stem: path.read_text("utf-8") for path in WIKI.glob("*.md")}


def _slug(heading: str) -> str:
    """Return the anchor GitHub gives a heading."""
    text = re.sub(r"[^\w\- ️]", "", heading.strip().lower())
    return text.replace(" ", "-")


def _anchors(text: str) -> set[str]:
    parser = _AnchorParser()
    seen: dict[str, int] = {}
    in_code = False
    for line in text.splitlines():
        if line.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        parser.feed(re.sub(r"`[^`]*`", "", line) + "\n")
        match = re.match(r"^#{1,6} (.*)$", line)
        if match:
            slug = _slug(match.group(1))
            count = seen.get(slug, 0)
            seen[slug] = count + 1
            parser.anchors.add(slug if count == 0 else f"{slug}-{count}")
    parser.close()
    return parser.anchors


def test_html_anchors() -> None:
    """Only rendered targets count, including legacy named anchors."""
    text = """<span id='one'></span> <a class="link" name="two"></a>
`<a id="example"></a>`
```html
<a name="sample"></a>
```
"""
    assert _anchors(text) == {"one", "two"}


def _content_pages() -> list[str]:
    return sorted(set(_pages()) - SPECIAL)


def test_every_page_is_reachable() -> None:
    """Home and the sidebar list every content page."""
    pages = _pages()
    content = _content_pages()
    assert content
    for name in content:
        assert f"]({name})" in pages["Home"], name
        assert f"]({name})" in pages["_Sidebar"], name


@pytest.mark.parametrize("name", _content_pages())
def test_page_links_its_other_language(name: str) -> None:
    """The first line of a page links Home and its twin, which links back."""
    pages = _pages()
    first = pages[name].splitlines()[0]
    assert "](Home)" in first
    links = LANGUAGE_LINK.findall(first)
    assert len(links) == 1, first
    label, twin = links[0]
    assert twin in pages and twin not in SPECIAL and twin != name
    reverse = "Deutsche Version" if label == "English version" else "English version"
    assert LANGUAGE_LINK.findall(pages[twin].splitlines()[0]) == [(reverse, name)]


@pytest.mark.parametrize("name", sorted(_pages()))
def test_links_lead_somewhere(name: str) -> None:
    """Wiki links name a page and heading that exist."""
    pages = _pages()
    for url in LINK.findall(pages[name]):
        if re.match(r"^(https?:|mailto:)", url):
            continue
        page, _, anchor = url.partition("#")
        page = page or name
        assert page in pages, (name, url)
        if anchor:
            assert anchor in _anchors(pages[page]), (name, url)
