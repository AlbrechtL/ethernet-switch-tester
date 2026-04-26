from ethernet_tester.pairing import auto_generate_pairs


def test_auto_generate_pairs_even_count() -> None:
    pairs = auto_generate_pairs(["enp1f0", "enp1f1", "enp2f0", "enp2f1"])
    assert pairs == [("enp1f0", "enp2f0"), ("enp1f1", "enp2f1")]
