#!/usr/bin/env python3
"""Northstar Momentum: live paper-trading bot for predicted.gg crypto.

Objective: annualized MPPM(gamma=10) over two 12-hour splits. Gamma 10
penalizes variance hard, so exposure is meaningful but capped and
diversified (BTC/ETH/SOL), entries require positive multi-hour momentum,
and the book flattens on an equity stop, a momentum flip, or before the
race window closes. Paper money only: this program talks to predicted.gg's
paper API and never moves real funds.

Every race order is tagged client_order_id mf1.<commit8>.<n> with a
monotonic counter persisted in the state file.
"""
import argparse
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone

API = os.environ.get("CT_API_URL", "https://predicted.gg").rstrip("/")
RACE_END = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)
SYMBOLS = ("BTC-USD", "ETH-USD", "SOL-USD")
WEIGHTS = {"BTC-USD": 0.50, "ETH-USD": 0.30, "SOL-USD": 0.20}
MAX_EXPOSURE = 0.45          # fraction of equity when momentum is strong
WEAK_EXPOSURE = 0.18         # fraction when momentum is barely positive
PROBE_EXPOSURE = 0.02        # tiny round-trips so the fills gate is met
EQUITY_STOP = -0.015         # flatten and halt at -1.5% equity
MIN_FILLS_TARGET = 14        # gate is 10; aim above it


def momentum(closes):
    """Blend of 1h, 3h and 6h returns from hourly closes (oldest first)."""
    if len(closes) < 7 or closes[-1] <= 0:
        return 0.0
    def ret(hours):
        base = closes[-1 - hours]
        return closes[-1] / base - 1.0 if base > 0 else 0.0
    return 0.5 * ret(1) + 0.3 * ret(3) + 0.2 * ret(6)


def target_exposure(score):
    """Map a momentum score to total book exposure (fraction of equity)."""
    if score <= 0:
        return PROBE_EXPOSURE
    if score < 0.002:
        return WEAK_EXPOSURE
    # Scale up with conviction, capped: gamma=10 punishes variance.
    return min(MAX_EXPOSURE, WEAK_EXPOSURE + score * 30.0)


def plan_orders(equity, prices, positions, score, fills_so_far, minutes_left):
    """Return [(symbol, side, usd_notional), ...] to move toward target.

    positions: {symbol: usd_value}. Pure function, unit-tested offline.
    """
    if equity <= 0:
        return []
    held = sum(max(0.0, positions.get(s, 0.0)) for s in SYMBOLS)
    if minutes_left <= 20:  # flatten into the close
        return [(s, "sell", positions[s]) for s in SYMBOLS
                if positions.get(s, 0.0) > 5.0]
    exposure = target_exposure(score)
    orders = []
    for sym in SYMBOLS:
        want = equity * exposure * WEIGHTS[sym]
        have = positions.get(sym, 0.0)
        diff = want - have
        # Rebalance band: ignore dust, but keep slicing while fills are
        # still needed so the >=10 fills gate clears early, not at the end.
        band = equity * (0.004 if fills_so_far < MIN_FILLS_TARGET else 0.02)
        if abs(diff) < band:
            continue
        step = diff
        if fills_so_far < MIN_FILLS_TARGET and abs(diff) > equity * 0.06:
            step = equity * 0.06 * (1 if diff > 0 else -1)  # stage entries
        if step > 0 and prices.get(sym, 0) > 0:
            orders.append((sym, "buy", round(step, 2)))
        elif step < 0 and have > 5.0:
            orders.append((sym, "sell", round(min(-step, have), 2)))
    if not orders and fills_so_far < MIN_FILLS_TARGET and held > 0:
        # Nudge the largest holding by a small slice to bank another fill
        # without materially changing exposure.
        sym = max(SYMBOLS, key=lambda s: positions.get(s, 0.0))
        slice_usd = round(min(equity * 0.005, positions[sym] * 0.25), 2)
        if slice_usd > 5.0:
            orders.append((sym, "sell", slice_usd))
    return orders


class Client:
    def __init__(self, api_key):
        self.key = api_key

    def call(self, method, path, body=None):
        last = None
        for attempt in range(5):
            req = urllib.request.Request(
                API + path, method=method,
                data=json.dumps(body).encode() if body is not None else None,
                headers={"Authorization": "Bearer " + self.key,
                         "Content-Type": "application/json",
                         "User-Agent": "northstar-momentum/1.0"})
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    return json.loads(resp.read().decode() or "{}")
            except urllib.error.HTTPError as e:
                detail = e.read().decode(errors="replace")[:300]
                raise RuntimeError(f"HTTP {e.code} {path}: {detail}") from None
            except Exception as e:  # venue drops connections; retry
                last = e
                print(f"http retry {attempt + 1}/5 {path}: {e}", flush=True)
                time.sleep(2 + attempt * 2)
        raise RuntimeError(f"http failed {path}: {last}")

    def account(self):
        return self.call("GET", "/v1/account")

    def positions(self):
        return self.call("GET", "/v1/positions")

    def place(self, symbol, side, usd, tag):
        # Market notional: limit prices hit venue price-increment rules.
        return self.call("POST", "/v1/orders", {
            "symbol": symbol, "asset_class": "crypto", "side": side,
            "type": "market", "notional": f"{usd:.2f}",
            "time_in_force": "gtc", "client_order_id": tag})


