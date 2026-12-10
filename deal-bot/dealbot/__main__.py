"""Deal reselling bot.

    python -m dealbot            # check feeds every few minutes, forever
    python -m dealbot --once     # one pass, then exit (good for cron)
    python -m dealbot --dry-run  # show every deal and its numbers, remember nothing
    python -m dealbot --hits     # list the last alerts
"""

from __future__ import annotations

import argparse
import json
import os
import time

from .feeds import fetch_feed
from .notify import Notifier, format_alert
from .store import Store
from .valuation import EbayComps, Fees, PriceList, Valuer, net_profit, roi

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_config(path: str) -> dict:
    with open(path) as f:
        cfg = json.load(f)
    # Secrets can come from the environment instead of the file.
    cfg["discord_webhook"] = os.environ.get("DEALBOT_DISCORD_WEBHOOK") or cfg.get("discord_webhook")
    ebay = cfg.setdefault("ebay", {})
    ebay["client_id"] = os.environ.get("EBAY_CLIENT_ID") or ebay.get("client_id")
    ebay["client_secret"] = os.environ.get("EBAY_CLIENT_SECRET") or ebay.get("client_secret")
    return cfg


def wanted(title: str, cfg: dict) -> bool:
    t = title.lower()
    include = [k.lower() for k in cfg.get("include_keywords", [])]
    exclude = [k.lower() for k in cfg.get("exclude_keywords", [])]
    if include and not any(k in t for k in include):
        return False
    return not any(k in t for k in exclude)


def run_once(cfg: dict, store: Store | None, valuer: Valuer, notifier: Notifier, fees: Fees, verbose=False):
    rules = cfg.get("rules", {})
    min_profit = rules.get("min_profit", 20)
    min_roi = rules.get("min_roi_pct", 25)
    max_buy = rules.get("max_buy_price", 1000)

    checked = hits = 0
    for feed in cfg.get("feeds", []):
        try:
            deals = fetch_feed(feed["url"], feed.get("name", feed["url"]))
        except Exception as e:
            print(f"! Couldn't read {feed.get('name', feed['url'])}: {e}")
            continue
        for deal in deals:
            if store and store.seen(deal.id):
                continue
            if deal.price is None or deal.price <= 0 or deal.price > max_buy or not wanted(deal.title, cfg):
                if store:
                    store.record(deal, None, None, False)
                continue
            checked += 1
            valued = valuer.value(deal.title)
            if not valued:
                if verbose:
                    print(f"  ?  ${deal.price:>8.2f}  no resale value  {deal.title[:70]}")
                if store:
                    store.record(deal, None, None, False)
                continue
            resale, basis = valued
            profit = net_profit(deal.price, resale, fees)
            r = roi(deal.price, profit)
            good = profit >= min_profit and r >= min_roi
            if verbose:
                mark = "✔" if good else " "
                print(f"  {mark}  ${deal.price:>8.2f} -> ${resale:>8.2f}  profit ${profit:>8.2f}  {deal.title[:60]}")
            if good:
                hits += 1
                notifier.send(format_alert(deal, resale, profit, r, basis))
            if store:
                store.record(deal, resale, profit, good)
    print(f"[{time.strftime('%H:%M:%S')}] checked {checked} new deals, {hits} worth flipping")


def main():
    ap = argparse.ArgumentParser(description="Find deals worth reselling.")
    ap.add_argument("--config", default=os.path.join(HERE, "config.json"))
    ap.add_argument("--once", action="store_true", help="one pass, then exit")
    ap.add_argument("--dry-run", action="store_true", help="print everything, save nothing, no Discord")
    ap.add_argument("--hits", action="store_true", help="show the latest alerts and exit")
    args = ap.parse_args()

    cfg = load_config(args.config)
    db_path = os.path.join(HERE, cfg.get("database", "deals.db"))

    if args.hits:
        for title, price, resale, profit, link in Store(db_path).recent_hits():
            print(f"${profit:>7.2f}  buy ${price:.2f} -> ${resale:.2f}  {title}\n          {link}")
        return

    fees = Fees(**cfg.get("fees", {}))
    price_list = PriceList(os.path.join(HERE, cfg.get("price_list", "prices.csv")))
    ebay = None
    e = cfg["ebay"]
    if e.get("client_id") and e.get("client_secret"):
        ebay = EbayComps(e["client_id"], e["client_secret"], e.get("haircut_pct", 10), e.get("min_results", 5))
    valuer = Valuer(price_list, ebay)

    if args.dry_run:
        run_once(cfg, None, valuer, Notifier(None), fees, verbose=True)
        return

    store = Store(db_path)
    notifier = Notifier(cfg.get("discord_webhook"))
    interval = cfg.get("check_every_minutes", 10) * 60
    while True:
        run_once(cfg, store, valuer, notifier, fees)
        if args.once:
            break
        time.sleep(interval)


if __name__ == "__main__":
    main()
