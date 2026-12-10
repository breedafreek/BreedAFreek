"""Send alerts: always to the console, and to a Discord webhook if you set one."""

from __future__ import annotations

import json
import urllib.request


def format_alert(deal, resale, profit, roi_pct, basis) -> str:
    return (
        f"💰 ${profit:.2f} profit ({roi_pct:.0f}% ROI)\n"
        f"{deal.title}\n"
        f"Buy ${deal.price:.2f} -> resell ~${resale:.2f} ({basis})\n"
        f"{deal.link}"
    )


class Notifier:
    def __init__(self, discord_webhook: str | None = None):
        self.webhook = discord_webhook

    def send(self, text: str):
        print("\n" + text + "\n")
        if not self.webhook:
            return
        body = json.dumps({"content": text[:1900]}).encode()
        req = urllib.request.Request(
            self.webhook,
            data=body,
            headers={"Content-Type": "application/json", "User-Agent": "dealbot/1.0"},
        )
        try:
            urllib.request.urlopen(req, timeout=15).close()
        except Exception as e:
            print(f"  ! Discord alert failed: {e}")
