# Morpho utilization

A small read-only script that measures how fully Morpho Blue lending markets on Ethereum are borrowed.

Utilization is borrowed assets divided by supplied assets. Morpho's AdaptiveCurveIRM is designed to keep that ratio near 90%. A market far below 90% has idle supply. A market far above 90% has little liquidity left for withdrawals.

## What it does

1. Asks Morpho's public Read API for listed Ethereum markets.
2. Reads each market's `totalSupplyAssets` and `totalBorrowAssets` from the Morpho contract `0xBBBBBbbBBb9cC5e90e3b3Af64bdAF62C37EEFFCb` through a public RPC.
3. Prints the largest markets by supply, with utilization and the gap versus 90%.

No wallet, no private key, and no transaction.

The on-chain `market()` view returns values as of the last interest accrual, not the current block. That is the same limitation Morpho documents for that function.

## Run

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python morpho_utilization.py
```

Optional flags: `--rpc`, `--min-supply`, `--limit`.

## Sample run, 26 December 2026

Largest listed Ethereum markets by loan-token supply, read from mainnet:

| Pair | LLTV | Utilization | Versus 90% target |
|---|---:|---:|---:|
| cbBTC/USDC | 86.0% | 92.8% | +2.8% |
| kBTC/PYUSD | 86.0% | 90.0% | 0.0% |
| wstETH/USDT | 86.0% | 78.6% | -11.4% |
| WBTC/USDC | 86.0% | 92.8% | +2.8% |

Most large markets sat near the 90% target. wstETH/USDT and WBTC/USDT were the clear exceptions in this run, with more idle supply than the interest-rate model aims for.
