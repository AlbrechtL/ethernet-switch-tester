from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class UartConfig:
    device: str
    baudrate: int
    prompt: str


@dataclass(frozen=True)
class DutConfig:
    name: str
    backend: str
    uart: UartConfig


@dataclass(frozen=True)
class PortConfig:
    name: str
    tester_interface: str
    role: str | None


@dataclass(frozen=True)
class BaselineProfile:
    name: str
    throughput_mbps: float
    min_percentage: float


@dataclass(frozen=True)
class TrafficPair:
    id: str
    source_port: str
    destination_port: str
    baseline_profile: str


@dataclass(frozen=True)
class VlanScenario:
    id: str
    vlan_id: int
    member_ports: tuple[str, ...]
    isolated_ports: tuple[str, ...]


@dataclass(frozen=True)
class TopologyConfig:
    dut: DutConfig
    ports: tuple[PortConfig, ...]
    baseline_profiles: dict[str, BaselineProfile]
    traffic_pairs: tuple[TrafficPair, ...]
    vlan_scenarios: tuple[VlanScenario, ...]


def _required_mapping(section: dict[str, Any], key: str) -> dict[str, Any]:
    value = section.get(key)
    if not isinstance(value, dict):
        raise ValueError(f"Invalid or missing mapping field: {key}")
    return value


def _required_string(section: dict[str, Any], key: str) -> str:
    value = section.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Invalid or missing string field: {key}")
    return value.strip()


def _required_positive_int(section: dict[str, Any], key: str) -> int:
    value = section.get(key)
    if not isinstance(value, int) or value <= 0:
        raise ValueError(f"Invalid or missing positive int field: {key}")
    return value


def _required_positive_float(section: dict[str, Any], key: str) -> float:
    value = section.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or float(value) <= 0:
        raise ValueError(f"Invalid or missing positive number field: {key}")
    return float(value)


def _required_percentage(section: dict[str, Any], key: str) -> float:
    value = _required_positive_float(section, key)
    if value > 100:
        raise ValueError(f"Invalid percentage field: {key}")
    return value


def _optional_string(section: dict[str, Any], key: str) -> str | None:
    value = section.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Invalid string field: {key}")
    return value.strip()


def _required_string_list(section: dict[str, Any], key: str) -> tuple[str, ...]:
    value = section.get(key)
    if not isinstance(value, list) or not value or not all(isinstance(item, str) and item.strip() for item in value):
        raise ValueError(f"Invalid or missing list[str] field: {key}")
    return tuple(item.strip() for item in value)


def _ensure_list_of_mappings(value: list[Any], key: str) -> list[dict[str, Any]]:
    if not all(isinstance(item, dict) for item in value):
        raise ValueError(f"All entries in {key} must be mappings")
    return value


