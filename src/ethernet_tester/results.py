from __future__ import annotations

from dataclasses import asdict, dataclass

from ethernet_tester.iperf import IperfRunResult


@dataclass
class PairSummary:
    pair_id: str
    success: bool
    tx_bps: float | None
    rx_bps: float | None
    retransmits: int | None
    reverse_tx_bps: float | None
    reverse_rx_bps: float | None
    reverse_retransmits: int | None
    aggregate_tx_bps: float | None
    aggregate_rx_bps: float | None
    error: str | None


@dataclass
class RunSummary:
    total_pairs: int
    success_pairs: int
    failed_pairs: int
    pair_summaries: list[PairSummary]

    def to_dict(self) -> dict:
        return asdict(self)


def summarize(results: list[IperfRunResult]) -> RunSummary:
    pair_summaries: list[PairSummary] = []

    for result in results:
        if result.client_returncode != 0:
            pair_summaries.append(
                PairSummary(
                    pair_id=result.pair_id,
                    success=False,
                    tx_bps=None,
                    rx_bps=None,
                    retransmits=None,
                    reverse_tx_bps=None,
                    reverse_rx_bps=None,
                    reverse_retransmits=None,
                    aggregate_tx_bps=None,
                    aggregate_rx_bps=None,
                    error=f"iperf exit code {result.client_returncode}",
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

        parse_error = result.parsed.get("parse_error") if isinstance(result.parsed, dict) else True
        if parse_error:
            pair_summaries.append(
                PairSummary(
                    pair_id=result.pair_id,
                    success=False,
                    tx_bps=None,
                    rx_bps=None,
                    retransmits=None,
                    reverse_tx_bps=None,
                    reverse_rx_bps=None,
                    reverse_retransmits=None,
                    aggregate_tx_bps=None,
                    aggregate_rx_bps=None,
                    error="Could not parse iperf JSON output",
                )
            )
            continue

        pair_summaries.append(
            PairSummary(
                pair_id=result.pair_id,
                success=True,
                tx_bps=tx_bps,
                rx_bps=rx_bps,
                retransmits=retransmits,
                reverse_tx_bps=reverse_tx_bps,
                reverse_rx_bps=reverse_rx_bps,
                reverse_retransmits=reverse_retransmits,
                aggregate_tx_bps=aggregate_tx_bps,
                aggregate_rx_bps=aggregate_rx_bps,
                error=None,
            )
        )

    success_count = sum(1 for item in pair_summaries if item.success)
    return RunSummary(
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
