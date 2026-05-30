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

# sudo does not inherit the venv PATH, so pass the binary explicitly:
sudo "$(which ethernet-tester)" run --config config/example.yaml --dry-run
```

## Commands

- `sudo "$(which ethernet-tester)" run --config <path>`: Execute test.
- `sudo "$(which ethernet-tester)" run --config <path> --dry-run`: Validate and print actions.
- `sudo "$(which ethernet-tester)" cleanup --prefix ethperf`: Remove leftover namespaces from previous runs.

## Production Loop Script

Use the wrapper script for production testing where operators enter a serial number for each device:

```bash
sudo ./scripts/production-test-loop.sh --config config/iperf-2-pairs-usb.yaml
```

Behavior:

- Prompts for serial number (`Enter serial (Ctrl+C to exit):`).
- Runs `ethernet-tester run` once for that serial.
- Renames the generated report to `<serial>-ethernet-test-<timestamp>.json`.
- Repeats for the next serial until `Ctrl+C` is pressed.

Options:

- `--report-dir <dir>`: Final report directory (default: `reports`).
- `--tester-bin <path>`: Path to `ethernet-tester` binary (or set `ETHERNET_TESTER_BIN`).

## Notes

- This tool assumes each interface is dedicated to one test pair during a run.
- Use direct cables or known Layer-2 topology between paired ports.
- Set `run.iperf_bidir: true` in YAML to run `iperf3` in bidirectional mode (`--bidir`).
- Set `run.pre_iperf_delay_seconds` in YAML to wait after namespace/interface setup and before `iperf3` starts.
- Set `run.expected_min_datarate_mbps` and `run.expected_max_datarate_mbps` in YAML to enforce throughput expectations.

## Disclaimer

This code was generated with AI assistance.
