# Trade on Steam

Automatic arbitrage trading system for CS2 skins. Buys items on cheaper markets (Steam, Skinport, CSFloat,
Lis-Skins, etc.) and sells them on 2nd market for profit.

## Prerequisites

- Python 3.10+
- PostgreSQL

## Installation

```bash
# create virtual environment and install dependencies
uv sync

# copy and edit configuration
cp src/config.example.yaml src/config.yaml
```

Edit `src/config.yaml` with your database credentials, API keys, and refresh tokens.
**Never commit `config.yaml`** — it contains secrets.

## Usage

The system runs as a collection of scripts — some are scheduled via cron, others run as daemons.

### Scheduled jobs (`cron_jobs.txt`)

| Time (UTC) | Script | Action |
|------------|--------|--------|
| 07:10 | `steam_withdraw_tradable_items_from_caskets` | Withdraw tradable items from Steam caskets |
| 10:00 | `tm_market_refresh_db` | Refresh TM market database. Its needed because TM market doesnt store the whole story of sales for an item |
| 12:10 | `tm_market_auto_buying buy` | Buy profitable items on TM market |
| 14:00 | `tm_market_auto_buying relist` | Relist bought items on Steam |
| 20:10 | `steam_refresh_db` | Refresh Steam market database |

### Daemons

```bash
./scripts/tm_market_auto_selling.sh       # tm market auto-selling script (runs forever)
./scripts/start_telegram_bot.sh           # Start Telegram bot for monitoring and control
```

### Ad-hoc scripts

```bash
# find profitable items
python -m src.api.steam.scripts.find_good_items
python -m src.api.csfloat.scripts.find_good_items_for_tm
python -m src.api.skinport.scripts.find_items_for_selling

# auto-buying
python -m src.api.tm_market.scripts.auto_buying
python -m src.api.steam.scripts.auto_buying
python -m src.api.lis_skins.scripts.auto_buying_for_tm
```

## Project Structure

| Module | Description |
|--------|-------------|
| `src/api/` | Market API wrappers: `steam`, `tm_market`, `skinport`, `csfloat`, `lis_skins`, `bitskins`, `gamerpay`, `manncostore`, `buff163`. Each has a `scripts/` directory with executable tasks. |
| `src/db/` | PostgreSQL client. Tables: `market_hash_names`, `accounts`, `tm_market`, `tm_market_sell_orders`, `tm_market_full_sale_history`, `steam_market`. See `db.py` for the full schema. |
| `src/config.py` | Loads configuration from `config.yaml`. |
| `src/algorithm/` | Backpack/pricing algorithm for finding items with high ROI. |
| `src/googledocs/` | Reads buy prices and minimum sell prices from Google Sheets (used to track profit per item). |
| `src/proxies_handler/` | Proxy management utilities. |
| `src/mixins/` | Shared mixins (e.g., proxy request handling). |
| `src/telegram_bot/` | Telegram bot for starting/stopping scripts and monitoring. |
| `src/utils.py` | Shared utility functions. |
| `scripts/` | Shell wrappers for cron and daemon execution. |
| `src/display/` | Terminal output helpers. Outdated and not used |
| `src/info_handler/` | Outdated and not used |
| `src/trading_schemes/` | Outdated and not used |

## Database

PostgreSQL database with the following tables:

| Table | Purpose |
|-------|---------|
| `market_hash_names` | Registry of all item market hash names with unique IDs. |
| `accounts` | Steam nicknames and refresh tokens. |
| `tm_market` | TM market item info: prices, sell rates, supply data, discounts. |
| `tm_market_sell_orders` | Historical sell orders on TM market. |
| `tm_market_full_sale_history` | Full sale history for TM market items. |
| `steam_market` | Steam market item info: prices, sale amounts, price changes. |
