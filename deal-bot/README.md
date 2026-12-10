# Deal reselling bot

Watches deal feeds, works out what each deal would resell for, takes off marketplace fees,
shipping and sales tax, and alerts you (console + Discord) when the profit is worth it.
Pure Python 3.10+, no packages to install.

```
python -m dealbot --dry-run   # one pass, print every deal with its numbers (saves nothing)
python -m dealbot --once      # one pass, alert on new hits, remember what it saw (for cron)
python -m dealbot             # keep checking every `check_every_minutes`
python -m dealbot --hits      # list the latest alerts
python -m unittest discover tests
```

## How it decides

1. **Deals** come from the RSS/Atom feeds in `config.json` (Slickdeals frontpage + popular to
   start; add any store or forum feed). The first `$price` in the title (or description) is the
   buy price. `include_keywords` / `exclude_keywords` / `max_buy_price` filter them.
2. **Resale value**, first match wins:
   - `prices.csv`: your own `keyword,resale_price` rows. Every word of the keyword must be in
     the title; the longest keyword wins (`switch oled` beats `switch`). Best for things you
     flip regularly. Put sold prices here, not asking prices.
   - **eBay**: median price of current new, Buy-It-Now listings for the title, minus
     `haircut_pct` (active listings run above sold prices). Needs a free key from
     developer.ebay.com (an app's Client ID and Client Secret, Production). Put them in
     `config.json` or the `EBAY_CLIENT_ID` / `EBAY_CLIENT_SECRET` environment variables.
3. **Profit** = resale × (1 − fee%) − fixed fee − shipping − buy price × (1 + tax%).
   Alerts need both `min_profit` dollars and `min_roi_pct` percent return.

## Alerts on your phone

Discord server → channel settings → Integrations → Webhooks → New Webhook → copy URL, then put
it in `discord_webhook` (or the `DEALBOT_DISCORD_WEBHOOK` environment variable).

## Run it on a schedule

```
*/10 * * * * cd /path/to/deal-bot && python3 -m dealbot --once >> bot.log 2>&1
```

## Before you flip anything

Always check sold listings yourself before buying: the bot's value is an estimate. Watch for
per-customer limits, brand resale restrictions (some brands block new-item resale on eBay or
Amazon), and price-matching/return windows that can undercut you.
