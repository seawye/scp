"""Actual status TCP and durable block roundtrip against the unpacked server."""

from __future__ import annotations

import json
import os
import re
import socket
import struct
import subprocess
import time
from pathlib import Path

from archives import CheckError, one, require, safe_name
from processes import start_process, stop_tree


def varint(value: int) -> bytes:
    value &= 0xFFFFFFFF
    result = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        result.append(byte | (0x80 if value else 0))
        if not value:
            return bytes(result)


def read_varint(stream) -> int:
    result = 0
    for index in range(5):
        byte = stream.read(1)
        require(len(byte) == 1, "Truncated Minecraft VarInt")
        result |= (byte[0] & 0x7F) << (7 * index)
        if not byte[0] & 0x80:
            return result
    raise CheckError("Oversized Minecraft VarInt")


def frame(data: bytes) -> bytes:
    return varint(len(data)) + data


def status(port: int) -> dict:
    host = b"127.0.0.1"
    handshake = (
        b"\0" + varint(-1) + varint(len(host)) + host + struct.pack(">H", port) + b"\1"
    )
    with socket.create_connection(("127.0.0.1", port), timeout=2) as sock:
        sock.sendall(frame(handshake) + b"\1\0")
        with sock.makefile("rb") as stream:
            length = read_varint(stream)
            require(0 < length <= 1024**2, "Status response exceeds size limit")
            require(read_varint(stream) == 0, "Wrong status packet ID")
            size = read_varint(stream)
            require(0 < size < length, "Invalid status JSON length")
            payload = stream.read(size)
            require(len(payload) == size, "Truncated status response")
            result = json.loads(payload)
            require(
                isinstance(result.get("version"), dict)
                and isinstance(result.get("players"), dict),
                "Invalid Minecraft status",
            )
            return result


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class RunningServer:
    def __init__(
        self,
        root: Path,
        log: Path,
        port: int,
        timeout: float,
        *,
        offline_test: bool = False,
    ):
        self.root, self.log, self.port, self.timeout = root, log, port, timeout
        self.offline_test = offline_test
        self.process: subprocess.Popen | None = None
        self.output = None

    def text(self) -> str:
        return self.log.read_text(encoding="utf-8", errors="replace")

    def command(self, value: str) -> None:
        process = self.process
        if process is None or process.poll() is not None or process.stdin is None:
            raise CheckError("Server exited before console command")
        try:
            process.stdin.write((value + "\n").encode())
            process.stdin.flush()
        except (BrokenPipeError, OSError) as error:
            raise CheckError(f"Server console closed: {error}") from error

    def wait_for(self, expression: str, offset: int = 0) -> str:
        process = self.process
        if process is None:
            raise CheckError("Server has not been started")
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            text = self.text()[offset:]
            if re.search(expression, text, flags=re.IGNORECASE):
                return text
            require(
                process.poll() is None,
                f"Server exited {process.returncode}; see {self.log.name}",
            )
            time.sleep(0.1)
        raise CheckError(
            f"Server log did not contain {expression!r}; see {self.log.name}"
        )

    def start(self) -> dict:
        if os.name == "nt":
            script = one(self.root, "start-server.bat")
            command = ["cmd.exe", "/d", "/c", str(script)]
        else:
            script = one(self.root, "start-server.sh")
            require(
                os.access(script, os.X_OK),
                "Packaged Linux start-server.sh is not executable",
            )
            command = [str(script)]
        environment = os.environ.copy()
        environment.update(
            HYBRID_EULA="true",
            HYBRID_SERVER_PORT=str(self.port),
            HYBRID_SERVER_IP="127.0.0.1",
            HYBRID_COLOR="never",
            NO_COLOR="1",
        )
        if self.offline_test:
            # Only this disposable loopback server; never persist offline mode to user config.
            environment["HYBRID_ONLINE_MODE"] = "false"
        self.output = self.log.open("wb")
        self.process = start_process(
            command,
            cwd=self.root,
            env=environment,
            stdin=subprocess.PIPE,
            stdout=self.output,
            stderr=subprocess.STDOUT,
        )
        start = time.monotonic()
        deadline = start + self.timeout
        while time.monotonic() < deadline:
            require(
                self.process.poll() is None,
                f"Server startup exited {self.process.returncode}; see {self.log.name}",
            )
            try:
                reply = status(self.port)
                return {"startup_s": time.monotonic() - start, "status": reply}
            except (OSError, CheckError, ValueError):
                time.sleep(0.2)
        raise CheckError(f"Cold start/status timed out after {self.timeout}s")

    def stop(self) -> None:
        process = self.process
        if process is None:
            raise CheckError("Server has not been started")
        self.command("save-all flush")
        self.command("stop")
        try:
            code = process.wait(timeout=90)
        except subprocess.TimeoutExpired:
            raise CheckError("Server did not stop cleanly within 90 seconds") from None
        require(code == 0, f"Server stopped with exit code {code}")
        text = self.text()
        require(
            not re.search(
                r"(?:\bERROR\b|panicked at|fatal error|failed to build facility)",
                text,
                re.IGNORECASE,
            ),
            f"Server logged an error; see {self.log.name}",
        )

    def close(self) -> None:
        if self.process is not None:
            stop_tree(self.process)
            if self.process.stdin:
                self.process.stdin.close()
        if self.output:
            self.output.close()


