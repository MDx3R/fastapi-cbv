"""Integration tests for WebSocket routes in @cbv controllers."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Query, Request, WebSocket
from fastapi.testclient import TestClient

from fastapi_cbv import cbv


class TestCBVWebSocket:
    def test_websocket_with_class_di_prefix_and_overrides(self) -> None:
        # Arrange
        dep_calls: list[int] = []

        def verify_ws() -> None:
            dep_calls.append(1)

        def get_prefix() -> str:
            return "default"

        ws_router = APIRouter(prefix="/ws", dependencies=[Depends(verify_ws)])
        http_router = APIRouter(prefix="/http")

        @cbv(ws_router, http_router)
        class StreamController:
            prefix: str = Depends(get_prefix)
            room: Annotated[str, Query()] = "general"
            request: Request
            websocket: WebSocket

            @ws_router.websocket("/echo/{client_id}")
            async def echo(self, client_id: str) -> None:
                await self.websocket.accept()
                data = await self.websocket.receive_text()
                await self.websocket.send_text(
                    f"{self.prefix}:{self.room}:{client_id}:{data}"
                )
                await self.websocket.close()

            @http_router.get("/info")
            async def info(self) -> dict[str, str]:
                return {
                    "prefix": self.prefix,
                    "room": self.room,
                    "path": self.request.url.path,
                }

        def live_prefix() -> str:
            return "live"

        app = FastAPI()
        app.include_router(ws_router)
        app.include_router(http_router)
        app.dependency_overrides[get_prefix] = live_prefix
        client = TestClient(app)

        # Act
        http_resp = client.get("/http/info?room=ops")
        with client.websocket_connect("/ws/echo/u1?room=ops") as ws:
            ws.send_text("ping")
            ws_msg = ws.receive_text()

        # Assert
        assert http_resp.status_code == 200
        assert http_resp.json() == {
            "prefix": "live",
            "room": "ops",
            "path": "/http/info",
        }
        assert ws_msg == "live:ops:u1:ping"
        assert len(dep_calls) == 1
