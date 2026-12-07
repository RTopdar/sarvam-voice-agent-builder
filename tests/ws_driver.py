"""In-loop ASGI websocket driver: httpx's ASGITransport has no websockets and TestClient runs its own loop."""

import asyncio
import contextlib
import json
from collections.abc import AsyncIterator
from typing import Any

from fastapi import FastAPI

TIMEOUT_S = 5


class WsClosed(Exception):  # noqa: N818
    def __init__(self, code: int) -> None:
        super().__init__(code)
        self.code = code


class WsConn:
    def __init__(self) -> None:
        self.to_app: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self.from_app: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self.close_code: int | None = None
        self.task: asyncio.Task[None] | None = None

    async def send_json(self, obj: Any) -> None:
        await self.send_text(json.dumps(obj))

    async def send_text(self, text: str) -> None:
        await self.to_app.put({"type": "websocket.receive", "text": text})

    async def send_bytes(self, data: bytes) -> None:
        await self.to_app.put({"type": "websocket.receive", "bytes": data})

    async def receive(self) -> dict[str, Any] | bytes:
        """Next JSON event or audio frame; raises WsClosed once the server closed."""
        if self.close_code is not None:
            raise WsClosed(self.close_code)
        async with asyncio.timeout(TIMEOUT_S):
            msg = await self.from_app.get()
        if msg["type"] == "websocket.close":
            self.close_code = msg.get("code", 1000)
            raise WsClosed(self.close_code)
        return msg["bytes"] if msg.get("bytes") is not None else json.loads(msg["text"])

    async def closed(self) -> int:
        """Drain until the server closes and the handler has fully finished; return the close code."""
        with contextlib.suppress(WsClosed):
            while True:
                await self.receive()
        assert self.task is not None
        async with asyncio.timeout(TIMEOUT_S):
            await asyncio.wait([self.task])
        assert self.close_code is not None
        return self.close_code


@contextlib.asynccontextmanager
async def connect(app: FastAPI, path: str, origin: str | None = None) -> AsyncIterator[WsConn]:
    conn = WsConn()
    scope = {
        "type": "websocket", "asgi": {"version": "3.0"}, "scheme": "ws", "path": path.split("?")[0],
        "raw_path": path.split("?")[0].encode(), "query_string": path.partition("?")[2].encode(),
        "root_path": "", "headers": [(b"origin", origin.encode())] if origin else [], "subprotocols": [], "client": ("test", 1), "server": ("test", 80),
    }  # fmt: skip

    async def receive() -> dict[str, Any]:
        return await conn.to_app.get()

    async def send(msg: dict[str, Any]) -> None:
        if msg["type"] == "websocket.close":
            conn.close_code = msg.get("code", 1000)
        await conn.from_app.put(msg)

    await conn.to_app.put({"type": "websocket.connect"})
    conn.task = asyncio.create_task(app(scope, receive, send))  # type: ignore[arg-type]
    accepted = await asyncio.wait_for(conn.from_app.get(), TIMEOUT_S)
    if accepted["type"] == "websocket.close":
        conn.close_code = accepted.get("code", 1000)
        await conn.from_app.put(accepted)
    try:
        yield conn
    finally:
        await conn.to_app.put({"type": "websocket.disconnect", "code": 1000})
        conn.task.cancel()
        await asyncio.gather(conn.task, return_exceptions=True)
