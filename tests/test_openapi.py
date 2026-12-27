"""OpenAPI schema verification tests for @cbv controllers."""

from __future__ import annotations

from typing import Annotated, ClassVar

from fastapi import APIRouter, Depends, FastAPI, Header, Path, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from fastapi_cbv import cbv


class ReportOut(BaseModel):
    id: int
    title: str


class TestCBVOpenAPI:
    def test_openapi_excludes_self_and_plain_attrs_and_includes_di_params(
        self,
    ) -> None:
        # Arrange
        def get_db() -> str:
            return "db"

        router = APIRouter(prefix="/reports", tags=["reports"])

        @cbv(router)
        class ReportController:
            db: str = Depends(get_db)
            request: Request
            tenant_id: Annotated[int, Path(gt=0)]
            limit: Annotated[int, Query(ge=1, le=500)] = 50
            x_trace: Annotated[str | None, Header()] = None
            MEDIA_TYPE: ClassVar[str] = "application/octet-stream"
            plain_default: str = "must-not-leak"

            @router.get(
                "/{tenant_id}",
                summary="List reports",
                status_code=200,
            )
            async def list_reports(self) -> list[ReportOut]:
                return [ReportOut(id=self.tenant_id, title=self.db)]

            @router.get("/{tenant_id}/download")
            async def download(self) -> StreamingResponse:
                return StreamingResponse(iter([b"ok"]), media_type=self.MEDIA_TYPE)

        app = FastAPI()
        app.include_router(router)

        # Act
        schema = app.openapi()
        list_op = schema["paths"]["/reports/{tenant_id}"]["get"]
        param_names = {p["name"] for p in list_op["parameters"]}
        download_op = schema["paths"]["/reports/{tenant_id}/download"]["get"]

        # Assert
        assert list_op["tags"] == ["reports"]
        assert list_op["summary"] == "List reports"
        assert param_names == {"tenant_id", "limit", "x-trace"}
        assert "self" not in param_names
        assert "plain_default" not in param_names
        assert "MEDIA_TYPE" not in param_names
        assert "db" not in param_names
        assert "request" not in param_names
        assert download_op["tags"] == ["reports"]
        assert "self" not in {p["name"] for p in download_op["parameters"]}
