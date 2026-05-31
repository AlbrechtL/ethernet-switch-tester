# ethernet-switch-tester

Linux Ethernet validation toolkit for OpenWrt-based switches.

It combines:

- Throughput testing using Linux namespaces and `iperf3`
- Hardware-in-the-loop DUT testing over UART with `pytest` + `labgrid`
- Topology-driven VLAN isolation scenarios

## What Is Covered

- Concurrent multi-pair `iperf3` throughput checks
- Port admin up/down behavior on DUT switch ports
- VLAN isolation and intra-VLAN connectivity from topology scenarios
- Structured JSON reporting for throughput runs

## Requirements

- Linux host with:
	- `ip` (`iproute2`)
	- `iperf3`
	- `sudo` with non-interactive access for test commands (`sudo -n`)
- Python 3.9+
- Physical DUT + UART adapter for hardware tests

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Throughput CLI Usage

```bash
# Dry-run
sudo "$(which ethernet-tester)" run --config config/iperf-4-pairs-openwrt.yaml --dry-run

# Execute
sudo "$(which ethernet-tester)" run --config config/iperf-4-pairs-openwrt.yaml

# Cleanup stale namespaces
sudo "$(which ethernet-tester)" cleanup --prefix ethperf
```

Reports are written to `reports/ethernet-test-<timestamp>.json`.

## Hardware Test Setup (pytest + labgrid)

The hardware test flow uses these files:

- `labgrid/environment.yaml`: UART target definition (`RawSerialPort`, `SerialDriver`, `ShellDriver`)
- `config/openwrt-8port-topology.yaml`: DUT ports, host interface mapping, traffic pairs, VLAN scenarios
- `tests/hardware/`: hardware test suite (`test_smoke.py`, `test_port_link.py`, `test_vlan.py`)

Optional environment overrides:

```bash
export LABGRID_ENV=labgrid/environment.yaml
export ETHERNET_TESTER_TOPOLOGY=config/openwrt-8port-topology.yaml
```

## Running Tests

```bash
# All tests
./.venv/bin/python -m pytest

# Unit tests only
./.venv/bin/python -m pytest tests/test_config.py tests/test_openwrt.py tests/test_pairing.py tests/test_results.py tests/test_topology.py

# Hardware tests only
./.venv/bin/python -m pytest tests/hardware

# VLAN scenarios only
./.venv/bin/python -m pytest tests/hardware/test_vlan.py
```

Useful marker filtering:

```bash
./.venv/bin/python -m pytest -m hardware
./.venv/bin/python -m pytest -m "hardware and vlan"
./.venv/bin/python -m pytest -m "hardware and link"
```

## VLAN Scenario Model

VLAN tests are scenario-driven from `config/openwrt-8port-topology.yaml`.
Each scenario defines:

- `id`
- `vlan_id`
- `member_ports`
- `isolated_ports`

For each scenario, the test:

1. Applies UCI `bridge-vlan` config on the DUT
2. Creates host namespaces and assigns tester interfaces
3. Verifies connectivity within each group
4. Verifies isolation between member and isolated groups
5. Restores DUT network config and cleans up host namespaces

## Production Loop Script

Use the production wrapper for serial-numbered batch runs:

```bash
sudo ./scripts/production-test-loop.sh --config config/iperf-4-pairs-openwrt.yaml
```

Behavior:

- Prompts for serial number (`Enter serial (Ctrl+C to exit):`)
- Runs one throughput test per serial
- Renames report to `<serial>-ethernet-test-<timestamp>.json`
- Repeats until interrupted

Options:

- `--report-dir <dir>` (default: `reports`)
- `--tester-bin <path>` (or `ETHERNET_TESTER_BIN`)

## Notes

- Hardware tests marked `destructive` modify DUT network state and then restore it.
- Namespace cleanup targets `ethvlan-*` for VLAN tests and `ethperf*` for throughput runs.
- On this DUT class, rely on `ip link show` and `uci show network` for diagnostics.

## Disclaimer

This code was generated with AI assistance.
