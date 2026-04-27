# ethernet-switch-tester

Linux Ethernet performance test harness using network namespaces and `iperf3`.

## Features

- Isolate each interface pair in dedicated namespaces.
- Run multiple `iperf3` pairs concurrently.
- Parse and aggregate `iperf3 --json` results.
- Provide dry-run and cleanup commands.

## Requirements

- Linux with `ip` (`iproute2`) and `iperf3` installed.
- Root privileges (or sufficient capabilities) for namespace and link operations.
- Python 3.9+

## Quick Start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .

ethernet-tester run --config config/example.yaml --dry-run
```

## Commands

- `ethernet-tester run --config <path>`: Execute test.
- `ethernet-tester run --config <path> --dry-run`: Validate and print actions.
- `ethernet-tester cleanup --prefix ethperf`: Remove leftover namespaces from previous runs.

## Notes

- This tool assumes each interface is dedicated to one test pair during a run.
- Use direct cables or known Layer-2 topology between paired ports.
- Set `run.iperf_bidir: true` in YAML to run `iperf3` in bidirectional mode (`--bidir`).

## Disclaimer

This code was generated with AI assistance.