def load_topology(path: str | Path) -> TopologyConfig:
    path_obj = Path(path)
    if not path_obj.exists():
        raise FileNotFoundError(f"Topology file not found: {path_obj}")

    with path_obj.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}

    if not isinstance(data, dict):
        raise ValueError("Topology root must be a mapping")

    dut_raw = _required_mapping(data, "dut")
    uart_raw = _required_mapping(dut_raw, "uart")
    ports_raw = data.get("ports")
    baselines_raw = data.get("baseline_profiles")
    pairs_raw = data.get("traffic_pairs")
    vlan_raw = data.get("vlan_scenarios", [])

    if not isinstance(ports_raw, list) or not ports_raw:
        raise ValueError("Missing ports section")
    if not isinstance(baselines_raw, list) or not baselines_raw:
        raise ValueError("Missing baseline_profiles section")
    if not isinstance(pairs_raw, list) or not pairs_raw:
        raise ValueError("Missing traffic_pairs section")
    if not isinstance(vlan_raw, list):
        raise ValueError("Invalid vlan_scenarios section")

    dut = DutConfig(
        name=_required_string(dut_raw, "name"),
        backend=_required_string(dut_raw, "backend"),
        uart=UartConfig(
            device=_required_string(uart_raw, "device"),
            baudrate=_required_positive_int(uart_raw, "baudrate"),
            prompt=_required_string(uart_raw, "prompt"),
        ),
    )

    ports = tuple(
        PortConfig(
            name=_required_string(item, "name"),
            tester_interface=_required_string(item, "tester_interface"),
            role=_optional_string(item, "role"),
        )
        for item in _ensure_list_of_mappings(ports_raw, "ports")
    )

    baseline_profiles = {
        profile.name: profile
        for profile in (
            BaselineProfile(
                name=_required_string(item, "name"),
                throughput_mbps=_required_positive_float(item, "throughput_mbps"),
                min_percentage=_required_percentage(item, "min_percentage"),
            )
            for item in _ensure_list_of_mappings(baselines_raw, "baseline_profiles")
        )
    }

    traffic_pairs = tuple(
        TrafficPair(
            id=_required_string(item, "id"),
            source_port=_required_string(item, "source_port"),
            destination_port=_required_string(item, "destination_port"),
            baseline_profile=_required_string(item, "baseline_profile"),
        )
        for item in _ensure_list_of_mappings(pairs_raw, "traffic_pairs")
    )

    vlan_scenarios = tuple(
        VlanScenario(
            id=_required_string(item, "id"),
            vlan_id=_required_positive_int(item, "vlan_id"),
            member_ports=_required_string_list(item, "member_ports"),
            isolated_ports=_required_string_list(item, "isolated_ports") if "isolated_ports" in item else (),
        )
        for item in _ensure_list_of_mappings(vlan_raw, "vlan_scenarios")
    )

    _validate_topology(ports, baseline_profiles, traffic_pairs, vlan_scenarios)

    return TopologyConfig(
        dut=dut,
        ports=ports,
        baseline_profiles=baseline_profiles,
        traffic_pairs=traffic_pairs,
        vlan_scenarios=vlan_scenarios,
    )


def _validate_topology(
    ports: tuple[PortConfig, ...],
    baseline_profiles: dict[str, BaselineProfile],
    traffic_pairs: tuple[TrafficPair, ...],
    vlan_scenarios: tuple[VlanScenario, ...],
) -> None:
    seen_ports = set()
    seen_interfaces = set()
    for port in ports:
        if port.name in seen_ports:
            raise ValueError(f"Duplicate port name: {port.name}")
        seen_ports.add(port.name)

        if port.tester_interface in seen_interfaces:
            raise ValueError(f"Tester interface reused across ports: {port.tester_interface}")
        seen_interfaces.add(port.tester_interface)

    seen_pair_ids = set()
    for pair in traffic_pairs:
        if pair.id in seen_pair_ids:
            raise ValueError(f"Duplicate traffic pair id: {pair.id}")
        seen_pair_ids.add(pair.id)

        if pair.source_port == pair.destination_port:
            raise ValueError(f"Traffic pair {pair.id} uses the same port on both ends")
        if pair.source_port not in seen_ports:
            raise ValueError(f"Unknown source port in traffic pair {pair.id}: {pair.source_port}")
        if pair.destination_port not in seen_ports:
            raise ValueError(
                f"Unknown destination port in traffic pair {pair.id}: {pair.destination_port}"
            )
        if pair.baseline_profile not in baseline_profiles:
            raise ValueError(
                f"Unknown baseline profile in traffic pair {pair.id}: {pair.baseline_profile}"
            )

    seen_vlan_ids = set()
    for scenario in vlan_scenarios:
        if scenario.id in seen_vlan_ids:
            raise ValueError(f"Duplicate VLAN scenario id: {scenario.id}")
        seen_vlan_ids.add(scenario.id)

        for port_name in scenario.member_ports + scenario.isolated_ports:
            if port_name not in seen_ports:
                raise ValueError(f"Unknown port in VLAN scenario {scenario.id}: {port_name}")
