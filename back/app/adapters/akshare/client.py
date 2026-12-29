"""Bounded, cancellable isolation for AKShare source calls."""
from __future__ import annotations

import asyncio
import json
import os
import sys
from contextlib import suppress
from pathlib import Path
from threading import BoundedSemaphore
from typing import Any

BACK_DIRECTORY = Path(__file__).resolve().parents[3]
WORKER_PATH = BACK_DIRECTORY / "akshare_worker.py"
MAX_OUTPUT_BYTES = 32 * 1024 * 1024
# APScheduler jobs use separate threads and asyncio loops: an asyncio semaphore
# cannot enforce a process-wide limit across those loops.
_WORKER_SLOTS = BoundedSemaphore(4)


async def _take_slot() -> None:
    while not _WORKER_SLOTS.acquire(blocking=False):
        await asyncio.sleep(0.05)


async def _read_bounded(reader: asyncio.StreamReader, limit: int) -> bytes:
    data = bytearray()
    while chunk := await reader.read(65536):
        if len(data) + len(chunk) > limit:
            raise RuntimeError("AKShare output exceeds size limit")
        data.extend(chunk)
    return bytes(data)


async def _discard(reader: asyncio.StreamReader) -> None:
    while await reader.read(65536):
        pass


async def _terminate(process: asyncio.subprocess.Process) -> None:
    if process.returncode is None:
        with suppress(ProcessLookupError):
            process.kill()
    # Drain remaining buffered output without accumulating it.
    if process.stdout is not None:
        await _discard(process.stdout)
    await process.wait()


async def _exchange(process: asyncio.subprocess.Process, payload: bytes) -> bytes:
    assert process.stdin is not None and process.stdout is not None
    try:
        process.stdin.write(payload)
        await process.stdin.drain()
    except (BrokenPipeError, ConnectionResetError):
        pass
    finally:
        process.stdin.close()
    output = await _read_bounded(process.stdout, MAX_OUTPUT_BYTES)
    await process.wait()
    return output


async def run_bounded(command: list[str], payload: bytes, *, timeout: float, env: dict[str, str]) -> tuple[bytes, int]:
    """Common execution boundary for market and business source adapters."""
    process = None
    acquired = False
    try:
        async with asyncio.timeout(timeout):
            await _take_slot()
            acquired = True
            process = await asyncio.create_subprocess_exec(
                *command, cwd=str(BACK_DIRECTORY),
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL, env=env,
            )
            stdout = await _exchange(process, payload)
        return stdout, process.returncode
    finally:
        try:
            if process is not None and process.returncode is None:
                await asyncio.wait_for(_terminate(process), timeout=5)
        finally:
            if acquired:
                _WORKER_SLOTS.release()


async def request(task: str, arguments: dict[str, Any] | None = None, *, timeout_seconds: int | None = None) -> dict[str, Any]:
    """Send one whitelisted task; bound concurrency, time and response memory."""
    payload = json.dumps({"task": task, "arguments": arguments or {}}, ensure_ascii=False).encode("utf-8")
    timeout = min(300, max(10, timeout_seconds if timeout_seconds is not None else int(os.getenv("AKSHARE_WORKER_TIMEOUT_SECONDS", "180"))))
    worker_env = {**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
    try:
        stdout, returncode = await run_bounded([sys.executable, str(WORKER_PATH)], payload,
                                               timeout=timeout, env=worker_env)
        try:
            result = json.loads(stdout.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise RuntimeError("AKShare returned invalid JSON") from error
        if not isinstance(result, dict):
            raise RuntimeError("AKShare returned invalid response")
        if returncode != 0 or not result.get("ok"):
            detail = result.get("detail")
            suffix = f"：{str(detail)[:200]}" if detail else ""
            raise RuntimeError(f"AKShare 请求失败{suffix}")
        if not isinstance(result.get("records"), list):
            raise RuntimeError("AKShare returned invalid records")
        return result
    except TimeoutError as error:
        raise RuntimeError("AKShare request timed out") from error
