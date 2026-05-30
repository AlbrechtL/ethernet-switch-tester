from ethernet_tester.iperf import IperfRunResult
from ethernet_tester.results import summarize
from ethernet_tester.config import RunConfig


def _default_run_cfg(**overrides):
    cfg = {
        "namespace_prefix": "ethperf",
        "iperf_duration_seconds": 10,
        "iperf_port_base": 5201,
        "iperf_extra_args": [],
        "iperf_bidir": False,
        "pre_iperf_delay_seconds": 0.0,
        "expected_min_datarate_bps": None,
        "expected_max_datarate_bps": None,
        "timeout_seconds": 20,
        "protocol": "tcp",
    }
    cfg.update(overrides)
    return RunConfig(**cfg)


def test_summarize_success() -> None:
    payload = {
        "end": {
            "sum_sent": {"bits_per_second": 1000.0, "retransmits": 1},
            "sum_received": {"bits_per_second": 900.0},
        }
    }
    results = [
        IperfRunResult(
            pair_id="pair01",
            client_namespace="a",
            server_namespace="b",
            client_returncode=0,
            raw_output="{}",
            parsed=payload,
        )
    ]

    summary = summarize(results)
    assert summary.total_pairs == 1
    assert summary.success_pairs == 1
    assert summary.pair_summaries[0].tx_mbps == round(1000.0 / 1_000_000, 2)
    assert summary.pair_summaries[0].reverse_tx_mbps is None


def test_summarize_bidir_success() -> None:
    payload = {
        "end": {
            "sum_sent": {"bits_per_second": 1000.0, "retransmits": 1},
            "sum_received": {"bits_per_second": 900.0},
            "sum_sent_bidir": {"bits_per_second": 800.0, "retransmits": 2},
            "sum_received_bidir": {"bits_per_second": 700.0},
        }
    }
    results = [
        IperfRunResult(
            pair_id="pair01",
            client_namespace="a",
            server_namespace="b",
            client_returncode=0,
            raw_output="{}",
            parsed=payload,
        )
    ]

    summary = summarize(results)
    pair = summary.pair_summaries[0]
    assert pair.tx_mbps == round(1000.0 / 1_000_000, 2)
    assert pair.rx_mbps == round(900.0 / 1_000_000, 2)
    assert pair.retransmits == 1
    assert pair.reverse_tx_mbps == round(800.0 / 1_000_000, 2)
    assert pair.reverse_rx_mbps == round(700.0 / 1_000_000, 2)
    assert pair.reverse_retransmits == 2
    assert pair.aggregate_tx_mbps == round(1800.0 / 1_000_000, 2)
    assert pair.aggregate_rx_mbps == round(1600.0 / 1_000_000, 2)


def test_summarize_bidir_reverse_schema_success() -> None:
    payload = {
        "end": {
            "sum_sent": {"bits_per_second": 1000.0, "retransmits": 1},
            "sum_received": {"bits_per_second": 900.0},
            "sum_sent_bidir_reverse": {"bits_per_second": 800.0, "retransmits": 2},
            "sum_received_bidir_reverse": {"bits_per_second": 700.0},
        }
    }
    results = [
        IperfRunResult(
            pair_id="pair01",
            client_namespace="a",
            server_namespace="b",
            client_returncode=0,
            raw_output="{}",
            parsed=payload,
        )
    ]

    summary = summarize(results)
    pair = summary.pair_summaries[0]
    assert pair.reverse_tx_mbps == round(800.0 / 1_000_000, 2)
    assert pair.reverse_rx_mbps == round(700.0 / 1_000_000, 2)
    assert pair.reverse_retransmits == 2
    assert pair.aggregate_tx_mbps == round(1800.0 / 1_000_000, 2)
    assert pair.aggregate_rx_mbps == round(1600.0 / 1_000_000, 2)


def test_summarize_failure_uses_iperf_error_message() -> None:
    results = [
        IperfRunResult(
            pair_id="pair01",
            client_namespace="a",
            server_namespace="b",
            client_returncode=1,
            raw_output="{}",
            parsed={"error": "No route to host"},
        )
    ]

    summary = summarize(results)
    assert summary.total_pairs == 1
    assert summary.success_pairs == 0
    assert summary.pair_summaries[0].error == "iperf error: No route to host"


def test_summarize_success_with_expected_datarate_range() -> None:
    payload = {
        "end": {
            "sum_sent": {"bits_per_second": 941_944_662.57, "retransmits": 0},
            "sum_received": {"bits_per_second": 941_448_804.27},
        }
    }
    results = [
        IperfRunResult(
            pair_id="pair01",
            client_namespace="a",
            server_namespace="b",
            client_returncode=0,
            raw_output="{}",
            parsed=payload,
        )
    ]

    summary = summarize(
        results,
        _default_run_cfg(
            expected_min_datarate_bps=900_000_000,
            expected_max_datarate_bps=1_000_000_000,
        ),
    )
    pair = summary.pair_summaries[0]

    assert pair.success
    assert pair.tx_bps is not None
    assert pair.rx_bps is not None
    assert 900_000_000 <= pair.tx_bps <= 1_000_000_000
    assert 900_000_000 <= pair.rx_bps <= 1_000_000_000


def test_summarize_fails_when_datarate_below_expected_min() -> None:
    payload = {
        "end": {
            "sum_sent": {"bits_per_second": 850_000_000.0, "retransmits": 0},
            "sum_received": {"bits_per_second": 860_000_000.0},
        }
    }
    results = [
        IperfRunResult(
            pair_id="pair01",
            client_namespace="a",
            server_namespace="b",
            client_returncode=0,
            raw_output="{}",
            parsed=payload,
        )
    ]

    summary = summarize(results, _default_run_cfg(expected_min_datarate_bps=900_000_000))
    pair = summary.pair_summaries[0]

    assert not pair.success
    assert pair.error == "Data rate below expected minimum: required >= 900000000 bps"
