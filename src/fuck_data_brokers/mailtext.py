"""Offline, bounded MIME text extraction. Never render HTML or fetch resources."""

import re
from html.parser import HTMLParser

VERSION = 2
LIMIT = 100000
DISPLAY_LIMIT = 12000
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


def display_text(text, limit=DISPLAY_LIMIT):
    """Readable local text, not an AI excerpt. Keep names, dates, email and
    ticket IDs. Never retain usable verification URLs or obvious credentials.
    No attachment data or raw HTML is stored in this representation.
    """
    text = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    if is_css_dump(text):
        return ""
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]", " ", text)
    text = re.sub(r"(?i)(?:https?://|www\.)\S+", "[Link im Original]", text)
    text = re.sub(r"(?im)^(\s*(?:passwort|password|passphrase|app[- ]?kennwort|secret|api[-_ ]?key|access token|authorization|access code|bestätigungscode|verification code|pin|otp)\s*[:=])[^\n]*",
                  r"\1 [VERTRAULICH]", text)
    text = re.sub(r"(?i)\b(?:bearer\s+[A-Za-z0-9._~+/-]+=*|(?:token|secret|api[-_ ]?key|password)=[^\s&]+)", "[VERTRAULICH]", text)
    return text.strip()[:limit]


def preview_fields(entry, *, full=False):
    """Only delivery to the authenticated UI. Never use this projection for AI.
    Keep the detailed local text out of the list response.
    """
    view = {k: v for k, v in entry.items() if k not in ("local_text", "local_subject")}
    if is_css_dump(entry.get("excerpt", "")):
        return {**view, "excerpt": "", "legacy_format": True}
    local = entry.get("local_text", "")
    if local:
        view["display_excerpt"] = local if full else local[:200]
    elif entry.get("excerpt"):
        view["legacy_masked"] = True
    if entry.get("local_subject"):
        view["display_subject"] = entry["local_subject"]
    return view
