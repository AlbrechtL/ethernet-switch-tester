from ethernet_tester.iperf import IperfRunResult
from ethernet_tester.results import summarize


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
