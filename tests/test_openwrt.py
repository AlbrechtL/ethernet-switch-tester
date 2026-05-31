import pytest

from ethernet_tester.openwrt import UciHelper


def test_uci_helper_commits_set_operations() -> None:
    commands: list[str] = []

    def runner(command: str) -> str:
        commands.append(command)
        return "ok"

    helper = UciHelper(run_command=runner)

    helper.set("network.lan.ipaddr", "192.168.1.1")

    assert commands == [
        "uci set network.lan.ipaddr=192.168.1.1",
        "uci commit network",
    ]


def test_uci_helper_rejects_invalid_paths() -> None:
    helper = UciHelper(run_command=lambda command: command)

    with pytest.raises(ValueError, match="without spaces"):
        helper.get("network lan")
