import pytest
from pathlib import Path

from ethernet_tester.topology import load_topology


def test_load_topology_accepts_openwrt_switch_definition(tmp_path) -> None:
    topology_file = tmp_path / "dut-topology.yaml"
    topology_file.write_text(
        """
dut:
  name: openwrt-switch
  backend: dsa
  uart:
    device: /dev/ttyUSB1
    baudrate: 115200
    prompt: '# '

ports:
  - name: lan1
    tester_interface: enp1s0f0
  - name: lan2
    tester_interface: enp1s0f1

baseline_profiles:
  - name: gigabit
    throughput_mbps: 940
    min_percentage: 95

traffic_pairs:
  - id: lan1-lan2
    source_port: lan1
    destination_port: lan2
    baseline_profile: gigabit

vlan_scenarios:
  - id: office
    vlan_id: 100
    member_ports: [lan1]
    isolated_ports: [lan2]
""".strip(),
        encoding="utf-8",
    )

    topology = load_topology(topology_file)

    assert topology.dut.uart.device == "/dev/ttyUSB1"
    assert topology.baseline_profiles["gigabit"].min_percentage == 95
    assert topology.traffic_pairs[0].source_port == "lan1"
    assert topology.vlan_scenarios[0].vlan_id == 100


def test_load_topology_rejects_unknown_pair_port(tmp_path) -> None:
    topology_file = tmp_path / "dut-topology.yaml"
    topology_file.write_text(
        """
dut:
  name: openwrt-switch
  backend: dsa
  uart:
    device: /dev/ttyUSB1
    baudrate: 115200
    prompt: '# '

ports:
  - name: lan1
    tester_interface: enp1s0f0

baseline_profiles:
  - name: gigabit
    throughput_mbps: 940
    min_percentage: 95

traffic_pairs:
  - id: invalid
    source_port: lan1
    destination_port: lan2
    baseline_profile: gigabit
""".strip(),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Unknown destination port"):
        load_topology(topology_file)


def test_repository_topology_template_loads() -> None:
    topology = load_topology(Path("config/openwrt-8port-topology.yaml"))

    assert topology.dut.backend == "dsa"
    assert len(topology.ports) == 8
    assert len(topology.traffic_pairs) == 4
    assert len(topology.vlan_scenarios) == 2
