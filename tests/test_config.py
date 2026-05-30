import pytest

from ethernet_tester.config import PairConfig, load_config, validate_pairs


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


def test_load_config_rejects_short_timeout(tmp_path) -> None:
    cfg_file = tmp_path / "invalid-timeout.yaml"
    cfg_file.write_text(
        """
run:
  namespace_prefix: ethperf
  iperf_duration_seconds: 60
  iperf_port_base: 5201
  iperf_extra_args: []
  iperf_bidir: false
  timeout_seconds: 45
  protocol: tcp

pairs:
  - id: pair01
    client_if: enp1s0f0
    server_if: enp1s0f1
    client_ip: 10.210.1.1/30
    server_ip: 10.210.1.2/30
""".strip(),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="timeout_seconds"):
        load_config(cfg_file)


def test_load_config_accepts_pre_iperf_delay_seconds(tmp_path) -> None:
    cfg_file = tmp_path / "with-delay.yaml"
    cfg_file.write_text(
        """
run:
  namespace_prefix: ethperf
  iperf_duration_seconds: 10
  iperf_port_base: 5201
  iperf_extra_args: []
  iperf_bidir: false
  pre_iperf_delay_seconds: 2.5
  timeout_seconds: 20
  protocol: tcp

pairs:
  - id: pair01
    client_if: enp1s0f0
    server_if: enp1s0f1
    client_ip: 10.210.1.1/30
    server_ip: 10.210.1.2/30
""".strip(),
        encoding="utf-8",
    )

    cfg = load_config(cfg_file)
    assert cfg.run.pre_iperf_delay_seconds == 2.5


def test_load_config_rejects_negative_pre_iperf_delay_seconds(tmp_path) -> None:
    cfg_file = tmp_path / "invalid-delay.yaml"
    cfg_file.write_text(
        """
run:
  namespace_prefix: ethperf
  iperf_duration_seconds: 10
  iperf_port_base: 5201
  iperf_extra_args: []
  iperf_bidir: false
  pre_iperf_delay_seconds: -1
  timeout_seconds: 20
  protocol: tcp

pairs:
  - id: pair01
    client_if: enp1s0f0
    server_if: enp1s0f1
    client_ip: 10.210.1.1/30
    server_ip: 10.210.1.2/30
""".strip(),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="pre_iperf_delay_seconds"):
        load_config(cfg_file)


    def test_load_config_accepts_expected_datarate_thresholds(tmp_path) -> None:
        cfg_file = tmp_path / "with-rate-thresholds.yaml"
        cfg_file.write_text(
            """
    run:
      namespace_prefix: ethperf
      iperf_duration_seconds: 10
      iperf_port_base: 5201
      iperf_extra_args: []
      iperf_bidir: false
      pre_iperf_delay_seconds: 1
      expected_min_datarate_bps: 900000000
      expected_max_datarate_bps: 1000000000
      timeout_seconds: 20
      protocol: tcp

    pairs:
      - id: pair01
          client_if: enp1s0f0
          server_if: enp1s0f1
          client_ip: 10.210.1.1/30
          server_ip: 10.210.1.2/30
    """.strip(),
            encoding="utf-8",
        )

        cfg = load_config(cfg_file)
        assert cfg.run.expected_min_datarate_bps == 900000000
        assert cfg.run.expected_max_datarate_bps == 1000000000


    def test_load_config_rejects_min_datarate_above_max(tmp_path) -> None:
        cfg_file = tmp_path / "invalid-rate-thresholds.yaml"
        cfg_file.write_text(
            """
    run:
      namespace_prefix: ethperf
      iperf_duration_seconds: 10
      iperf_port_base: 5201
      iperf_extra_args: []
      iperf_bidir: false
      expected_min_datarate_bps: 1000000000
      expected_max_datarate_bps: 900000000
      timeout_seconds: 20
      protocol: tcp

    pairs:
      - id: pair01
          client_if: enp1s0f0
          server_if: enp1s0f1
          client_ip: 10.210.1.1/30
          server_ip: 10.210.1.2/30
    """.strip(),
            encoding="utf-8",
        )

        with pytest.raises(ValueError, match="expected_min_datarate_bps"):
            load_config(cfg_file)
