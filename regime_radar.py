#!/usr/bin/env python3
"""Regime Radar: build a crypto market regime dashboard from CoinMarketCap data."""

import argparse
import html
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

try:
    import requests
except ImportError:
    requests = None

API_BASE = "https://pro-api.coinmarketcap.com"
API_KEY_ENV = "CMC_API_KEY"
TOP_N = 20
RISK_ON_THRESHOLD = 0.25
RISK_OFF_THRESHOLD = -0.25
BASE_DIR = Path(__file__).resolve().parent
SAMPLE_PATH = BASE_DIR / "sample_data.json"

DASHBOARD_CSS = """
:root {
  --bg: #070b10;
  --panel: #0f151d;
  --panel-2: #131b26;
  --border: #1f2a37;
  --text: #e7eef7;
  --muted: #8b9bb0;
  --pos: #45d19a;
  --neg: #ff7b72;
  --neutral: #f2c14e;
}
* { box-sizing: border-box; }
html { color-scheme: dark; }
body {
  margin: 0;
  min-height: 100vh;
  background: radial-gradient(1100px 560px at 50% -12%, #111d2e 0%, #070b10 58%, #05080c 100%);
  color: var(--text);
  font: 15px/1.55 ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  -webkit-font-smoothing: antialiased;
}
.wrap { width: min(1120px, 100%); margin: 0 auto; padding: 44px 22px 32px; }
.eyebrow { color: var(--muted); font-size: 11.5px; letter-spacing: .16em; text-transform: uppercase; }
header { margin-bottom: 26px; }
h1 { margin: 7px 0 6px; font-size: clamp(30px, 4vw, 40px); letter-spacing: -.025em; line-height: 1.1; }
.tagline { margin: 0; color: var(--muted); font-size: 14px; max-width: 640px; }
.hero {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 28px 40px;
  padding: 28px 30px;
  margin-bottom: 16px;
  border: 1px solid var(--border);
  border-radius: 18px;
  background: linear-gradient(150deg, var(--panel-2), var(--panel));
  box-shadow: 0 28px 70px -40px rgba(0, 0, 0, .9);
}
.hero.risk-on { border-color: rgba(69, 209, 154, .4); box-shadow: 0 28px 70px -40px rgba(0, 0, 0, .9), 0 0 70px -30px rgba(69, 209, 154, .35); }
.hero.risk-off { border-color: rgba(255, 123, 114, .4); box-shadow: 0 28px 70px -40px rgba(0, 0, 0, .9), 0 0 70px -30px rgba(255, 123, 114, .35); }
.hero.neutral { border-color: rgba(242, 193, 78, .38); box-shadow: 0 28px 70px -40px rgba(0, 0, 0, .9), 0 0 70px -30px rgba(242, 193, 78, .28); }
.hero-main { flex: 1 1 420px; min-width: 0; }
.regime-label { margin: 2px 0 10px; font-size: clamp(46px, 8vw, 68px); font-weight: 750; line-height: 1; letter-spacing: -.035em; }
.hero.risk-on .regime-label { color: var(--pos); }
.hero.risk-off .regime-label { color: var(--neg); }
.hero.neutral .regime-label { color: var(--neutral); }
.regime-label .dot { display: inline-block; width: 12px; height: 12px; margin-right: 16px; border-radius: 50%; background: currentColor; box-shadow: 0 0 20px currentColor; vertical-align: .16em; }
.meta { margin: 0; color: var(--muted); font-size: 13.5px; }
.meta b { color: var(--text); font-weight: 600; font-variant-numeric: tabular-nums; }
.score-panel { flex: 1 1 280px; max-width: 380px; align-self: center; }
.score-head { display: flex; justify-content: space-between; color: var(--muted); font-size: 11.5px; letter-spacing: .1em; text-transform: uppercase; }
.score-value { margin-top: 2px; font-size: clamp(38px, 5vw, 48px); font-weight: 700; letter-spacing: -.02em; font-variant-numeric: tabular-nums; }
.scale { position: relative; height: 8px; margin: 18px 0 9px; border-radius: 999px; background: linear-gradient(90deg, #ff7b72 0%, #f2c14e 50%, #45d19a 100%); opacity: .9; }
.scale-marker { position: absolute; top: 50%; width: 4px; height: 22px; border-radius: 4px; background: #fff; transform: translate(-50%, -50%); box-shadow: 0 0 0 4px rgba(7, 11, 16, .75); }
.scale-labels { display: flex; justify-content: space-between; color: var(--muted); font-size: 11px; }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(178px, 1fr)); gap: 12px; margin-bottom: 20px; }
.card { padding: 16px 18px; border: 1px solid var(--border); border-radius: 14px; background: var(--panel); }
.card .k { display: block; color: var(--muted); font-size: 11.5px; letter-spacing: .1em; text-transform: uppercase; }
.card .v { display: block; margin-top: 9px; font-size: 23px; font-weight: 650; letter-spacing: -.01em; font-variant-numeric: tabular-nums; }
.card .s { display: block; margin-top: 3px; color: var(--muted); font-size: 12px; }
.panel { overflow: hidden; border: 1px solid var(--border); border-radius: 16px; background: var(--panel); }
.panel-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 6px 16px; padding: 17px 20px; border-bottom: 1px solid var(--border); }
.panel-head h2 { margin: 0; font-size: 15px; letter-spacing: .01em; }
.panel-head span { color: var(--muted); font-size: 12px; }
.table-wrap { overflow-x: auto; }
table { width: 100%; min-width: 760px; border-collapse: collapse; font-size: 13.5px; }
thead th { padding: 10px 14px; border-bottom: 1px solid var(--border); background: #0c1219; color: var(--muted); font-size: 10.5px; font-weight: 600; letter-spacing: .09em; text-transform: uppercase; text-align: right; white-space: nowrap; }
thead th:nth-child(-n+3) { text-align: left; }
tbody td { padding: 11px 14px; border-bottom: 1px solid rgba(31, 42, 55, .55); text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
tbody tr:last-child td { border-bottom: 0; }
tbody tr:hover td { background: rgba(255, 255, 255, .02); }
td.rank { width: 46px; color: var(--muted); text-align: left; }
td.name { font-weight: 550; text-align: left; }
td.sym { color: var(--muted); font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; text-align: left; }
.pos { color: var(--pos); }
.neg { color: var(--neg); }
.flat { color: var(--muted); }
footer { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 6px 20px; margin-top: 22px; padding-top: 16px; border-top: 1px solid var(--border); color: var(--muted); font-size: 12px; }
@media (max-width: 720px) {
  .wrap { padding: 30px 14px 24px; }
  .hero { padding: 22px; }
  .score-panel { max-width: none; }
}
"""


