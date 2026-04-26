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
    assert summary.pair_summaries[0].tx_bps == 1000.0
