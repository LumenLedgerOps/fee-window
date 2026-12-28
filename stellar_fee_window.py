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


def check_ceiling(percentiles, ceiling):
    limit = natural(ceiling)
    return {
        "ceiling": limit,
        "percentiles": percentiles,
        "excess": {
            key: item["charged"] - limit
            for key, item in percentiles.items()
            if item["charged"] > limit
        },
    }


def fetch(url):
    with urlopen(url, timeout=20) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version="%(prog)s 0.2.0")
    parser.add_argument(
        "--save-input", metavar="PATH", help="write replayable input JSON to a new file"
    )
    network = parser.add_mutually_exclusive_group()
    network.add_argument(
        "--mainnet",
        action="store_true",
        help="read public Stellar network data via Horizon",
    )
    network.add_argument(
        "--testnet",
        action="store_true",
        help="read from Stellar Testnet instead of stdin",
    )
    parser.add_argument(
        "--baseline",
        metavar="FILE",
        help="compare against an earlier raw Horizon response",
    )
    parser.add_argument(
        "--ceiling",
        type=natural,
        metavar="STROOPS",
        help="exit 2 when a supported charged percentile exceeds the ceiling",
    )
    args = parser.parse_args()
    if args.baseline and args.ceiling is not None:
        parser.error("use --baseline and --ceiling separately")

    try:
        endpoint = (
            URL.replace("horizon-testnet.stellar.org", "horizon.stellar.org")
            if args.mainnet
            else URL
        )
        data = fetch(endpoint) if args.testnet or args.mainnet else json.load(sys.stdin)
        result = analyze(data)
        if args.ceiling is not None:
            result = check_ceiling(result, args.ceiling)
        if args.baseline:
            with open(args.baseline, encoding="utf-8") as stream:
                result = compare(analyze(json.load(stream)), result)
        output = json.dumps(result, indent=2, sort_keys=True)
        if args.save_input:
            with open(args.save_input, "x", encoding="utf-8") as stream:
                json.dump(data, stream)
                stream.write("\n")
        print(output)
        return 2 if args.ceiling is not None and result["excess"] else 0
    except (OSError, KeyError, ValueError, TypeError, ArithmeticError) as error:
        print(f"Cannot process Horizon data: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
