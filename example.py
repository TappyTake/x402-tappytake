"""Pay TappyTake for one AI video in Base USDC (x402 v2), wait for it, and save the MP4.

    pip install httpx eth-account
    export AGENT_PRIVATE_KEY=0x...     # a wallet that holds only what the agent may spend
    python example.py "A brass robot barista slides a coffee across a neon-lit counter"
    python example.py --duration 30 --max-usdc 2.49 "..."

Nothing is signed if the quote is above --max-usdc, or is not for USDC on Base.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import secrets
import sys
import time

import httpx
from eth_account import Account

ENDPOINT = "https://api.tappytake.com/x402/videos"
NETWORK, CHAIN_ID = "eip155:8453", 8453  # Base mainnet
USDC = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"


def check_quote(quote: dict, max_usdc: float) -> None:
    """The server names the price, so decide here what we are willing to sign."""
    if quote["network"] != NETWORK or quote["asset"].lower() != USDC.lower():
        raise SystemExit(f"Refusing to pay: expected USDC on Base, got {quote['asset']} on {quote['network']}")
    if int(quote["amount"]) > round(max_usdc * 1_000_000):
        raise SystemExit(f"Refusing to pay: {int(quote['amount']) / 1e6:.2f} USDC is above --max-usdc {max_usdc:.2f}")


def sign_payment(account, quote: dict) -> str:
    """Sign an EIP-3009 transfer offline. The agent needs no ETH: the facilitator submits it and pays the gas."""
    now = int(time.time())
    authorization = {
        "from": account.address,
        "to": quote["payTo"],
        "value": int(quote["amount"]),
        "validAfter": now - 60,
        "validBefore": now + int(quote["maxTimeoutSeconds"]),
        "nonce": "0x" + secrets.token_hex(32),
    }
    signed = account.sign_typed_data(
        domain_data={**quote["extra"], "chainId": CHAIN_ID, "verifyingContract": USDC},
        message_types={"TransferWithAuthorization": [
            {"name": "from", "type": "address"},
            {"name": "to", "type": "address"},
            {"name": "value", "type": "uint256"},
            {"name": "validAfter", "type": "uint256"},
            {"name": "validBefore", "type": "uint256"},
            {"name": "nonce", "type": "bytes32"},
        ]},
        message_data=authorization,
    )
    payment = {"x402Version": 2, "accepted": quote, "payload": {
        "signature": "0x" + signed.signature.hex().removeprefix("0x"),
        "authorization": {k: str(v) for k, v in authorization.items()},
    }}
    return base64.b64encode(json.dumps(payment).encode()).decode()


def wait_for_video(client: httpx.Client, status_url: str, timeout_sec: int = 30 * 60) -> str:
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        try:
            r = client.get(status_url)
            r.raise_for_status()
            job = r.json()
        except (httpx.HTTPError, ValueError) as e:  # already paid: a network blip must not end the wait
            print(f"  status check failed, retrying: {type(e).__name__}")
            job = {}
        if job.get("status") == "succeeded" and job.get("video_url"):
            return job["video_url"]
        if job.get("status") == "failed":
            raise SystemExit(f"Render failed. {job.get('message', '')}")
        time.sleep(10)
    raise SystemExit("Still rendering. Open the status_url above later; it works for 24 hours.")


def main() -> None:
    p = argparse.ArgumentParser(description="Pay for one AI video with USDC on Base.")
    p.add_argument("prompt")
    p.add_argument("--duration", type=int, choices=[5, 15, 30], default=5)
    p.add_argument("--resolution", choices=["720p", "1080p"], default="720p")
    p.add_argument("--ratio", choices=["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"], default="16:9")
    p.add_argument("--max-usdc", type=float, default=0.50, help="never sign for more than this (default 0.50)")
    p.add_argument("--out", default="video.mp4")
    args = p.parse_args()

    key = os.getenv("AGENT_PRIVATE_KEY", "").strip()
    if not key:
        raise SystemExit("Set AGENT_PRIVATE_KEY first.")
    account = Account.from_key(key)
    body = {"prompt": args.prompt, "duration": args.duration, "resolution": args.resolution, "ratio": args.ratio}

    with httpx.Client(timeout=90) as client:  # keep it long: a timeout here could lose the status_url of a paid video
        r = client.post(ENDPOINT, json=body)
        if r.status_code != 402:
            raise SystemExit(f"Expected a 402 quote, got {r.status_code}: {r.text}")
        quote = json.loads(base64.b64decode(r.headers["PAYMENT-REQUIRED"]))["accepts"][0]
        check_quote(quote, args.max_usdc)
        print(f"402 Payment Required: {int(quote['amount']) / 1e6:.2f} USDC on Base")

        print(f"Signing as {account.address}")
        r = client.post(ENDPOINT, json=body, headers={"PAYMENT-SIGNATURE": sign_payment(account, quote)})
        if r.status_code != 200:
            raise SystemExit(f"Payment not accepted ({r.status_code}): {r.text}")
        paid = r.json()
        print(f"Paid: https://basescan.org/tx/{paid['payment']['transaction']}")
        print(f"status_url: {paid['status_url']}\nRendering...")

        url = wait_for_video(client, paid["status_url"])
        print(f"Done: {url}")
        with client.stream("GET", url) as video, open(args.out, "wb") as f:
            video.raise_for_status()
            for chunk in video.iter_bytes():
                f.write(chunk)
        print(f"Saved to {args.out}")


if __name__ == "__main__":
    sys.exit(main())
