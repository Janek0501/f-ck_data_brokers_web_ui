"""Offline, bounded MIME text extraction. Never render HTML or fetch resources."""

import re
from html.parser import HTMLParser

VERSION = 1
LIMIT = 100000
MAX_HTML = 2097152
HIDDEN = frozenset(("head", "style", "script", "title", "template", "noscript", "svg", "iframe", "object", "canvas", "xml"))
VOID = frozenset(("area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"))
BLOCK = frozenset(("address", "article", "aside", "blockquote", "div", "dl", "dt", "dd", "footer", "header", "h1", "h2", "h3", "h4", "h5", "h6", "hr", "li", "main", "ol", "p", "section", "table", "tr", "ul"))
HTML_MARKUP = re.compile(r"<\s*(?:!doctype\s+html|/?(?:html|head|body|style|table|div|p|br|script)\b)", re.I)
CSS_MARKERS = re.compile(r"#outlook\s+a\b|\.externalclass\b|\.backgroundtable\b|client-specific styles|force (?:outlook|hotmail)|prevent webkit", re.I)
CSS_DECLARATIONS = re.compile(r"\b(?:padding|margin|width|line-height|word-wrap|word-break|overflow-wrap|hyphens|display|font-size)\s*:", re.I)


def is_css_dump(text):
    """Recognize the broken old preview, including its already masked values."""
    text = str(text or "")[:LIMIT]
    return bool(CSS_MARKERS.search(text) and len(CSS_DECLARATIONS.findall(text)) >= 2)


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = []

    def boundary(self, tag):
        if tag in BLOCK:
            self.parts.append("\n\n" if tag in ("p", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6") else "\n")
        elif tag in ("td", "th"):
            self.parts.append(" ")

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        style = (values.get("style") or "").lower()
        hidden = (tag in HIDDEN or "hidden" in values or
                  re.search(r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden|mso-hide\s*:\s*all)\b", style))
        if self.hidden or hidden:
            if tag not in VOID:
                self.hidden.append(tag)
            return
        self.boundary(tag)
        if tag == "br":
            self.parts.append("\n")
        elif tag == "li":
            self.parts.append("• ")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self.hidden:
            if tag in self.hidden:
                # Close the matching hidden subtree, including omitted inner end tags.
                index = len(self.hidden) - 1 - self.hidden[::-1].index(tag)
                del self.hidden[index:]
            return
        self.boundary(tag)

    def handle_data(self, data):
        if not self.hidden:
            # Whitespace in HTML source is not a paragraph break.
            self.parts.append(re.sub(r"\s+", " ", data))


def html_text(source):
    parser = VisibleText()
    parser.feed(source[:MAX_HTML])
    parser.close()
    lines = [" ".join(line.split()) for line in "".join(parser.parts).splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def part_text(part):
    if part is None:
        return ""
    try:
        body = part.get_content()
    except (LookupError, UnicodeError, ValueError):
        return ""
    return body if isinstance(body, str) else ""


def visible_body(message):
    """Prefer a usable plain alternative; use the HTML body when it is broken.
    Return (text, unreadable). CSS-only or empty mail cannot confirm a case.
    """
    for subtype in ("plain", "html"):
        part = message.get_body((subtype,))
        if part is None:
            continue
        body = part_text(part)
        if subtype == "html" or HTML_MARKUP.search(body):
            body = html_text(body)
        if body.strip() and not is_css_dump(body):
            return body.strip()[:LIMIT], False
    return "", True


def preview_fields(entry):
    """Do not show legacy CSS dumps while waiting for the original to be read."""
    if is_css_dump(entry.get("excerpt", "")):
        return {**entry, "excerpt": "", "legacy_format": True}
    return entry
