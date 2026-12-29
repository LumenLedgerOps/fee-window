# fee-window

Compare recent charged fee percentiles with the ledger base fee in stroops. Historical observations cannot predict inclusion or Soroban resource fees.

## Check a fee spike

[Try the interactive demo](https://lumenledgerops.github.io/.github/#demo/fee-window) · [Open issues](https://github.com/LumenLedgerOps/fee-window/issues)

At a ceiling of 1,000 stroops, p99 exceeds the limit by 400. The CLI returns status 2 to signal that breach.

Choose **Download JSON** in the demo. From this repository, run the following with the downloaded file in your current directory. This example uses synthetic records and requires only Python 3.11 or newer.

```sh
python3 report.py --ceiling 1000 < fee-window-demo.snapshot.json
```

## Install the preview

From a source checkout on Python 3.11 or newer, run these commands in a virtual environment. The installed command has no runtime dependencies beyond Python.

```sh
python -m pip install .
stellar-fee-window --version
stellar-fee-window --testnet --save-input testnet.snapshot.json > first.json
stellar-fee-window < testnet.snapshot.json > replay.json
diff -u first.json replay.json
```

The last command should produce no differences. Use a fresh filename for each capture. The CLI refuses to replace an existing snapshot. A snapshot contains the input to the analysis, including any identifiers in the response. Keep it private when processing customer data.

Use `--mainnet` for read-only access to the public Stellar network. Without a network option the command reads stdin. Snapshots do not record the network, so keep the network name in your filename.

## Check a fee ceiling

```sh
stellar-fee-window --ceiling 200 < example.json
```

The example returns status 2 because the p90 charge of 205 exceeds the chosen ceiling by 5 stroops. Equality passes. The report retains each available p50, p90 and p99 and lists only breaches under `excess`. Missing percentiles are excluded. The ceiling applies to charged values, including the base fee. It does not cap transactions or predict fees. Run baseline comparisons separately. A valid report is printed even when the threshold is exceeded.

## Python integration

```python
import json
from pathlib import Path
from stellar_fee_window import analyze

snapshot = json.loads(Path("testnet.snapshot.json").read_text())
print(analyze(snapshot))
```

## Try it offline

Use Python 3.11 or newer with the standard library. Run from the repository root. The sample identifiers are synthetic.

```sh
python3 report.py < example.json
```

```json
{
  "p90": {
    "above_base": 105,
    "charged": 205
  }
}
```

## Compare fee snapshots with changing base fees

```sh
python3 report.py --baseline example.json < workflow.json
```

The p90 charged value rises from 205 to 260 stroops while the base rises from 100 to 120. The charged delta is 55 and the above-base delta is 35. New percentiles appear in only_after.

```json
{
  "delta": {
    "p90": {
      "above_base": 35,
      "charged": 55
    }
  },
  "only_after": [
    "p50",
    "p99"
  ],
  "only_before": []
}
```

Use raw fee_stats snapshots from the same network. The caller supplies chronological order. At least one of p50, p90 and p99 must overlap. The comparison subtracts the earlier value from the later one. Negative changes are valid. This is descriptive and cannot forecast inclusion.

## Review a local fee history

Pass an array of raw fee_stats responses on stdin with `--history`. Observations are ordered by numeric `last_ledger`; identical observations for one ledger are collapsed, while conflicting fee distributions for the same ledger are rejected. Each entry retains only percentiles present in that snapshot. Adjacent `change` objects use the same `compare()` semantics as the baseline mode, including `only_before` and `only_after` when a percentile is missing on one side.

```sh
python3 report.py --history < fee-history.json
```

The fixture is intentionally out of order and repeats ledger 10. Its base fee changes from 100 to 110 to 120 stroops. Between ledgers 9 and 10, p90 rises by 25 charged stroops and 15 above-base stroops; p50 is absent at ledger 10 and p99 first appears there.

```json
{
  "history": [
    {
      "last_ledger": 9,
      "percentiles": {
        "p50": {"charged": 100, "above_base": 0},
        "p90": {"charged": 205, "above_base": 105}
      },
      "change": null
    },
    {
      "last_ledger": 10,
      "percentiles": {
        "p90": {"charged": 230, "above_base": 120},
        "p99": {"charged": 300, "above_base": 190}
      },
      "change": {
        "delta": {
          "p90": {"charged": 25, "above_base": 15}
        },
        "only_before": ["p50"],
        "only_after": ["p99"]
      }
    },
    {
      "last_ledger": 11,
      "percentiles": {
        "p50": {"charged": 120, "above_base": 0},
        "p90": {"charged": 260, "above_base": 140},
        "p99": {"charged": 500, "above_base": 380}
      },
      "change": {
        "delta": {
          "p90": {"charged": 30, "above_base": 20},
          "p99": {"charged": 200, "above_base": 190}
        },
        "only_before": [],
        "only_after": ["p50"]
      }
    }
  ]
}
```

History mode is local-only and cannot be combined with `--baseline`, `--ceiling` or a network option. Without `--history`, the existing single-snapshot and baseline behavior is unchanged.

Add `--csv` to plain history mode for a spreadsheet-friendly rendering of the same validated, deduplicated history. Columns are `last_ledger`, then charged and above-base stroops for p50, p90 and p99 in that order. A percentile missing from a snapshot leaves both of its cells empty, while a real zero stays `0`. JSON remains the default, and `--csv` is rejected outside plain `--history` mode (for example with `--sustained-p90`).

```sh
python3 report.py --history --csv < fee-history.json
```

```csv
last_ledger,p50_charged,p50_above_base,p90_charged,p90_above_base,p99_charged,p99_above_base
9,100,0,205,105,,
10,,,230,120,300,190
11,120,0,260,140,500,380
```

## Alert on sustained p90 fee spikes

Combine `--sustained-p90` with `--min-ledgers` in local history mode. A run contains only consecutive ledger numbers whose p90 is strictly above the ceiling. Missing p90 values, gaps, equality and lower values end a run. Qualifying runs are reported once, including inclusive endpoints, length and peak p90; exit status 2 indicates at least one run.

```sh
python3 report.py --history --sustained-p90 220 --min-ledgers 2 < fee-history.json
```

The fixture is unordered and repeats ledger 10 identically. After ordering and deduplication, ledgers 10–11 form one qualifying run with peak p90 260. The `sustained_p90` portion of the report is:

```json
{
  "sustained_p90": {
    "ceiling": 220,
    "min_ledgers": 2,
    "runs": [
      {
        "start_ledger": 10,
        "end_ledger": 11,
        "length": 2,
        "peak_p90": 260
      }
    ]
  }
}
```

Both options are required and are rejected outside `--history`. This reports historical runs only; it does not poll or send notifications.

## Read Stellar Testnet

```sh
python3 report.py --testnet
```

[Inspect the raw Horizon response](https://horizon-testnet.stellar.org/fee_stats). The offline command expects the same JSON structure. Save the raw response to replay an observation later. Report output has a different structure.

The live query returns a single fee distribution.

The CLI writes JSON to stdout. Input and network errors return status 1 with a diagnostic on stderr. Invalid command options return status 2. The tool reads public data and never needs a wallet or signing key.

## Development

Run `python3 -m unittest -v` for the offline suite. See [contributing](CONTRIBUTING.md) for a project idea and how to report an unexpected result.

Licensed under [Apache-2.0](LICENSE).
