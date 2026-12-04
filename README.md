# Regime Radar

Regime Radar is a small Python 3 tool that turns a CoinMarketCap market snapshot into a transparent regime label — **Risk-On**, **Neutral**, or **Risk-Off** — and renders the result as a single self-contained HTML dashboard. Each run writes:

- `output/data.json` — the market snapshot plus the computed metrics
- `output/index.html` — a dark, responsive dashboard with zero external resources

It uses the CoinMarketCap Pro API in live mode and ships with realistic demo data so it runs out of the box without an API key.

## What it does

1. Fetches global crypto market metrics and the top 20 coins by market cap (or loads `sample_data.json`).
2. Computes breadth, momentum, and a regime score using fixed, documented rules.
3. Writes a JSON snapshot and a self-contained HTML dashboard.

Only `requests` is optional. If it is not installed, the program uses Python's built-in `urllib`.

## Regime rules

The rules are intentionally simple and fully transparent:

- **Breadth** = (number of top-20 coins whose 24h percent change is positive) / 20. This is always in `[0, 1]`.
- **Momentum** = the global total market-cap 24h percent change divided by 5, clamped to `[-1, 1]`. A ±5% daily move in total market cap counts as full momentum.
- **Score** = `0.6 * (2 * breadth - 1) + 0.4 * momentum`. The score is always in `[-1, 1]`; the breadth term maps 0% breadth to `-1` and 100% breadth to `+1`.

The label follows directly from the score:

| Score | Label |
| --- | --- |
| `score >= 0.25` | Risk-On |
| `-0.25 < score < 0.25` | Neutral |
| `score <= -0.25` | Risk-Off |

With the bundled demo data: 14 of 20 coins are up (`breadth = 0.70`), total market cap is up `2.35%` (`momentum = 0.47`), so `score = 0.6 * 0.40 + 0.4 * 0.47 = 0.428`, which is **Risk-On**.

## Setup

Requires Python 3.8 or newer. No third-party package is required, but installing `requests` is recommended.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a CoinMarketCap Pro API key and put it in the environment:

```bash
cp .env.example .env
# edit .env and set CMC_API_KEY
export CMC_API_KEY="your-coinmarketcap-pro-api-key"
```

Regime Radar reads the process environment. It does **not** parse `.env` files itself; if you keep the key in `.env`, export it in your shell first:

```bash
set -a && . ./.env && set +a
```

## Usage

```bash
python3 regime_radar.py                  # live when CMC_API_KEY is set, otherwise demo
python3 regime_radar.py --demo           # force demo mode
python3 regime_radar.py --out site       # write to ./site instead of ./output
```

A demo run prints:

```text
Demo mode: using bundled sample_data.json.
Wrote output/data.json
Wrote output/index.html
Regime: Risk-On (score +0.428, breadth 70%, momentum +0.47)
```

If `CMC_API_KEY` is set but the live API request fails, the program exits with an error instead of silently switching to demo data. Use `--demo` when you want the bundled sample.

## API endpoints

Base URL: `https://pro-api.coinmarketcap.com`. Every request sends the `X-CMC_PRO_API_KEY` header.

| Endpoint | Purpose |
| --- | --- |
| `GET /v1/global-metrics/quotes/latest?convert=USD` | Total market cap, 24h change, BTC and ETH dominance |
| `GET /v1/cryptocurrency/listings/latest?start=1&limit=20&sort=market_cap&convert=USD` | Top 20 coins with prices and 1h/24h/7d changes |
| `GET /v3/fear-and-greed/latest` | Optional Fear & Greed value; any failure is ignored and the card is omitted |

## Output

`data.json` keeps the shape used internally and adds the regime block:

```json
{
  "generated_at": "2026-12-04T12:00:00Z",
  "mode": "demo",
  "source": "CoinMarketCap Pro API",
  "global": {
    "total_market_cap_usd": 3180000000000,
    "total_volume_24h_usd": 118400000000,
    "total_market_cap_24h_change": 2.35,
    "btc_dominance": 60.1,
    "eth_dominance": 12.9
  },
  "fear_greed": { "value": 61, "classification": "Greed" },
  "coins": [],
  "regime": {
    "breadth": 0.7,
    "momentum": 0.47,
    "score": 0.428,
    "label": "Risk-On"
  }
}
```

`index.html` shows the regime label and score, breadth and momentum, cards for total market cap, its 24h change, BTC dominance, ETH dominance, and Fear & Greed (when available), plus a table of the top 20 coins. Its footer records the generated-at timestamp, names CoinMarketCap as the data source, and states whether the data is live or demo.

## Project structure

```text
.
├── regime_radar.py      # API client, regime logic, HTML renderer, CLI
├── sample_data.json     # built-in demo snapshot (global metrics + 20 coins)
├── requirements.txt     # optional requests dependency
├── .env.example         # CMC_API_KEY template
├── .gitignore
├── README.md
└── output/              # created at runtime
    ├── data.json
    └── index.html
```

## Notes

- The demo values are invented but plausible. They are not live prices.
- The regime score is a simple descriptive indicator, not financial advice.
- Live usage is subject to CoinMarketCap API terms and call credits.
