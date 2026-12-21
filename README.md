# Gold & Silver Price Notifier

Checks gold and silver prices in rupees a few times a day and **emails your
family when prices drop**. It also keeps a price history and shows it on a
dashboard web page with charts and a day-by-day table.

Everything runs free on GitHub. Nothing needs to run on your own computer.

**First time? Follow [SETUP.md](SETUP.md)** (about 30 minutes, no coding).

## What it does

- **Checks prices 4 times a day** (09:00, 13:00, 17:00, 21:00 India time by default).
- **Sends an email** to everyone in your Google Sheet when:
  - gold or silver **falls by a set %** since the previous check (default 1% gold, 1.5% silver),
  - gold or silver is **a set % below its highest price of the last 7 days** (default 3% / 4%),
  - the price **goes below a target price** you choose. Each person can also
    put their own target price in the sheet.
- **Doesn't spam**: the same kind of alert is not repeated for 12 hours, and a
  "below target" email is sent only once until the price goes back above the target.
- **Dashboard** with the latest prices, charts, highs and lows, and a day-by-day table.
- **Test mode** to try it out without sending any emails.

Prices are shown as **gold per 10 grams** and **silver per kilogram** (and per gram on the dashboard).

## Changing settings

All settings are in **[config.yaml](config.yaml)**. To change one on the GitHub
website: open `config.yaml`, click the pencil icon (Edit), change the value,
then click **Commit changes**. The next check uses the new value.

### Change how often or when prices are checked

In `config.yaml`, under `schedule:`

| You want | Set |
|---|---|
| 4 checks between 9 am and 9 pm (default) | `checks_per_day: 4`, `first_check: "09:00"`, `last_check: "21:00"` |
| 2 checks a day | `checks_per_day: 2` (runs at first_check and last_check) |
| Every hour from 8 am to 10 pm | `checks_per_day: 15`, `first_check: "08:00"`, `last_check: "22:00"` |
| Exact times | `check_times: ["08:30", "12:00", "16:00", "20:30"]` |

Times are India time (IST), 24-hour clock. You don't need to touch the
workflow file: GitHub wakes the script every 30 minutes and the script only
checks at your times. GitHub's timer can run a little late, so a check may
arrive up to about 30 to 60 minutes after the set time.

### Change when alerts are sent

In `config.yaml`, under `alerts:`. Set any rule to `0` to switch it off.

```yaml
alerts:
  gold:
    target_price_per_10g: 120000          # email when gold < ₹1,20,000 per 10 g
    drop_percent_since_last_check: 1.0     # email when gold falls 1% between checks
    drop_percent_from_7_day_high: 3.0      # email when gold is 3% below its 7-day high
```

### Add or remove family members

Edit the Google Sheet. Add a row to add someone, delete the row to remove them.
Changes are picked up at the next check.

| Name | Email | Gold alert price (per 10g) | Silver alert price (per kg) |
|---|---|---|---|
| Mum | mum@example.com | 120000 | |
| Rahul | rahul@example.com | | 150000 |

The two price columns are optional personal targets.

## Testing

On GitHub, open the **Actions** tab, click **Check gold & silver prices** on the
left, then **Run workflow** and pick:

- **Check now (test, no emails)**: fetches prices and shows who *would* get an
  email, without sending anything. Open the run and look at the summary.
- **Check now and send alerts**: a real check, right now.
- **Send a test email to everyone**: sends a "setup works" email to everyone in the sheet.

To stop all emails for a while, set `dry_run: true` in `config.yaml`.

## About the prices

Prices come from [gold-api.com](https://gold-api.com) (free, no key) and are the
**international spot price converted to rupees**. Indian shop rates are higher
because of import duty and GST. To get closer to local 24-carat rates, set
`india_premium_percent` in `config.yaml` (for example `9`). Drops and % changes
work the same either way.

To use a different source, set `prices.provider` in `config.yaml`. `metals-dev`
([metals.dev](https://metals.dev)) is built in and needs a `METALS_API_KEY`
secret; its free plan allows 100 calls a month, so use 3 checks a day or fewer.
Developers can add more sources in [notifier/prices.py](notifier/prices.py).

## How it works (for the curious)

```
GitHub Actions (every 30 min)
   └─ python -m notifier
        ├─ is a check due? (config.yaml schedule)  ── no → stop
        ├─ fetch prices                (notifier/prices.py)
        ├─ read family list            (notifier/recipients.py, Google Sheet)
        ├─ decide alerts               (notifier/alerts.py, data/state.json)
        ├─ send emails                 (notifier/emailer.py, Gmail)
        └─ save price to docs/data/history.csv → committed back to the repo
GitHub Pages serves docs/ as the dashboard
```

- Price history: [docs/data/history.csv](docs/data/history.csv) (rupees per gram).
- Alert memory: [data/state.json](data/state.json). It never contains email
  addresses (this repository is public); people are stored as a short code.
- Secrets (Gmail password, Google key, sheet ID) live only in GitHub secrets.

Run locally (optional):

```bash
pip install -r requirements.txt pytest
python -m pytest -q
python -m notifier --dry-run --force --fake-prices 12000,150
```

## Good to know

- If a run fails (for example a wrong Gmail password), GitHub emails the
  repository owner about the failed run.
- GitHub pauses scheduled workflows in repositories with no activity for 60 days.
  The price checks commit to the repo, which normally keeps it active. If checks
  ever stop, open the Actions tab and click **Enable workflow**.