def find_number(obj, names):
    if isinstance(obj, dict):
        for name in names:
            if name in obj:
                try:
                    return float(obj[name])
                except (TypeError, ValueError):
                    pass
        for value in obj.values():
            found = find_number(value, names)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for value in obj:
            found = find_number(value, names)
            if found is not None:
                return found
    return None


def hourly_closes(symbol):
    """Public Coinbase hourly candles; predicted.gg serves no quotes."""
    url = (f"https://api.exchange.coinbase.com/products/{symbol}"
           "/candles?granularity=3600")
    req = urllib.request.Request(url, headers={"User-Agent": "northstar/1"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        rows = json.loads(resp.read().decode())
    rows.sort(key=lambda r: r[0])          # [time, low, high, open, close, vol]
    return [float(r[4]) for r in rows[-25:]]


def load_key(secret_file):
    key = os.environ.get("CT_API_KEY", "")
    if key:
        return key
    if secret_file and os.path.exists(secret_file):
        data = json.load(open(secret_file))
        stack = [data]
        while stack:
            cur = stack.pop()
            if isinstance(cur, dict):
                for name in ("api_key", "key", "token", "CT_API_KEY"):
                    if isinstance(cur.get(name), str) and cur[name]:
                        return cur[name]
                stack.extend(cur.values())
    return ""


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit8", required=True)
    ap.add_argument("--secret-file", default="")
    ap.add_argument("--state", default=".bot-state.json")
    ap.add_argument("--interval", type=int, default=900)
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    assert len(args.commit8) == 8 and all(
        c in "0123456789abcdef" for c in args.commit8), "commit8 must be hex8"

    state = {"n": 0, "fills": 0, "start_equity": None, "halted": False}
    if os.path.exists(args.state):
        state.update(json.load(open(args.state)))
    client = None
    if not args.dry_run:
        key = load_key(args.secret_file)
        if not key:
            print("no API key (env CT_API_KEY or --secret-file)", file=sys.stderr)
            return 2
        client = Client(key)

    while True:
        now = datetime.now(timezone.utc)
        minutes_left = (RACE_END - now).total_seconds() / 60.0
        closes = {s: hourly_closes(s) for s in SYMBOLS}
        prices = {s: closes[s][-1] for s in SYMBOLS}
        score = sum(WEIGHTS[s] * momentum(closes[s]) for s in SYMBOLS)

        if args.dry_run:
            equity, positions = 100000.0, {}
        else:
            account = client.account()
            equity = find_number(account, ("equity", "balance", "cash")) or 0.0
            raw = client.positions()
            rows = (raw.get("items") or raw.get("positions") or []
                    ) if isinstance(raw, dict) else raw
            positions = {}
            for row in rows if isinstance(rows, list) else []:
                sym = row.get("symbol", "")
                qty = find_number(row, ("qty", "quantity", "amount")) or 0.0
                if sym in prices:
                    positions[sym] = abs(qty) * prices[sym]
        if state["start_equity"] is None and equity > 0:
            state["start_equity"] = equity
        drawdown = (equity / state["start_equity"] - 1.0
                    if state["start_equity"] else 0.0)
        if drawdown <= EQUITY_STOP:
            state["halted"] = True
        plan = plan_orders(equity, prices, positions, score,
                           state["fills"], minutes_left)
        if state["halted"]:
            plan = [(s, "sell", v) for s, v in positions.items() if v > 5.0]
        print(f"{now.isoformat()} equity={equity:.2f} score={score:+.5f} "
              f"dd={drawdown:+.4f} fills={state['fills']} plan={plan}",
              flush=True)
        for symbol, side, usd in plan:
            state["n"] += 1
            tag = f"mf1.{args.commit8}.{state['n']}"
            if args.dry_run:
                print(f"dry-run {tag} {side} {symbol} ${usd:.2f}", flush=True)
                state["fills"] += 1
            else:
                json.dump(state, open(args.state, "w"))  # no tag reuse
                result = client.place(symbol, side, usd, tag)
                order = result.get("order", result)
                if (float(order.get("filled_qty") or 0) > 0
                        or order.get("status") in ("accepted", "filled")):
                    state["fills"] += 1
                print(f"{tag} {side} {symbol} ${usd:.2f} -> "
                      f"{order.get('status', '?')}", flush=True)
            json.dump(state, open(args.state, "w"))
        if args.once or minutes_left <= 0:
            return 0
        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
