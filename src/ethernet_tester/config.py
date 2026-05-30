from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class PairConfig:
    id: str
    client_if: str
    server_if: str
    client_ip: str
    server_ip: str


@dataclass(frozen=True)
class RunConfig:
    namespace_prefix: str
    iperf_duration_seconds: int
    iperf_port_base: int
    iperf_extra_args: list[str]
    iperf_bidir: bool
    pre_iperf_delay_seconds: float
    expected_min_datarate_mbps: float | None
    expected_max_datarate_mbps: float | None
    timeout_seconds: int
    protocol: str


@dataclass(frozen=True)
class AppConfig:
    run: RunConfig
    pairs: list[PairConfig]


def _required_str(section: dict[str, Any], key: str) -> str:
    value = section.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Invalid or missing string field: {key}")
    return value.strip()


def _required_int(section: dict[str, Any], key: str, min_value: int = 1) -> int:
    value = section.get(key)
    if not isinstance(value, int) or value < min_value:
        raise ValueError(f"Invalid or missing int field: {key}")
    return value


def _required_list_of_str(section: dict[str, Any], key: str) -> list[str]:
    value = section.get(key, [])
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ValueError(f"Invalid list[str] field: {key}")
    return value


def _optional_bool(section: dict[str, Any], key: str, default: bool = False) -> bool:
    value = section.get(key, default)
    if not isinstance(value, bool):
        raise ValueError(f"Invalid bool field: {key}")
    return value


def _optional_non_negative_float(
    section: dict[str, Any], key: str, default: float = 0.0
) -> float:
    value = section.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or float(value) < 0:
        raise ValueError(f"Invalid non-negative number field: {key}")
    return float(value)


def _optional_positive_float_or_none(section: dict[str, Any], key: str) -> float | None:
    value = section.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or float(value) <= 0:
        raise ValueError(f"Invalid positive number field: {key}")
    return float(value)


def load_config(path: str | Path) -> AppConfig:
    path_obj = Path(path)
    if not path_obj.exists():
        raise FileNotFoundError(f"Config file not found: {path_obj}")

    with path_obj.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}

    if not isinstance(data, dict):
        raise ValueError("Config root must be a mapping")

    run_raw = data.get("run")
    pairs_raw = data.get("pairs")

    if not isinstance(run_raw, dict):
        raise ValueError("Missing run section")
    if not isinstance(pairs_raw, list) or not pairs_raw:
        raise ValueError("Missing pairs section")

    run = RunConfig(
        namespace_prefix=_required_str(run_raw, "namespace_prefix"),
        iperf_duration_seconds=_required_int(run_raw, "iperf_duration_seconds"),
        iperf_port_base=_required_int(run_raw, "iperf_port_base", min_value=1),
        iperf_extra_args=_required_list_of_str(run_raw, "iperf_extra_args"),
        iperf_bidir=_optional_bool(run_raw, "iperf_bidir", default=False),
        pre_iperf_delay_seconds=_optional_non_negative_float(
            run_raw, "pre_iperf_delay_seconds", default=0.0
        ),
        expected_min_datarate_mbps=_optional_positive_float_or_none(
            run_raw, "expected_min_datarate_mbps"
        ),
        expected_max_datarate_mbps=_optional_positive_float_or_none(
            run_raw, "expected_max_datarate_mbps"
        ),
        timeout_seconds=_required_int(run_raw, "timeout_seconds"),
        protocol=_required_str(run_raw, "protocol").lower(),
    )

    if run.protocol not in {"tcp", "udp"}:
        raise ValueError("run.protocol must be tcp or udp")

    if run.timeout_seconds < run.iperf_duration_seconds + 5:
        raise ValueError(
            "run.timeout_seconds must be at least iperf_duration_seconds + 5 seconds"
        )

    if (
        run.expected_min_datarate_mbps is not None
        and run.expected_max_datarate_mbps is not None
        and run.expected_min_datarate_mbps > run.expected_max_datarate_mbps
    ):
        raise ValueError("expected_min_datarate_mbps must be <= expected_max_datarate_mbps")

    pairs: list[PairConfig] = []
    for index, item in enumerate(pairs_raw, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"pairs[{index}] must be mapping")
        pairs.append(
            PairConfig(
                id=_required_str(item, "id"),
                client_if=_required_str(item, "client_if"),
                server_if=_required_str(item, "server_if"),
                client_ip=_required_str(item, "client_ip"),
                server_ip=_required_str(item, "server_ip"),
            )
        )

    validate_pairs(pairs)
    return AppConfig(run=run, pairs=pairs)


def validate_pairs(pairs: list[PairConfig]) -> None:
    ids = set()
    if_names = set()
    for pair in pairs:
        if pair.id in ids:
            raise ValueError(f"Duplicate pair id: {pair.id}")
        ids.add(pair.id)

        for iface in (pair.client_if, pair.server_if):
            if iface in if_names:
                raise ValueError(f"Interface reused across pairs: {iface}")
            if_names.add(iface)

        if pair.client_if == pair.server_if:
            raise ValueError(f"Pair {pair.id} uses same interface on both sides")
