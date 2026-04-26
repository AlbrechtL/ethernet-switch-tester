from __future__ import annotations

import asyncio
import shlex


class CommandError(RuntimeError):
    """Raised when a shell command returns non-zero status."""


async def run_command(args: list[str], check: bool = True) -> str:
    proc = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout_raw, stderr_raw = await proc.communicate()
    stdout = stdout_raw.decode(errors="replace")
    stderr = stderr_raw.decode(errors="replace")

    if check and proc.returncode != 0:
        command_text = " ".join(shlex.quote(item) for item in args)
        raise CommandError(
            f"Command failed ({proc.returncode}): {command_text}\n"
            f"stdout:\n{stdout}\n"
            f"stderr:\n{stderr}"
        )

    return stdout
