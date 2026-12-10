import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dealbot.feeds import Deal, parse_feed, parse_price
from dealbot.store import Store
from dealbot.valuation import Fees, PriceList, Valuer, clean_query, net_profit, roi
from dealbot.__main__ import run_once

RSS = b"""<?xml version="1.0"?><rss><channel>
<item><title>Nintendo Switch OLED Console $249.99 at Target</title><link>https://x/1</link><guid>1</guid></item>
<item><title>Some Gadget</title><link>https://x/2</link><guid>2</guid><description>Now only $1,299.00</description></item>
<item><title>Free stuff no price</title><link>https://x/3</link><guid>3</guid></item>
</channel></rss>"""

ATOM = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom">
<entry><title>Widget $10</title><link href="https://y/1"/><id>a1</id></entry></feed>"""


class Tests(unittest.TestCase):
    def test_prices(self):
        self.assertEqual(parse_price("now $1,299.99!"), 1299.99)
        self.assertEqual(parse_price("$5"), 5.0)
        self.assertIsNone(parse_price("free"))

    def test_rss_and_atom(self):
        d = parse_feed(RSS, "t")
        self.assertEqual([x.price for x in d], [249.99, 1299.0, None])
        a = parse_feed(ATOM, "a")
        self.assertEqual((a[0].price, a[0].link), (10.0, "https://y/1"))

    def test_profit(self):
        f = Fees(marketplace_pct=10, marketplace_fixed=0, shipping=5, sales_tax_pct=0)
        self.assertEqual(net_profit(50, 100, f), 35.0)  # 100*0.9 - 5 - 50
        self.assertEqual(roi(50, 35), 70.0)

    def test_price_list_longest_wins(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as f:
            f.write("keyword,resale_price\nswitch,200\nswitch oled,330\n")
        pl = PriceList(f.name)
        self.assertEqual(pl.lookup("Nintendo Switch OLED Console")[0], 330)
        self.assertEqual(pl.lookup("Switch Lite")[0], 200)
        self.assertIsNone(pl.lookup("Xbox"))

    def test_clean_query(self):
        self.assertEqual(clean_query("Nintendo Switch OLED $249.99 at Target + Free Shipping"), "nintendo switch oled")

    def test_end_to_end_alerts_once(self):
        import dealbot.__main__ as m
        m.fetch_feed = lambda url, source: parse_feed(RSS, source)
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as f:
            f.write("keyword,resale_price\nswitch oled,360\n")
        sent = []
        class N:
            def send(self, t): sent.append(t)
        store = Store(os.path.join(tempfile.mkdtemp(), "d.db"))
        cfg = {"feeds": [{"url": "u", "name": "t"}], "rules": {"min_profit": 20, "min_roi_pct": 10, "max_buy_price": 2000}}
        v = Valuer(PriceList(f.name))
        run_once(cfg, store, v, N(), Fees())
        run_once(cfg, store, v, N(), Fees())
        self.assertEqual(len(sent), 1)
        self.assertIn("Switch OLED", sent[0])


if __name__ == "__main__":
    unittest.main()
