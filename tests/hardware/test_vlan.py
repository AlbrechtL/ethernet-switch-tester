from __future__ import annotations

import time
from itertools import combinations
from pathlib import Path

import pytest

from ethernet_tester.topology import VlanScenario, load_topology


pytestmark = [pytest.mark.hardware, pytest.mark.uart, pytest.mark.vlan, pytest.mark.destructive]
VLAN_NAMESPACE_PREFIX = "ethvlan"


SCENARIO_IDS = tuple(
    scenario.id for scenario in load_topology(Path("config/openwrt-8port-topology.yaml")).vlan_scenarios
)


def _cleanup_namespaces(host_sudo_run, prefix: str) -> None:
    result = host_sudo_run("ip", "netns", "list", check=False)
    for line in result.stdout.splitlines():
        namespace = line.strip().split(" ", 1)[0]
        if namespace.startswith(prefix):
            host_sudo_run("ip", "netns", "del", namespace, check=False)


def _create_namespace_with_interface(host_sudo_run, namespace: str, interface: str, address: str) -> None:
    host_sudo_run("ip", "netns", "add", namespace)
    host_sudo_run("ip", "link", "set", interface, "netns", namespace)
    host_sudo_run("ip", "-n", namespace, "addr", "add", address, "dev", interface)
    host_sudo_run("ip", "-n", namespace, "link", "set", interface, "up")
    host_sudo_run("ip", "-n", namespace, "link", "set", "lo", "up")


def _apply_vlan_layout(dut_run, scenario: VlanScenario) -> None:
    dut_run("cp /etc/config/network /tmp/network.ethertester.bak")
    dut_run("uci set network.switch.vlan_filtering='1'")
    dut_run(f"uci set network.lan_vlan.ports='{' '.join(scenario.isolated_ports)}'")

    dut_run("uci add network bridge-vlan")
    dut_run("uci set network.@bridge-vlan[-1].device='switch'")
    dut_run(f"uci set network.@bridge-vlan[-1].vlan='{scenario.vlan_id}'")
    dut_run(
        f"uci set network.@bridge-vlan[-1].ports='{' '.join(f'{port}:u*' for port in scenario.member_ports)}'"
    )

    dut_run("uci commit network")
    dut_run("service network restart")
    time.sleep(8)


def _restore_network_layout(dut_run) -> None:
    dut_run(
        "test -f /tmp/network.ethertester.bak && cp /tmp/network.ethertester.bak /etc/config/network || true; "
        "rm -f /tmp/network.ethertester.bak; "
        "service network restart"
    )
    time.sleep(8)


def _wait_for_ping_success(host_sudo_run, namespace: str, target_ip: str, timeout_seconds: float = 15.0) -> None:
    deadline = time.monotonic() + timeout_seconds
    last_output = ""
    while time.monotonic() < deadline:
        result = host_sudo_run(
            "ip",
            "netns",
            "exec",
            namespace,
            "ping",
            "-c",
            "1",
            "-W",
            "2",
            target_ip,
            check=False,
        )
        if result.returncode == 0:
            return
        last_output = result.stderr or result.stdout
        time.sleep(1)
    raise AssertionError(f"Timed out waiting for ping from {namespace} to {target_ip}: {last_output}")


def _ping_once(host_sudo_run, namespace: str, target_ip: str):
    return host_sudo_run(
        "ip",
        "netns",
        "exec",
        namespace,
        "ping",
        "-c",
        "1",
        "-W",
        "2",
        target_ip,
        check=False,
    )


def _assert_member_connectivity(host_sudo_run, namespaces: dict[str, str], addresses: dict[str, str], ports: tuple[str, ...]) -> None:
    for left, right in combinations(ports, 2):
        _wait_for_ping_success(host_sudo_run, namespaces[left], addresses[right])
        _wait_for_ping_success(host_sudo_run, namespaces[right], addresses[left])


def _assert_vlan_isolation(
    host_sudo_run,
    namespaces: dict[str, str],
    addresses: dict[str, str],
    members: tuple[str, ...],
    isolated: tuple[str, ...],
) -> None:
    for member_port in members:
        for isolated_port in isolated:
            from_member = _ping_once(host_sudo_run, namespaces[member_port], addresses[isolated_port])
            assert from_member.returncode != 0, from_member.stdout

            from_isolated = _ping_once(host_sudo_run, namespaces[isolated_port], addresses[member_port])
            assert from_isolated.returncode != 0, from_isolated.stdout


@pytest.mark.parametrize("scenario_id", SCENARIO_IDS)
def test_vlan_isolates_ports_by_topology_scenario(dut_run, host_sudo_run, hardware_topology, scenario_id: str) -> None:
    port_map = {port.name: port.tester_interface for port in hardware_topology.ports}
    scenario = next(item for item in hardware_topology.vlan_scenarios if item.id == scenario_id)
    prefix = f"{VLAN_NAMESPACE_PREFIX}-{scenario.id}"
    all_ports = scenario.member_ports + scenario.isolated_ports
    namespaces = {port_name: f"{prefix}-{port_name}" for port_name in all_ports}
    addresses = {
        port_name: f"10.210.{scenario.vlan_id}.{index}/24"
        for index, port_name in enumerate(all_ports, start=1)
    }
    target_ips = {name: address.split("/", 1)[0] for name, address in addresses.items()}

    _cleanup_namespaces(host_sudo_run, VLAN_NAMESPACE_PREFIX)

    try:
        _apply_vlan_layout(dut_run, scenario)

        for port_name in all_ports:
            _create_namespace_with_interface(
                host_sudo_run,
                namespaces[port_name],
                port_map[port_name],
                addresses[port_name],
            )

        time.sleep(3)

        _assert_member_connectivity(
            host_sudo_run,
            namespaces,
            target_ips,
            scenario.member_ports,
        )
        _assert_member_connectivity(
            host_sudo_run,
            namespaces,
            target_ips,
            scenario.isolated_ports,
        )
        _assert_vlan_isolation(
            host_sudo_run,
            namespaces,
            target_ips,
            scenario.member_ports,
            scenario.isolated_ports,
        )
    finally:
        _cleanup_namespaces(host_sudo_run, VLAN_NAMESPACE_PREFIX)
        _restore_network_layout(dut_run)