def get_json(path, params, api_key):
    """Fetch and decode JSON from the CoinMarketCap Pro API."""
    url = API_BASE + path
    headers = {
        "X-CMC_PRO_API_KEY": api_key,
        "Accept": "application/json",
    }
    if requests is not None:
        response = requests.get(url, params=params or {}, headers=headers, timeout=20)
        if response.status_code >= 400:
            detail = response.text[:300].strip()
            raise RuntimeError(f"HTTP {response.status_code} for {path}: {detail}")
        return response.json()

    query = f"?{urlencode(params)}" if params else ""
    request = Request(url + query, headers=headers)
    try:
        with urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", "replace")[:300].strip()
        except Exception:
            pass
        raise RuntimeError(f"HTTP {exc.code} for {path}: {detail}") from exc


def _as_float(value, default=0.0):
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _normalise_global(payload):
    data = payload.get("data") or {}
    usd = (data.get("quote") or {}).get("USD") or {}
    total_cap = _as_float(usd.get("total_market_cap"), None)
    if total_cap is None:
        total_cap = _as_float((data.get("total_market_cap") or {}).get("usd"), None)
    total_volume = _as_float(usd.get("total_volume_24h"), None)
    if total_volume is None:
        total_volume = _as_float((data.get("total_volume_24h") or {}).get("usd"), None)
    change = _as_float(usd.get("total_market_cap_yesterday_percentage_change"), None)
    if change is None:
        yesterday = _as_float(usd.get("total_market_cap_yesterday"), None)
        if total_cap and yesterday:
            change = (total_cap / yesterday - 1.0) * 100.0
    return {
        "total_market_cap_usd": total_cap or 0.0,
        "total_volume_24h_usd": total_volume or 0.0,
        "total_market_cap_24h_change": change if change is not None else 0.0,
        "btc_dominance": _as_float(data.get("btc_dominance")),
        "eth_dominance": _as_float(data.get("eth_dominance")),
    }


