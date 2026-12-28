# fee-window

Compare recent charged fee percentiles with the ledger base fee in stroops. Historical observations cannot predict inclusion or Soroban resource fees.

## Run

Use Python 3.11 or newer. No installation or keys are needed.

```sh
python3 report.py < example.json
python3 report.py --testnet
python3 -m unittest
```

The live command reads a single response from [fee_stats](https://horizon-testnet.stellar.org/fee_stats).
For offline analysis pipe a Horizon JSON response into standard input.
Use a single network and avoid overlapping records. No pagination or deduplication is performed.

## Example output

```json
{
  "p90": {
    "charged": 205,
    "above_base": 105
  }
}
```

## Contributing

Include a minimal synthetic Horizon fixture and a regression test with each behavior change.
Keep tests offline and avoid including private customer data.

Licensed under Apache-2.0.
