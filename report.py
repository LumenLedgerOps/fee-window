import argparse
import json
import sys
from urllib.request import urlopen

URL = 'https://horizon-testnet.stellar.org/fee_stats'


def analyze(data):
    rows = data
    base = int(rows['last_ledger_base_fee'])
    if base <= 0:
        raise ValueError('expected positive base fee')
    return {key: dict(charged=int(value), above_base=int(value)-base)
            for key, value in rows['fee_charged'].items()
            if key in ('p50', 'p90', 'p99')}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--testnet", action="store_true")
    args = parser.parse_args()
    try:
        if args.testnet:
            with urlopen(URL, timeout=20) as response:
                data = json.load(response)
        else:
            data = json.load(sys.stdin)
        print(json.dumps(analyze(data), indent=2, sort_keys=True))
    except (OSError, KeyError, ValueError, TypeError, ArithmeticError) as error:
        sys.exit(f"Cannot process Horizon data: {error}")
