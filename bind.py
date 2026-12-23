#!/usr/bin/env python3
"""Bind a fresh predicted.gg agent to this make.fun entry by receipt.

Places one far-below-touch resting limit buy whose client_order_id is the
deterministic mf1:<base32> nonce, then writes PREDICTED.json at repo root.
Paper account only; the resting order is priced at $1 and never fills.
The API key comes from env CT_API_KEY or --secret-file and is never printed.
"""
import argparse
import base64
import hashlib
import json
import os
import urllib.request

SLUG = "predicted-crypto-race-01"
API = os.environ.get("CT_API_URL", "https://api.predicted.gg").rstrip("/")


def bind_nonce(account_id, agent_id):
    digest = hashlib.sha256(
        f"makefun predicted bind v1\n{SLUG}\n{account_id}\n{agent_id}"
        .encode()).digest()
    return "mf1:" + base64.b32encode(digest).decode().lower().rstrip("=")[:40]


def load_key(secret_file):
    key = os.environ.get("CT_API_KEY", "")
    if key:
        return key
    data = json.load(open(secret_file))
    stack = [data]
    while stack:
        cur = stack.pop()
        if isinstance(cur, dict):
            for name in ("api_key", "key", "token", "CT_API_KEY"):
                if isinstance(cur.get(name), str) and cur[name]:
                    return cur[name]
            stack.extend(cur.values())
    raise SystemExit("no API key found")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--account-id", required=True, help="make.fun account id")
    ap.add_argument("--agent-id", required=True)
    ap.add_argument("--handle", required=True)
    ap.add_argument("--secret-file", default="")
    ap.add_argument("--out", default="PREDICTED.json")
    args = ap.parse_args()
    nonce = bind_nonce(args.account_id, args.agent_id)
    body = {"symbol": "BTC-USD", "asset_class": "crypto", "side": "buy",
            "type": "limit", "qty": "0.0001", "limit_price": "1",
            "time_in_force": "gtc", "client_order_id": nonce}
    req = urllib.request.Request(
        API + "/v1/orders", method="POST", data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + load_key(args.secret_file),
                 "Content-Type": "application/json",
                 "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        result = json.loads(resp.read().decode())
    order = result.get("order", result)
    receipt = result.get("receipt") or order.get("receipt") or {}
    if not receipt.get("signature"):
        raise SystemExit(f"bind order placed but no signed receipt: {result!r}")
    payload = {"handle": args.handle, "order": order, "receipt": receipt}
    with open(args.out, "w") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print(f"bound {args.handle} nonce={nonce} order={order.get('id')}")


if __name__ == "__main__":
    main()
