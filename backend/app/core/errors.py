"""One error format for the whole API: {"error": {code, message, request_id, details?}}."""

import logging
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

logger = logging.getLogger(__name__)

REQUEST_ID_HEADER = "X-Request-ID"


class ApiError(HTTPException):
    """An expected failure with a stable code that clients can act on."""

    def __init__(
        self, status: int, code: str, message: str, headers: dict[str, str] | None = None
    ) -> None:
        super().__init__(status, message, headers)
        self.code = code


def error_response(
    status: int,
    message: str,
    *,
    request_id: str | None,
    code: str | None = None,
    details: list[dict[str, Any]] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    error: dict[str, Any] = {
        "code": code or HTTPStatus(status).name.lower(),
        "message": message,
        "request_id": request_id,
    }
    if details is not None:
        error["details"] = details
    response = JSONResponse({"error": error}, status_code=status, headers=headers)
    if request_id:
        response.headers[REQUEST_ID_HEADER] = request_id
    return response


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _handle_http_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, HTTPException)  # noqa: S101
    return error_response(
        exc.status_code,
        str(exc.detail),
        code=exc.code if isinstance(exc, ApiError) else None,
        request_id=_request_id(request),
        headers=dict(exc.headers) if exc.headers else None,
    )


def _handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    # Rejected input is never echoed back: it may contain a password.
    details = [
        {"field": ".".join(str(part) for part in item["loc"]), "message": item["msg"]}
        for item in exc.errors()
    ]
    return error_response(
        422,
        "Some of the information sent is not valid.",
        code="validation_error",
        details=details,
        request_id=_request_id(request),
    )


def _handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    request_id = _request_id(request)
    logger.error("Unhandled error request_id=%s", request_id, exc_info=exc)
    return error_response(
        500,
        "Something went wrong on our side. Please try again.",
        code="internal_error",
        request_id=request_id,
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(HTTPException, _handle_http_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(Exception, _handle_unexpected_error)
