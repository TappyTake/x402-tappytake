# TappyTake x402: pay-per-video for AI agents

Let an AI agent buy its own videos. One HTTP request, paid in USDC on Base, returns a finished clip with dialogue, sound effects and music. No signup, no API key, and no ETH needed for gas.

## Prices

| Length | 720p | 1080p |
|---|---|---|
| 5 s | $0.49 | $0.79 |
| 15 s | $0.99 | $1.49 |
| 30 s | $2.49 | $5.99 |

The `402` quote is always the current price. Live list: <https://api.tappytake.com/x402/info>

## Quickstart (Python)

```bash
pip install httpx eth-account
export AGENT_PRIVATE_KEY=0x...
python example.py "A brass robot barista slides a coffee across a neon-lit counter"
```

This pays **real money**: $0.49 for the default 5-second clip. The script signs nothing above `--max-usdc` (default 0.50), so a longer clip needs a higher limit:

```bash
python example.py --duration 30 --max-usdc 2.49 "..."
```

Use a separate wallet that holds only what the agent may spend, and never commit its key.

## How it works

1. `POST https://api.tappytake.com/x402/videos` answers `402 Payment Required` with an x402 v2 quote in the `PAYMENT-REQUIRED` header.
2. The agent signs an EIP-3009 `TransferWithAuthorization` offline and sends the same request again with a `PAYMENT-SIGNATURE` header.
3. TappyTake checks the payment on chain, starts the render, and only then collects. If the render is not accepted, you are not charged.
4. Poll the returned `status_url` (valid for 24 hours) until `status` is `succeeded`, then download `video_url`.

If a render fails after payment, we review it and refund by hand: support@tappytake.com.

## Use it as an agent skill

[`SKILL.md`](SKILL.md) describes the endpoint for coding agents that load skills. Copy this folder into your agent's skills directory.

## Links

- Docs: <https://tappytake.com/developers#x402>
- OpenAPI: <https://api.tappytake.com/openapi.json>
- For LLMs: <https://tappytake.com/llms.txt>
