from ethernet_tester.config import PairConfig, validate_pairs


def test_validate_pairs_rejects_duplicate_interface() -> None:
    pairs = [
        PairConfig("p1", "enp1f0", "enp2f0", "10.0.0.1/30", "10.0.0.2/30"),
        PairConfig("p2", "enp1f0", "enp2f1", "10.0.1.1/30", "10.0.1.2/30"),
    ]

    try:
        validate_pairs(pairs)
        assert False, "Expected ValueError"
    except ValueError as exc:
        assert "Interface reused" in str(exc)
