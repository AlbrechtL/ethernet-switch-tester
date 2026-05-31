from __future__ import annotations

import os
import subprocess
import time
import uuid
from pathlib import Path

import pytest
from pexpect.exceptions import TIMEOUT
from serial.serialutil import SerialException

from ethernet_tester.openwrt import UciHelper
from ethernet_tester.topology import TopologyConfig, load_topology


def _normalize_shell_output(output: object) -> str:
    if isinstance(output, list):
        return "\n".join(output)
    return str(output)


class RawSerialShellRunner:
    def __init__(self, serial_driver, prompt: str = "# ") -> None:
        self.serial_driver = serial_driver
        self.prompt = prompt

    def initialize(self) -> None:
        self._drain()
        self.serial_driver.sendcontrol("c")
        self.serial_driver.sendline("")
        self._read_until_prompt(timeout=10.0)
        self.run("dmesg -n 1", timeout=10.0)

    def run(self, command: str, timeout: float = 30.0) -> str:
        marker = f"__ethertester_{uuid.uuid4().hex[:8]}__"
        self._drain()
        self.serial_driver.sendline(f"{command}; rc=$?; echo {marker}:$rc")

        output = self._read_until_marker(marker, timeout=timeout)
        command_output, marker_output = output.rsplit(f"{marker}:", 1)
        exit_code = int(marker_output.splitlines()[0])
        cleaned = self._clean_command_output(command_output, command)
        if exit_code != 0:
            raise RuntimeError(f"Command failed with exit code {exit_code}: {command}\n{cleaned}")
        return cleaned

    def _clean_command_output(self, output: str, command: str) -> str:
        text = output.replace("\r", "")
        lines = text.splitlines()
        while lines and not lines[0].strip():
            lines.pop(0)
        if lines and lines[0].strip().endswith(command):
            lines.pop(0)
        if lines and lines[-1].strip().endswith(self.prompt.strip()):
            lines.pop()
        return "\n".join(lines).strip()

    def _read_until_marker(self, marker: str, timeout: float) -> str:
        deadline = time.monotonic() + timeout
        buffer = ""
        while time.monotonic() < deadline:
            try:
                buffer += self._read_chunk(timeout=0.5)
            except TIMEOUT:
                continue
            if marker in buffer and self.prompt in buffer.split(marker, 1)[1]:
                return buffer
        raise TimeoutError(f"Timed out waiting for command marker {marker}")

    def _read_until_prompt(self, timeout: float) -> str:
        deadline = time.monotonic() + timeout
        buffer = ""
        while time.monotonic() < deadline:
            try:
                buffer += self._read_chunk(timeout=0.5)
            except TIMEOUT:
                continue
            if self.prompt in buffer:
                return buffer
        raise TimeoutError("Timed out waiting for serial shell prompt")

    def _drain(self) -> None:
        for _ in range(5):
            try:
                chunk = self._read_chunk(timeout=0.1)
            except TIMEOUT:
                break
            if not chunk:
                break

    def _read_chunk(self, timeout: float) -> str:
        try:
            data = self.serial_driver.read(size=1, timeout=timeout, max_size=256)
        except SerialException as exc:
            if "returned no data" in str(exc):
                raise TIMEOUT(str(exc)) from exc
            raise
        if isinstance(data, bytes):
            return data.decode(errors="replace")
        return str(data or "")


def _make_shell_runner(dut_target: object):
    shell_driver = dut_target.get_driver("ShellDriver")
    shell_driver.run_check("dmesg -n 1")

    def _run(command: str) -> str:
        return _normalize_shell_output(shell_driver.run_check(command))

    return _run


def _import_labgrid_environment():
    try:
        from labgrid.environment import Environment
    except ImportError as exc:  # pragma: no cover - exercised only in hardware labs
        pytest.skip(f"labgrid is not installed: {exc}")
    return Environment


@pytest.fixture(scope="session")
def hardware_topology_path() -> Path:
    return Path(os.environ.get("ETHERNET_TESTER_TOPOLOGY", "config/openwrt-8port-topology.yaml"))


@pytest.fixture(scope="session")
def hardware_topology(hardware_topology_path: Path) -> TopologyConfig:
    if not hardware_topology_path.exists():
        pytest.skip(f"hardware topology file not found: {hardware_topology_path}")
    return load_topology(hardware_topology_path)


@pytest.fixture(scope="session")
def labgrid_environment() -> object:
    environment_path = Path(os.environ.get("LABGRID_ENV", "labgrid/environment.yaml"))
    if not environment_path.exists():
        pytest.skip(f"labgrid environment file not found: {environment_path}")

    environment_type = _import_labgrid_environment()
    environment = environment_type(str(environment_path))
    yield environment


@pytest.fixture
def dut_target(labgrid_environment: object) -> object:
    return labgrid_environment.get_target("dut")


@pytest.fixture
def dut_uci(dut_target: object) -> UciHelper:
    return UciHelper(run_command=_make_shell_runner(dut_target))


@pytest.fixture
def dut_run(dut_target: object):
    serial_driver = dut_target.get_driver("SerialDriver")
    runner = RawSerialShellRunner(serial_driver)
    runner.initialize()
    return runner.run


@pytest.fixture
def dut_uart_device(hardware_topology: TopologyConfig) -> str:
    return hardware_topology.dut.uart.device


@pytest.fixture
def host_sudo_run():
    def _run(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        completed = subprocess.run(
            ["sudo", "-n", *args],
            check=check,
            capture_output=True,
            text=True,
        )
        return completed

    return _run
