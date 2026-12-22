"""One error shape for every failure: ``{"detail", "code", "request_id"}``."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.services.analyses import WorkflowError
from app.services.llm.base import ProviderError
from app.services.sessions import SessionNotFound

_HTTP_CODES = {404: "not_found", 405: "method_not_allowed"}


def _error(request: Request, status: int, code: str, detail, headers=None) -> JSONResponse:
    body = {"detail": detail, "code": code, "request_id": request.state.request_id}
    return JSONResponse(body, status_code=status, headers=headers)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    def invalid(request: Request, error: RequestValidationError) -> JSONResponse:
        # FastAPI's usual list, without echoing the input: it is the client's private text,
        # and text that is not valid Unicode cannot be encoded back into a response.
        detail = [{key: e[key] for key in ("type", "loc", "msg")} for e in error.errors()]
        return _error(request, 422, "validation_error", detail)

    @app.exception_handler(WorkflowError)
    def workflow(request: Request, error: WorkflowError) -> JSONResponse:
        return _error(request, error.status, error.code, error.message)

    @app.exception_handler(SessionNotFound)
    def missing(request: Request, _: SessionNotFound) -> JSONResponse:
        return _error(
            request, 404, "analysis_not_found", "This analysis does not exist or has expired."
        )

    @app.exception_handler(ProviderError)
    def provider(request: Request, error: ProviderError) -> JSONResponse:
        headers = {"Retry-After": "10"} if error.code in ("busy", "provider_busy") else None
        return _error(request, error.status, error.code, error.message, headers)

    @app.exception_handler(HTTPException)
    def http(request: Request, error: HTTPException) -> JSONResponse:
        code = _HTTP_CODES.get(error.status_code, "http_error")
        return _error(request, error.status_code, code, error.detail, error.headers)