def _normalise_coins(payload):
    coins = []
    for index, item in enumerate(payload.get("data") or [], 1):
        usd = (item.get("quote") or {}).get("USD") or {}
        coins.append(
            {
                "rank": int(_as_float(item.get("cmc_rank"), index)),
                "name": item.get("name") or "Unknown",
                "symbol": item.get("symbol") or "?",
                "price_usd": _as_float(usd.get("price")),
                "percent_change_1h": _as_float(usd.get("percent_change_1h")),
                "percent_change_24h": _as_float(usd.get("percent_change_24h")),
                "percent_change_7d": _as_float(usd.get("percent_change_7d")),
                "market_cap_usd": _as_float(usd.get("market_cap")),
            }
        )
    return coins


def _normalise_fear(payload):
    data = payload.get("data") or {}
    value = _as_float(data.get("value"), None)
    if value is None:
        return None
    return {
        "value": int(round(value)),
        "classification": data.get("value_classification") or "Unknown",
    }


def fetch_live(api_key):
    """Fetch live global metrics, the top 20 listings, and optional sentiment."""
    global_payload = get_json(
        "/v1/global-metrics/quotes/latest", {"convert": "USD"}, api_key
    )
    listings_payload = get_json(
        "/v1/cryptocurrency/listings/latest",
        {"start": 1, "limit": TOP_N, "sort": "market_cap", "convert": "USD"},
        api_key,
    )
    fear = None
    try:
        fear = _normalise_fear(get_json("/v3/fear-and-greed/latest", None, api_key))
    except Exception:
        fear = None
    return _normalise_global(global_payload), _normalise_coins(listings_payload), fear


def load_demo():
    with SAMPLE_PATH.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    global_raw = data.get("global") or {}
    coins_raw = data.get("coins") or []
    if not coins_raw:
        raise RuntimeError("sample_data.json contains no coins")
    global_metrics = {
        "total_market_cap_usd": _as_float(global_raw.get("total_market_cap_usd")),
        "total_volume_24h_usd": _as_float(global_raw.get("total_volume_24h_usd")),
        "total_market_cap_24h_change": _as_float(
            global_raw.get("total_market_cap_24h_change")
        ),
        "btc_dominance": _as_float(global_raw.get("btc_dominance")),
        "eth_dominance": _as_float(global_raw.get("eth_dominance")),
    }
    coins = []
    for index, coin in enumerate(coins_raw, 1):
        coins.append(
            {
                "rank": int(_as_float(coin.get("rank"), index)),
                "name": str(coin.get("name") or "Unknown"),
                "symbol": str(coin.get("symbol") or "?"),
                "price_usd": _as_float(coin.get("price_usd")),
                "percent_change_1h": _as_float(coin.get("percent_change_1h")),
                "percent_change_24h": _as_float(coin.get("percent_change_24h")),
                "percent_change_7d": _as_float(coin.get("percent_change_7d")),
                "market_cap_usd": _as_float(coin.get("market_cap_usd")),
            }
        )
    fear = data.get("fear_greed")
    if fear is not None:
        fear = {
            "value": int(_as_float(fear.get("value"))),
            "classification": str(fear.get("classification") or "Unknown"),
        }
    return global_metrics, coins, fear


def compute_regime(global_metrics, coins):
    """Apply the documented breadth/momentum scoring rules."""
    if not coins:
        raise ValueError("no coin data available")
    positive = sum(1 for coin in coins if float(coin["percent_change_24h"]) > 0)
    breadth = positive / len(coins)
    change = float(global_metrics["total_market_cap_24h_change"])
    momentum = max(-1.0, min(1.0, change / 5.0))
    score = 0.6 * (2.0 * breadth - 1.0) + 0.4 * momentum
    if score >= RISK_ON_THRESHOLD:
        label = "Risk-On"
    elif score <= RISK_OFF_THRESHOLD:
        label = "Risk-Off"
    else:
        label = "Neutral"
    return {
        "breadth": round(breadth, 4),
        "momentum": round(momentum, 4),
        "score": round(score, 4),
        "label": label,
    }


