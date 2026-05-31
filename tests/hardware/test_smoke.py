import pytest


pytestmark = [pytest.mark.hardware, pytest.mark.uart]


def test_hardware_topology_defines_all_ports(hardware_topology) -> None:
    assert len(hardware_topology.ports) == 8
    assert hardware_topology.dut.uart.device == "/dev/ttyUSB1"


@pytest.mark.destructive
def test_uci_can_read_system_hostname(dut_uci) -> None:
    hostname = dut_uci.get("system.@system[0].hostname")

    assert hostname.strip()