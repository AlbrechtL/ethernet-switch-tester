from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone

from ethernet_tester.config import RunConfig
from ethernet_tester.iperf import IperfRunResult


@dataclass
class PairSummary:
    pair_id: str
    success: bool
    tx_mbps: float | None
    rx_mbps: float | None
    retransmits: int | None
    reverse_tx_mbps: float | None
    reverse_rx_mbps: float | None
    reverse_retransmits: int | None
    aggregate_tx_mbps: float | None
    aggregate_rx_mbps: float | None
    error: str | None


@dataclass
class RunSummary:
    timestamp: str
    total_pairs: int
    success_pairs: int
    failed_pairs: int
    pair_summaries: list[PairSummary]

    def to_dict(self) -> dict:
        return asdict(self)


def summarize(results: list[IperfRunResult], run_cfg: RunConfig | None = None) -> RunSummary:
    pair_summaries: list[PairSummary] = []

    for result in results:
        if result.client_returncode != 0:
            parsed_error = result.parsed.get("error") if isinstance(result.parsed, dict) else None
            error_message = (
                f"iperf error: {parsed_error}"
                if isinstance(parsed_error, str) and parsed_error.strip()
                else f"iperf exit code {result.client_returncode}"
            )
            pair_summaries.append(
                PairSummary(
                    pair_id=result.pair_id,
                    success=False,
                    tx_mbps=None,
                    rx_mbps=None,
                    retransmits=None,
                    reverse_tx_mbps=None,
                    reverse_rx_mbps=None,
                    reverse_retransmits=None,
                    aggregate_tx_mbps=None,
                    aggregate_rx_mbps=None,
                    error=error_message,
                )
            )
            continue

        end = result.parsed.get("end", {}) if isinstance(result.parsed, dict) else {}
        sent = end.get("sum_sent", {}) if isinstance(end, dict) else {}
        recv = end.get("sum_received", {}) if isinstance(end, dict) else {}
        reverse_sent = _pick_first_mapping(
            end,
            ["sum_sent_bidir", "sum_sent_bidir_reverse", "sum_sent_reverse"],
        )
        reverse_recv = _pick_first_mapping(
            end,
            ["sum_received_bidir", "sum_received_bidir_reverse", "sum_received_reverse"],
        )

        tx_bps = _as_float(sent.get("bits_per_second"))
        rx_bps = _as_float(recv.get("bits_per_second"))
        retransmits = _as_int(sent.get("retransmits"))
        reverse_tx_bps = _as_float(reverse_sent.get("bits_per_second"))
        reverse_rx_bps = _as_float(reverse_recv.get("bits_per_second"))
        reverse_retransmits = _as_int(reverse_sent.get("retransmits"))
        aggregate_tx_bps = _sum_optional(tx_bps, reverse_tx_bps)
        aggregate_rx_bps = _sum_optional(rx_bps, reverse_rx_bps)

        _BPS_TO_MBPS = 1_000_000.0

        def _to_mbps(v: float | None) -> float | None:
            return round(v / _BPS_TO_MBPS, 2) if v is not None else None

        tx_mbps = _to_mbps(tx_bps)
        rx_mbps = _to_mbps(rx_bps)
        reverse_tx_mbps = _to_mbps(reverse_tx_bps)
        reverse_rx_mbps = _to_mbps(reverse_rx_bps)
        aggregate_tx_mbps = _to_mbps(aggregate_tx_bps)
        aggregate_rx_mbps = _to_mbps(aggregate_rx_bps)

        parse_error = result.parsed.get("parse_error") if isinstance(result.parsed, dict) else True
        if parse_error:
            pair_summaries.append(
                PairSummary(
                    pair_id=result.pair_id,
                    success=False,
                    tx_mbps=None,
                    rx_mbps=None,
                    retransmits=None,
                    reverse_tx_mbps=None,
                    reverse_rx_mbps=None,
                    reverse_retransmits=None,
                    aggregate_tx_mbps=None,
                    aggregate_rx_mbps=None,
                    error="Could not parse iperf JSON output",
                )
            )
            continue

        expected_error = _validate_expected_datarate(
            tx_mbps=tx_mbps,
            rx_mbps=rx_mbps,
            min_mbps=run_cfg.expected_min_datarate_mbps if run_cfg else None,
            max_mbps=run_cfg.expected_max_datarate_mbps if run_cfg else None,
        )
        if expected_error:
            pair_summaries.append(
                PairSummary(
                    pair_id=result.pair_id,
                    success=False,
                    tx_mbps=tx_mbps,
                    rx_mbps=rx_mbps,
                    retransmits=retransmits,
                    reverse_tx_mbps=reverse_tx_mbps,
                    reverse_rx_mbps=reverse_rx_mbps,
                    reverse_retransmits=reverse_retransmits,
                    aggregate_tx_mbps=aggregate_tx_mbps,
                    aggregate_rx_mbps=aggregate_rx_mbps,
                    error=expected_error,
                )
            )
            continue

        pair_summaries.append(
            PairSummary(
                pair_id=result.pair_id,
                success=True,
                tx_mbps=tx_mbps,
                rx_mbps=rx_mbps,
                retransmits=retransmits,
                reverse_tx_mbps=reverse_tx_mbps,
                reverse_rx_mbps=reverse_rx_mbps,
                reverse_retransmits=reverse_retransmits,
                aggregate_tx_mbps=aggregate_tx_mbps,
                aggregate_rx_mbps=aggregate_rx_mbps,
                error=None,
            )
        )

    success_count = sum(1 for item in pair_summaries if item.success)
    return RunSummary(
        timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        total_pairs=len(pair_summaries),
        success_pairs=success_count,
        failed_pairs=len(pair_summaries) - success_count,
        pair_summaries=pair_summaries,
    )


def _as_float(value: object) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _as_int(value: object) -> int | None:
    if isinstance(value, int):
        return value
    return None


def _pick_first_mapping(payload: object, keys: list[str]) -> dict:
    if not isinstance(payload, dict):
        return {}

    for key in keys:
        value = payload.get(key)
        if isinstance(value, dict):
            return value

    return {}


def _sum_optional(left: float | None, right: float | None) -> float | None:
    values = [item for item in (left, right) if item is not None]
    if not values:
        return None
    return sum(values)


def _validate_expected_datarate(
    tx_mbps: float | None,
    rx_mbps: float | None,
    min_mbps: float | None,
    max_mbps: float | None,
) -> str | None:
    if min_mbps is None and max_mbps is None:
        return None

    if tx_mbps is None or rx_mbps is None:
        return "Could not validate expected data rate due to missing throughput values"

    if min_mbps is not None and (tx_mbps < min_mbps or rx_mbps < min_mbps):
        return f"Data rate below expected minimum: required >= {min_mbps:.2f} Mbps"

    if max_mbps is not None and (tx_mbps > max_mbps or rx_mbps > max_mbps):
        return f"Data rate above expected maximum: required <= {max_mbps:.2f} Mbps"

    return None