def fmt_money(value):
    magnitude = abs(value)
    if magnitude >= 1_000_000_000_000:
        return f"${value / 1_000_000_000_000:,.2f}T"
    if magnitude >= 1_000_000_000:
        return f"${value / 1_000_000_000:,.2f}B"
    if magnitude >= 1_000_000:
        return f"${value / 1_000_000:,.2f}M"
    if magnitude >= 1_000:
        return f"${value / 1_000:,.1f}K"
    return f"${value:,.2f}"


def fmt_price(value):
    if value >= 1:
        return f"${value:,.2f}"
    if value >= 0.01:
        return f"${value:,.4f}"
    text = f"{value:.8f}".rstrip("0").rstrip(".")
    return f"${text}"


def fmt_pct(value):
    return f"{value:+.2f}%"


def pct_class(value):
    if value > 0:
        return "pos"
    if value < 0:
        return "neg"
    return "flat"


def render_dashboard(snapshot):
    global_metrics = snapshot["global"]
    regime = snapshot["regime"]
    coins = snapshot["coins"]
    fear = snapshot.get("fear_greed")

    label = regime["label"]
    slug = label.lower().replace(" ", "-")
    score = float(regime["score"])
    breadth = float(regime["breadth"])
    momentum = float(regime["momentum"])
    positive = sum(1 for coin in coins if float(coin["percent_change_24h"]) > 0)
    marker = max(0.0, min(100.0, (score + 1.0) * 50.0))
    change_24h = float(global_metrics["total_market_cap_24h_change"])
    generated_at = html.escape(str(snapshot["generated_at"]))
    mode_note = (
        "Live data"
        if snapshot.get("mode") == "live"
        else "Demo data (bundled sample)"
    )

    fear_card = ""
    if fear and fear.get("value") is not None:
        fear_card = f"""
    <article class="card">
      <span class="k">Fear &amp; Greed</span>
      <span class="v">{int(fear["value"])}</span>
      <span class="s">{html.escape(str(fear.get("classification") or "Unknown"))}</span>
    </article>"""

    rows = []
    for coin in coins:
        one_hour = float(coin["percent_change_1h"])
        day = float(coin["percent_change_24h"])
        week = float(coin["percent_change_7d"])
        rows.append(
            "<tr>"
            f'<td class="rank">{int(coin["rank"])}</td>'
            f'<td class="name">{html.escape(str(coin["name"]))}</td>'
            f'<td class="sym">{html.escape(str(coin["symbol"]))}</td>'
            f'<td>{fmt_price(float(coin["price_usd"]))}</td>'
            f'<td class="{pct_class(one_hour)}">{fmt_pct(one_hour)}</td>'
            f'<td class="{pct_class(day)}">{fmt_pct(day)}</td>'
            f'<td class="{pct_class(week)}">{fmt_pct(week)}</td>'
            f'<td>{fmt_money(float(coin["market_cap_usd"]))}</td>'
            "</tr>"
        )
    table_rows = "\n".join(rows)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark">
