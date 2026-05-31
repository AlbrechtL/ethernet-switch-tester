from __future__ import annotations

import argparse
import asyncio
import json
import os
import signal
import sys
from datetime import datetime, timezone
from pathlib import Path

from ethernet_tester.config import load_config
from ethernet_tester.iperf import run_parallel_iperf
from ethernet_tester.netns import cleanup_pair, cleanup_prefix, ensure_interfaces_exist, setup_pair_network
from ethernet_tester.results import summarize


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Ethernet namespace iperf3 tester")
    sub = parser.add_subparsers(dest="command", required=True)

    run_cmd = sub.add_parser("run", help="Run namespace-isolated iperf tests")
    run_cmd.add_argument("--config", required=True, help="Path to YAML config")
    run_cmd.add_argument("--dry-run", action="store_true", help="Validate and print plan")
    run_cmd.add_argument(
        "--report-dir",
        default="reports",
        help="Directory where JSON report will be written",
    )

    cleanup_cmd = sub.add_parser("cleanup", help="Delete stale namespaces by prefix")
    cleanup_cmd.add_argument("--prefix", required=True, help="Namespace prefix")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "run":
        asyncio.run(run_command(args.config, args.dry_run, args.report_dir))
        return

    if args.command == "cleanup":
        asyncio.run(cleanup_prefix(args.prefix))
        print(f"Cleanup completed for prefix: {args.prefix}")
        return

    parser.error(f"Unsupported command: {args.command}")


async def run_command(config_path: str, dry_run: bool, report_dir: str) -> None:
    cfg = load_config(config_path)

    if os.geteuid() != 0:
        raise SystemExit("This tool must run as root for namespace/link operations")

    await ensure_interfaces_exist(cfg.pairs)

    if dry_run:
        print("Dry run successful. Planned pairs:")
        for idx, pair in enumerate(cfg.pairs):
            port = cfg.run.iperf_port_base + idx
            print(
                f"- {pair.id}: {pair.client_if} ({pair.client_ip}) -> "
                f"{pair.server_if} ({pair.server_ip}) on port {port}"
            )
        return

    namespace_by_pair = {}

    # Ensure Ctrl+C still triggers namespace cleanup.
    interrupted = {"value": False}

    def _mark_interrupted(_signum: int, _frame: object) -> None:
        interrupted["value"] = True

    signal.signal(signal.SIGINT, _mark_interrupted)
    signal.signal(signal.SIGTERM, _mark_interrupted)

    try:
        for pair in cfg.pairs:
            ns_pair = await setup_pair_network(pair, cfg.run)
            namespace_by_pair[pair.id] = ns_pair

        if cfg.run.pre_iperf_delay_seconds > 0:
            await asyncio.sleep(cfg.run.pre_iperf_delay_seconds)

        results, servers = await run_parallel_iperf(cfg.pairs, cfg.run, namespace_by_pair)

        for server in servers:
            if server.returncode is None:
                server.terminate()
                await server.wait()

        summary = summarize(results, cfg.run)
        out_dir = Path(report_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        report_file = out_dir / f"ethernet-test-{timestamp}.json"
        report_file.write_text(json.dumps(summary.to_dict(), indent=2), encoding="utf-8")

        print(json.dumps(summary.to_dict(), indent=2))
        print(f"Report written to {report_file}")

        if interrupted["value"]:
            raise RuntimeError("Interrupted during run")
    finally:
        for ns_pair in namespace_by_pair.values():
            await cleanup_pair(ns_pair)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
