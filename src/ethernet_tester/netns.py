from __future__ import annotations

import asyncio
from dataclasses import dataclass

from ethernet_tester.config import PairConfig, RunConfig
from ethernet_tester.shell import run_command


@dataclass(frozen=True)
class NamespacePair:
    pair_id: str
    client_ns: str
    server_ns: str


def namespace_names(prefix: str, pair_id: str) -> NamespacePair:
    clean_id = pair_id.replace("_", "-")
    return NamespacePair(
        pair_id=pair_id,
        client_ns=f"{prefix}-{clean_id}-c",
        server_ns=f"{prefix}-{clean_id}-s",
    )


async def ensure_interfaces_exist(pairs: list[PairConfig]) -> None:
    all_interfaces = sorted({p.client_if for p in pairs} | {p.server_if for p in pairs})
    for iface in all_interfaces:
        await run_command(["ip", "link", "show", iface])


async def create_namespaces(names: NamespacePair) -> None:
    await run_command(["ip", "netns", "add", names.client_ns])
    await run_command(["ip", "netns", "add", names.server_ns])


async def setup_pair_network(pair: PairConfig, run: RunConfig) -> NamespacePair:
    names = namespace_names(run.namespace_prefix, pair.id)
    await create_namespaces(names)

    try:
        await run_command(["ip", "link", "set", pair.client_if, "netns", names.client_ns])
        await run_command(["ip", "link", "set", pair.server_if, "netns", names.server_ns])

        await run_command(["ip", "-n", names.client_ns, "addr", "add", pair.client_ip, "dev", pair.client_if])
        await run_command(["ip", "-n", names.server_ns, "addr", "add", pair.server_ip, "dev", pair.server_if])

        await run_command(["ip", "-n", names.client_ns, "link", "set", pair.client_if, "up"])
        await run_command(["ip", "-n", names.server_ns, "link", "set", pair.server_if, "up"])
        await run_command(["ip", "-n", names.client_ns, "link", "set", "lo", "up"])
        await run_command(["ip", "-n", names.server_ns, "link", "set", "lo", "up"])
        await asyncio.sleep(0.15)
    except Exception:
        await cleanup_pair(names)
        raise

    return names


async def cleanup_pair(names: NamespacePair) -> None:
    await run_command(["ip", "netns", "del", names.client_ns], check=False)
    await run_command(["ip", "netns", "del", names.server_ns], check=False)


async def cleanup_prefix(prefix: str) -> None:
    listing = await run_command(["ip", "netns", "list"], check=False)
    for line in listing.splitlines():
        ns_name = line.strip().split(" ", 1)[0]
        if ns_name.startswith(prefix):
            await run_command(["ip", "netns", "del", ns_name], check=False)