<title>Regime Radar · {label}</title>
<style>
{DASHBOARD_CSS}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="eyebrow">CoinMarketCap · Market Regime</div>
    <h1>Regime Radar</h1>
    <p class="tagline">A transparent risk read on the crypto market, computed from breadth and momentum.</p>
  </header>

  <section class="hero {slug}">
    <div class="hero-main">
      <div class="eyebrow">Current regime</div>
      <div class="regime-label"><span class="dot"></span>{label}</div>
      <p class="meta">
        Breadth <b>{breadth * 100:.0f}%</b> ({positive}/{len(coins)} coins up in 24h)
        &nbsp;·&nbsp; Momentum <b>{momentum:+.2f}</b>
      </p>
    </div>
    <div class="score-panel">
      <div class="score-head"><span>Regime score</span><span>−1 … +1</span></div>
      <div class="score-value">{score:+.2f}</div>
      <div class="scale" role="img" aria-label="Regime score gauge, {score:+.2f} of 1">
        <div class="scale-marker" style="left: {marker:.1f}%"></div>
      </div>
      <div class="scale-labels"><span>Risk-Off</span><span>Neutral</span><span>Risk-On</span></div>
    </div>
  </section>

  <section class="cards" aria-label="Market metrics">
    <article class="card">
      <span class="k">Total market cap</span>
      <span class="v">{fmt_money(float(global_metrics["total_market_cap_usd"]))}</span>
      <span class="s">Global, all tracked assets</span>
    </article>
    <article class="card">
      <span class="k">Market cap 24h</span>
      <span class="v {pct_class(change_24h)}">{fmt_pct(change_24h)}</span>
      <span class="s">Total market cap change</span>
    </article>
    <article class="card">
      <span class="k">BTC dominance</span>
      <span class="v">{float(global_metrics["btc_dominance"]):.1f}%</span>
      <span class="s">Bitcoin share of market cap</span>
    </article>
    <article class="card">
      <span class="k">ETH dominance</span>
      <span class="v">{float(global_metrics["eth_dominance"]):.1f}%</span>
      <span class="s">Ethereum share of market cap</span>
    </article>{fear_card}
  </section>

  <section class="panel">
    <div class="panel-head">
      <h2>Top 20 by market cap</h2>
      <span>USD · latest snapshot</span>
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Rank</th>
            <th>Name</th>
            <th>Symbol</th>
            <th>Price</th>
            <th>1h</th>
            <th>24h</th>
            <th>7d</th>
            <th>Market cap</th>
          </tr>
        </thead>
        <tbody>
{table_rows}
        </tbody>
      </table>
    </div>
  </section>

  <footer>
    <span>Generated {generated_at}</span>
    <span>Data source: CoinMarketCap Pro API · {mode_note}</span>
  </footer>
</div>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(
        description="Build a crypto market regime dashboard from CoinMarketCap data."
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Use the bundled sample_data.json instead of the live API.",
    )
    parser.add_argument(
        "--out",
        default="output",
        metavar="DIR",
        help="Output directory (default: output).",
    )
    args = parser.parse_args()

    api_key = os.environ.get(API_KEY_ENV, "").strip()
    mode = "live" if api_key and not args.demo else "demo"

    if mode == "demo":
        if args.demo and api_key:
            print("Demo mode forced by --demo; the API key will not be used.")
        elif args.demo:
            print("Demo mode: using bundled sample_data.json.")
        else:
            print(
                "CMC_API_KEY is not set; using bundled demo data. "
                "Set it to fetch live data.",
                file=sys.stderr,
            )
    else:
        print("Fetching live data from CoinMarketCap...")

    try:
        if mode == "live":
            global_metrics, coins, fear = fetch_live(api_key)
        else:
            global_metrics, coins, fear = load_demo()
        regime = compute_regime(global_metrics, coins)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        if mode == "live":
            print(
                "Hint: rerun with --demo to use the bundled sample data.",
                file=sys.stderr,
            )
        return 1

    generated_at = (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )
    snapshot = {
        "generated_at": generated_at,
        "mode": mode,
        "source": "CoinMarketCap Pro API",
        "global": global_metrics,
        "coins": coins,
        "regime": regime,
    }
    if fear:
        snapshot["fear_greed"] = fear

    out_dir = Path(args.out).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    data_path = out_dir / "data.json"
    html_path = out_dir / "index.html"

    try:
        data_path.write_text(
            json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        html_path.write_text(render_dashboard(snapshot), encoding="utf-8")
    except OSError as exc:
        print(f"error: could not write output: {exc}", file=sys.stderr)
        return 1

    print(f"Wrote {data_path}")
    print(f"Wrote {html_path}")
    print(
        f"Regime: {regime['label']} "
        f"(score {regime['score']:+.3f}, "
        f"breadth {regime['breadth'] * 100:.0f}%, "
        f"momentum {regime['momentum']:+.2f})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
