"""Read Morpho Blue market utilization from Ethereum mainnet.

Market IDs come from Morpho's public Read API. Supply, borrow, and token
symbols are read from the chain through a public RPC. No wallet is used
and no transaction is sent.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass

from web3 import Web3

MORPHO = Web3.to_checksum_address("0xBBBBBbbBBb9cC5e90e3b3Af64bdAF62C37EEFFCb")
API = "https://api.morpho.org/v0/blue/markets"
DEFAULT_RPC = "https://ethereum.publicnode.com"
TARGET_UTILIZATION = 0.90  # AdaptiveCurveIRM target, Morpho docs

MORPHO_ABI = [
    {
        "inputs": [{"internalType": "bytes32", "name": "id", "type": "bytes32"}],
        "name": "market",
        "outputs": [
            {"internalType": "uint128", "name": "totalSupplyAssets", "type": "uint128"},
            {"internalType": "uint128", "name": "totalSupplyShares", "type": "uint128"},
            {"internalType": "uint128", "name": "totalBorrowAssets", "type": "uint128"},
            {"internalType": "uint128", "name": "totalBorrowShares", "type": "uint128"},
            {"internalType": "uint128", "name": "lastUpdate", "type": "uint128"},
            {"internalType": "uint128", "name": "fee", "type": "uint128"},
        ],
        "stateMutability": "view",
        "type": "function",
    }
]

ERC20_ABI = [
    {
        "inputs": [],
        "name": "symbol",
        "outputs": [{"internalType": "string", "name": "", "type": "string"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [],
        "name": "decimals",
        "outputs": [{"internalType": "uint8", "name": "", "type": "uint8"}],
        "stateMutability": "view",
        "type": "function",
    },
]


@dataclass
class MarketRow:
    market_id: str
    pair: str
    lltv: float
    supply: float
    borrow: float
    utilization: float | None


def fetch_listed_markets(chain_id: int = 1) -> list[dict]:
    markets: list[dict] = []
    cursor = None
    while True:
        query = {"chain_id": str(chain_id), "listed": "true", "limit": "100"}
        if cursor:
            query["cursor"] = cursor
        url = API + "?" + urllib.parse.urlencode(query)
        with urllib.request.urlopen(url, timeout=30) as response:
            payload = json.loads(response.read().decode())
        markets.extend(payload.get("data") or [])
        cursor = payload.get("cursor")
        if not cursor:
            break
    return markets


def token_meta(w3: Web3, address: str, cache: dict) -> tuple[str, int]:
    key = address.lower()
    if key in cache:
        return cache[key]
    contract = w3.eth.contract(address=Web3.to_checksum_address(address), abi=ERC20_ABI)
    try:
        symbol = contract.functions.symbol().call()
    except Exception:
        symbol = address[:10]
    try:
        decimals = int(contract.functions.decimals().call())
    except Exception:
        decimals = 18
    cache[key] = (symbol, decimals)
    return cache[key]


def read_markets(rpc: str, min_supply: float) -> list[MarketRow]:
    w3 = Web3(Web3.HTTPProvider(rpc, request_kwargs={"timeout": 30}))
    if not w3.is_connected():
        raise SystemExit(f"RPC did not respond: {rpc}")

    morpho = w3.eth.contract(address=MORPHO, abi=MORPHO_ABI)
    cache: dict = {}
    rows: list[MarketRow] = []

    for item in fetch_listed_markets():
        market_id = item["market_id"]
        supply_raw, _, borrow_raw, _, _, _ = morpho.functions.market(market_id).call()
        loan_symbol, loan_decimals = token_meta(w3, item["loan_token"], cache)
        collateral_symbol, _ = token_meta(w3, item["collateral_token"], cache)
        scale = 10 ** loan_decimals
        supply = supply_raw / scale
        borrow = borrow_raw / scale
        if supply < min_supply:
            continue
        utilization = (borrow / supply) if supply else None
        rows.append(
            MarketRow(
                market_id=market_id,
                pair=f"{collateral_symbol}/{loan_symbol}",
                lltv=int(item["lltv_wad"]) / 1e18,
                supply=supply,
                borrow=borrow,
                utilization=utilization,
            )
        )

    rows.sort(key=lambda row: row.supply, reverse=True)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Morpho Blue utilization from Ethereum mainnet")
    parser.add_argument("--rpc", default=DEFAULT_RPC)
    parser.add_argument("--min-supply", type=float, default=1000.0, help="Skip markets below this loan-token supply")
    parser.add_argument("--limit", type=int, default=15)
    args = parser.parse_args()

    rows = read_markets(args.rpc, args.min_supply)
    if not rows:
        print("No listed markets met the supply floor.", file=sys.stderr)
        raise SystemExit(1)

    print(f"Morpho Blue on Ethereum  |  RPC {args.rpc}")
    print(f"Utilization target used by AdaptiveCurveIRM: {TARGET_UTILIZATION:.0%}")
    print(f"{'pair':<22} {'lltv':>6} {'supply':>16} {'borrow':>16} {'util':>8} {'vs 90%':>8}")
    for row in rows[: args.limit]:
        util = "n/a" if row.utilization is None else f"{row.utilization:.1%}"
        gap = "n/a" if row.utilization is None else f"{(row.utilization - TARGET_UTILIZATION):+.1%}"
        print(
            f"{row.pair:<22} {row.lltv:>6.1%} {row.supply:>16,.2f} {row.borrow:>16,.2f} {util:>8} {gap:>8}"
        )


if __name__ == "__main__":
    main()
