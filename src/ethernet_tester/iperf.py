from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass

from ethernet_tester.config import PairConfig, RunConfig
from ethernet_tester.netns import NamespacePair


@dataclass
class IperfRunResult:
    pair_id: str
    client_namespace: str
    server_namespace: str
    client_returncode: int
    raw_output: str
    parsed: dict


async def start_server(ns_name: str, port: int) -> asyncio.subprocess.Process:
    return await asyncio.create_subprocess_exec(
        "ip",
        "netns",
        "exec",
        ns_name,
        "iperf3",
        "-s",
        "-1",
        "-J",
        "-p",
        str(port),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )


async def run_client(
    pair: PairConfig,
    run_cfg: RunConfig,
    namespaces: NamespacePair,
    port: int,
) -> IperfRunResult:
    target_ip = pair.server_ip.split("/", 1)[0]

    args = [
        "ip",
        "netns",
        "exec",
        namespaces.client_ns,
        "iperf3",
        "-J",
        "-c",
        target_ip,
        "-t",
        str(run_cfg.iperf_duration_seconds),
        "-p",
        str(port),
    ]

    if run_cfg.protocol == "udp":
        args.append("-u")

    if run_cfg.iperf_bidir:
        args.append("--bidir")

    args.extend(run_cfg.iperf_extra_args)

    proc = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )

    try:
        stdout_raw, stderr_raw = await asyncio.wait_for(
            proc.communicate(), timeout=run_cfg.timeout_seconds
        )
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        raise RuntimeError(f"iperf client timed out for pair {pair.id}")

    stdout = stdout_raw.decode(errors="replace")
    stderr = stderr_raw.decode(errors="replace")

    payload = stdout.strip() or stderr.strip()
    parsed = _safe_json(payload)

    return IperfRunResult(
        pair_id=pair.id,
        client_namespace=namespaces.client_ns,
        server_namespace=namespaces.server_ns,
        client_returncode=proc.returncode,
        raw_output=payload,
        parsed=parsed,
    )


async def run_parallel_iperf(
    pairs: list[PairConfig],
    run_cfg: RunConfig,
    ns_map: dict[str, NamespacePair],
) -> tuple[list[IperfRunResult], list[asyncio.subprocess.Process]]:
    servers: list[asyncio.subprocess.Process] = []
    client_tasks = []

    for idx, pair in enumerate(pairs):
        port = run_cfg.iperf_port_base + idx
        ns = ns_map[pair.id]
        server_proc = await start_server(ns.server_ns, port)
        servers.append(server_proc)

    await asyncio.sleep(1.5)

    for idx, pair in enumerate(pairs):
        port = run_cfg.iperf_port_base + idx
        client_tasks.append(run_client(pair, run_cfg, ns_map[pair.id], port))

    results = await asyncio.gather(*client_tasks)
    return results, servers


def _safe_json(payload: str) -> dict:
    try:
        obj = json.loads(payload)
    except json.JSONDecodeError:
        return {"parse_error": True, "raw": payload}

    if isinstance(obj, dict):
        return obj

    return {"parse_error": True, "raw": payload}
