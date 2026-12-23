---
name: tappytake-x402
description: >-
  Generate 5, 15 or 30-second AI videos with synchronized dialogue, SFX, and music via
  TappyTake using x402 v2 (Base USDC). No account, no signup, and no API key
  required — autonomous AI agents pay per video via HTTP 402 + EIP-3009.
---

# TappyTake x402 Video Generation

Use TappyTake's x402 v2 endpoint to generate finished 5, 15 or 30-second MP4 videos with synchronized sound directly from an EVM wallet holding Base USDC.

## Endpoints

- **Discovery metadata**: `GET https://api.tappytake.com/x402/info`
- **Create video (x402 v2)**: `POST https://api.tappytake.com/x402/videos`
- **Poll status**: `GET <status_url>` returned by `POST /x402/videos` (24h scoped token, no API key needed)

## Request Body

```json
{
  "prompt": "Slow push-in on an iced latte on a sunlit marble counter, 35mm lens. Audio: cafe ambience, gentle acoustic guitar.",
  "duration": 5,
  "resolution": "720p",
  "ratio": "9:16"
}
```

- `duration`: `5`, `15` or `30` seconds. Default `5`, the cheapest.
- `resolution`: `"720p"` (default) or `"1080p"`
- `ratio`: `"16:9"` (default), `"9:16"`, `"1:1"`, `"4:3"`, `"3:4"`, `"21:9"`
- A quote with an `error` field means the body is wrong and the price is for the default 5s video: fix the body, don't pay. Paying anyway is refused with `422` and not charged.

Prices in USDC (720p / 1080p): 5 s 0.49 / 0.79, 15 s 0.99 / 1.49, 30 s 2.49 / 5.99. The `402` quote is authoritative.

## Payment Flow (x402 v2, Zero Gas for Agent)

1. Send `POST https://api.tappytake.com/x402/videos` without a payment header.
2. Receive `HTTP 402 Payment Required` with a base64 JSON `PAYMENT-REQUIRED` header specifying `network`, `asset` (Base USDC), `amount` (6-decimal atomic units), and `payTo`.
3. Check that the quote is USDC on Base and within the user's budget, then sign an EIP-3009 `TransferWithAuthorization` payload offline. Ask the user first if it is above their budget.
4. Retry `POST https://api.tappytake.com/x402/videos` with `PAYMENT-SIGNATURE: <base64_payload>`.
   - `503 render_unavailable`: not charged; the same signature can be sent again.
   - `429 payment_in_progress`: one payment per wallet at a time; wait a few seconds and retry.
   - `409 payment_already_used`: sign a new payment for another video.
   - Allow at least 90 seconds before timing out, so you don't lose the `status_url` of a paid video.
5. Receive `HTTP 200` with `{ "video": {...}, "payment": {...}, "status_url": "..." }`.
6. Poll `status_url` every 10-30 seconds until `status` is `"succeeded"` and read the MP4 download URL.
