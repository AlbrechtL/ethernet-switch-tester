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
                    error=f"iperf exit code {result.client_returncode}",
                )
            )
            continue

        end = result.parsed.get("end", {}) if isinstance(result.parsed, dict) else {}
        sent = end.get("sum_sent", {}) if isinstance(end, dict) else {}
        recv = end.get("sum_received", {}) if isinstance(end, dict) else {}

        tx_bps = _as_float(sent.get("bits_per_second"))
        rx_bps = _as_float(recv.get("bits_per_second"))
        retransmits = _as_int(sent.get("retransmits"))

        parse_error = result.parsed.get("parse_error") if isinstance(result.parsed, dict) else True
        if parse_error:
            pair_summaries.append(
                PairSummary(
                    pair_id=result.pair_id,
                    success=False,
                    tx_bps=None,
                    rx_bps=None,
                    retransmits=None,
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
