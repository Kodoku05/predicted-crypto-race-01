#!/usr/bin/env python3
"""Offline checks for the strategy's pure functions (no network, no key)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bind import bind_nonce
from bot import momentum, plan_orders, target_exposure

PRICES = {"BTC-USD": 90000.0, "ETH-USD": 3000.0, "SOL-USD": 130.0}


def main():
    rising = [100.0 + i for i in range(25)]
    falling = [200.0 - i for i in range(25)]
    assert momentum(rising) > 0 > momentum(falling)
    assert target_exposure(-0.01) < target_exposure(0.001)
    assert target_exposure(0.001) < target_exposure(0.01) <= 0.45

    # Fresh book, strong momentum: staged buys in all three symbols.
    plan = plan_orders(100000.0, PRICES, {}, 0.01, 0, 600)
    assert len(plan) == 3 and all(side == "buy" for _, side, _ in plan)
    assert all(0 < usd <= 6000.0 for _, _, usd in plan)

    # Negative momentum: only probe-sized exposure.
    plan = plan_orders(100000.0, PRICES, {}, -0.01, 0, 600)
    assert sum(usd for _, _, usd in plan) <= 2000.0

    # Final 20 minutes: flatten everything held.
    held = {"BTC-USD": 20000.0, "ETH-USD": 10000.0, "SOL-USD": 0.0}
    plan = plan_orders(100000.0, PRICES, held, 0.01, 20, 10)
    assert plan == [("BTC-USD", "sell", 20000.0),
                    ("ETH-USD", "sell", 10000.0)]

    # Bind nonce shape: mf1: + 40 lowercase base32 chars, deterministic.
    nonce = bind_nonce("acct", "agt_example")
    assert nonce == bind_nonce("acct", "agt_example")
    assert len(nonce) == 44 and nonce.startswith("mf1:")
    assert all(c in "abcdefghijklmnopqrstuvwxyz234567" for c in nonce[4:])
    print("all offline checks passed")


if __name__ == "__main__":
    main()