def lifecycle(
    root: Path,
    output: Path,
    *,
    with_plugin: bool,
    accept_eula: bool,
    timeout: float = 180,
) -> dict:
    require(
        accept_eula,
        "Server run requires explicit --accept-eula; no licence is accepted implicitly",
    )
    output.mkdir(parents=True, exist_ok=False)
    port = free_port()
    measurements = []
    first = RunningServer(root, output / "cold-start.log", port, timeout)
    try:
        measurements.append(first.start())
        if with_plugin:
            first.wait_for(r"SCP: Am I Alive\? gameplay suite enabled")
        first.command("forceload add 512 512")
        # Forceload completion is observable before writing the marker, not a fixed delay.
        first.wait_for(
            r"(?:commands\.forceload\.added|marked.*chunk|force.*load.*chunk)"
        )
        offset = len(first.text())
        first.command("setblock 512 120 512 minecraft:gold_block")
        first.wait_for(
            r"(?:commands\.setblock\.success|changed the block|successfully set|block placed)",
            offset,
        )
        first.stop()
    finally:
        first.close()
    properties = one(root, "server.properties").read_text(
        encoding="utf-8", errors="replace"
    )
    levels = [
        line.split("=", 1)[1].strip()
        for line in properties.splitlines()
        if line.strip().startswith("level-name=")
    ]
    primary = safe_name(levels[-1] if levels else "world")
    level = root / primary / "level.dat"
    require(level.is_file(), "Primary world's level.dat missing after clean stop")
    require(level.stat().st_size > 0, "Server wrote no level.dat")
    user_file = level.parent / "acceptance-user-data.txt"
    user_file.write_text("Unrelated user data must survive restart.\n")
    second = RunningServer(root, output / "restart.log", port, timeout)
    try:
        measurements.append(second.start())
        if with_plugin:
            second.wait_for(r"SCP: Am I Alive\? gameplay suite enabled")
        second.command("forceload add 512 512")
        # A persisted forced chunk may already exist; the block query itself is decisive.
        offset = len(second.text())
        second.command("execute if block 512 120 512 minecraft:gold_block")
        second.wait_for(r"(?:commands\.execute\.conditional\.pass|test passed)", offset)
        second.stop()
    finally:
        second.close()
    require(
        user_file.read_text() == "Unrelated user data must survive restart.\n",
        "Restart changed unrelated user data",
    )
    return {
        "runs": measurements,
        "block_preserved": True,
        "user_file_preserved": True,
        "clean_stops": 2,
    }
