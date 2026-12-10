"""Fetch deals from RSS / Atom feeds and pull a buy price out of each one."""

from __future__ import annotations

import re
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

USER_AGENT = "dealbot/1.0 (+personal deal watcher)"

# "$19.99", "$1,299", "US $5" -- the first price in the title is usually the deal price.
PRICE_RE = re.compile(r"\$\s?(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)")


@dataclass
class Deal:
    id: str
    title: str
    link: str
    price: float | None
    source: str
    extra: dict = field(default_factory=dict)


def parse_price(text: str) -> float | None:
    m = PRICE_RE.search(text or "")
    if not m:
        return None
    return float(m.group(1).replace(",", ""))


def _text(el, *names):
    for name in names:
        found = el.find(name)
        if found is not None:
            if found.text and found.text.strip():
                return found.text.strip()
            href = found.get("href")
            if href:
                return href
    return ""


def parse_feed(xml_bytes: bytes, source: str) -> list[Deal]:
    """Parse RSS 2.0 or Atom into deals. Items without a price are kept (price=None)."""
    root = ET.fromstring(xml_bytes)
    atom = "{http://www.w3.org/2005/Atom}"
    items = root.findall(".//item") or root.findall(f".//{atom}entry")
    deals = []
    for it in items:
        title = _text(it, "title", f"{atom}title")
        link = _text(it, "link", f"{atom}link")
        guid = _text(it, "guid", f"{atom}id") or link or title
        desc = _text(it, "description", f"{atom}summary", f"{atom}content")
        price = parse_price(title)
        if price is None:
            price = parse_price(desc)
        deals.append(Deal(id=f"{source}:{guid}", title=title, link=link, price=price, source=source))
    return deals


def fetch_feed(url: str, source: str, timeout: float = 20) -> list[Deal]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return parse_feed(resp.read(), source)
