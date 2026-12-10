"""Work out what a deal resells for, and what you'd actually pocket."""

from __future__ import annotations

import base64
import csv
import json
import statistics
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass


@dataclass
class Fees:
    marketplace_pct: float = 13.25  # eBay's typical final value fee, percent of sale
    marketplace_fixed: float = 0.40  # per-order fee
    shipping: float = 8.00  # what you pay to ship it to the buyer
    sales_tax_pct: float = 0.0  # tax you pay when buying


def net_profit(buy: float, resale: float, fees: Fees) -> float:
    cost = buy * (1 + fees.sales_tax_pct / 100)
    payout = resale * (1 - fees.marketplace_pct / 100) - fees.marketplace_fixed - fees.shipping
    return round(payout - cost, 2)


def roi(buy: float, profit: float) -> float:
    return round(100 * profit / buy, 1) if buy > 0 else 0.0


class PriceList:
    """Your own resale prices: a CSV of `keyword,resale_price`. The longest keyword found in
    the title wins, so "ps5 slim" beats "ps5"."""

    def __init__(self, path: str | None):
        self.rows: list[tuple[str, float]] = []
        if path:
            try:
                with open(path, newline="") as f:
                    for row in csv.DictReader(f):
                        kw = (row.get("keyword") or "").strip().lower()
                        if kw and row.get("resale_price"):
                            self.rows.append((kw, float(row["resale_price"])))
            except FileNotFoundError:
                pass
        self.rows.sort(key=lambda r: -len(r[0]))

    def lookup(self, title: str) -> tuple[float, str] | None:
        t = title.lower()
        for kw, price in self.rows:
            if all(word in t for word in kw.split()):
                return price, f"price list ({kw})"
        return None


class EbayComps:
    """Median of current eBay listings for the title (Browse API, needs a free developer key).
    Active listings run a bit above what things actually sell for, so a haircut is applied."""

    TOKEN_URL = "https://api.ebay.com/identity/v1/oauth2/token"
    SEARCH_URL = "https://api.ebay.com/buy/browse/v1/item_summary/search"

    def __init__(self, client_id: str, client_secret: str, haircut_pct: float = 10, min_results: int = 5):
        self.client_id = client_id
        self.client_secret = client_secret
        self.haircut = haircut_pct
        self.min_results = min_results
        self._token = None
        self._token_expires = 0.0

    def _get_token(self) -> str:
        if self._token and time.time() < self._token_expires - 60:
            return self._token
        basic = base64.b64encode(f"{self.client_id}:{self.client_secret}".encode()).decode()
        body = urllib.parse.urlencode(
            {"grant_type": "client_credentials", "scope": "https://api.ebay.com/oauth/api_scope"}
        ).encode()
        req = urllib.request.Request(
            self.TOKEN_URL,
            data=body,
            headers={"Authorization": f"Basic {basic}", "Content-Type": "application/x-www-form-urlencoded"},
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.load(resp)
        self._token = data["access_token"]
        self._token_expires = time.time() + data.get("expires_in", 7200)
        return self._token

    def lookup(self, title: str) -> tuple[float, str] | None:
        query = clean_query(title)
        if not query:
            return None
        params = urllib.parse.urlencode(
            {"q": query, "limit": 50, "filter": "buyingOptions:{FIXED_PRICE},conditions:{NEW}"}
        )
        req = urllib.request.Request(
            f"{self.SEARCH_URL}?{params}",
            headers={"Authorization": f"Bearer {self._get_token()}", "X-EBAY-C-MARKETPLACE-ID": "EBAY_US"},
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.load(resp)
        prices = [
            float(i["price"]["value"])
            for i in data.get("itemSummaries", [])
            if i.get("price", {}).get("currency") == "USD"
        ]
        if len(prices) < self.min_results:
            return None
        med = statistics.median(prices) * (1 - self.haircut / 100)
        return round(med, 2), f"eBay median of {len(prices)} listings (-{self.haircut:g}%)"


STOP_WORDS = {"deal", "sale", "off", "free", "shipping", "with", "for", "the", "and", "at", "new", "w/", "+"}


def clean_query(title: str) -> str:
    """Turn a deal headline into a search query: drop prices, store names after '@'/'at', fluff."""
    t = title.split(" @ ")[0].split(" at ")[0]
    words = []
    for w in t.replace(",", " ").split():
        lw = w.lower().strip("()[]!:-")
        if not lw or lw.startswith("$") or lw.endswith("%") or lw in STOP_WORDS:
            continue
        words.append(lw)
    return " ".join(words[:10])


class Valuer:
    """Tries your price list first (you know your market best), then eBay."""

    def __init__(self, price_list: PriceList, ebay: EbayComps | None = None):
        self.price_list = price_list
        self.ebay = ebay

    def value(self, title: str) -> tuple[float, str] | None:
        hit = self.price_list.lookup(title)
        if hit:
            return hit
        if self.ebay:
            try:
                return self.ebay.lookup(title)
            except Exception as e:  # network trouble shouldn't kill the run
                print(f"  ! eBay lookup failed for {title[:50]!r}: {e}")
        return None
