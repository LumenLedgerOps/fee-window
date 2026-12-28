"""Compare recent charged fee percentiles with the ledger base fee in stroops."""

import argparse
import json
import sys
from urllib.request import urlopen

URL = "https://horizon-testnet.stellar.org/fee_stats"


def natural(value):
    if (
        type(value) not in (str, int)
        or not str(value).isascii()
        or not str(value).isdigit()
    ):
        raise ValueError("expected a non-negative integer")
    return int(value)


def analyze(data):
    base = natural(data["last_ledger_base_fee"])
    charged = data["fee_charged"]
    if not base or not isinstance(charged, dict):
        raise ValueError("expected positive base and fee distribution")
    result = {}
    previous = 0
    for key in ("p50", "p90", "p99"):
        if key in charged:
            value = natural(charged[key])
            if value < previous:
                raise ValueError("decreasing percentiles")
            result[key] = {"charged": value, "above_base": value - base}
            previous = value
    if not result:
        raise ValueError("no supported percentiles")
    return result


def compare(before, after):
    common = before.keys() & after.keys()
    if not common:
        raise ValueError("no shared percentiles")
    return {
        "delta": {
            k: {field: after[k][field] - before[k][field] for field in after[k]}
            for k in common
        },
        "only_before": sorted(before.keys() - after.keys()),
        "only_after": sorted(after.keys() - before.keys()),
    }


def fetch(url):
    with urlopen(url, timeout=20) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--testnet",
        action="store_true",
        help="read from Stellar Testnet instead of stdin",
    )
    parser.add_argument(
        "--baseline",
        metavar="FILE",
        help="compare against an earlier raw Horizon response",
    )
    args = parser.parse_args()
    try:
        data = fetch(URL) if args.testnet else json.load(sys.stdin)
        result = analyze(data)
        if args.baseline:
            with open(args.baseline, encoding="utf-8") as stream:
                result = compare(analyze(json.load(stream)), result)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except (OSError, KeyError, ValueError, TypeError, ArithmeticError) as error:
        print(f"Cannot process Horizon data: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
