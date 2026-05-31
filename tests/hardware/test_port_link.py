from __future__ import annotations

import time

import pytest


pytestmark = [pytest.mark.hardware, pytest.mark.uart, pytest.mark.link]


def _wait_for_link_state(dut_run, port_name: str, expected_fragment: str, timeout_seconds: float = 8.0) -> str:
    deadline = time.monotonic() + timeout_seconds
    last_output = ""
    while time.monotonic() < deadline:
        last_output = dut_run(f"ip link show {port_name}")
        if expected_fragment in last_output:
            return last_output
        time.sleep(0.5)
    raise AssertionError(
        f"Timed out waiting for {port_name} to contain {expected_fragment!r}. Last output: {last_output}"
    )


@pytest.mark.destructive
@pytest.mark.parametrize("port_name", ["lan1", "lan2", "lan3", "lan4", "lan5", "lan6", "lan7", "lan8"])
def test_port_can_toggle_admin_state(dut_run, port_name: str) -> None:
    initial_output = _wait_for_link_state(dut_run, port_name, "LOWER_UP")
    assert "state UP" in initial_output

    try:
        dut_run(f"ip link set {port_name} down")
        down_output = _wait_for_link_state(dut_run, port_name, "state DOWN")
        assert "LOWER_UP" not in down_output

        dut_run(f"ip link set {port_name} up")
        up_output = _wait_for_link_state(dut_run, port_name, "LOWER_UP")
        assert "state UP" in up_output
    finally:
        dut_run(f"ip link set {port_name} up")
        _wait_for_link_state(dut_run, port_name, "LOWER_UP")
