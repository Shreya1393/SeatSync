import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.errors import AppError
from app.services.holds import AlreadyHeld, HoldError

log = logging.getLogger(__name__)

HOLD_STATUS = {
    "slot_not_found": 404,
    "slot_unavailable": 409,
    "invalid_quantity": 422,
    "insufficient_capacity": 409,
    "already_held": 409,
    "hold_not_found": 404,
}
HOLD_MESSAGE = {
    "slot_not_found": "Slot not found",
    "slot_unavailable": "Slot is no longer available",
    "insufficient_capacity": "Not enough capacity left in this slot",
    "already_held": "You already hold a seat in this slot",
    "hold_not_found": "Hold not found",
}
HTTP_CODES = {
    400: "bad_request", 401: "unauthorized", 403: "forbidden",
    404: "not_found", 405: "method_not_allowed", 409: "conflict",
}


def envelope(request: Request, status: int, code: str, message: str,
             details=None, headers=None) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        headers=headers,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": details,
                "request_id": getattr(request.state, "request_id", None),
            }
        },
    )


async def app_error_handler(request: Request, exc: AppError):
    return envelope(request, exc.status_code, exc.code, exc.message, exc.details, exc.headers)


async def hold_error_handler(request: Request, exc: HoldError):
    details = {"hold_id": exc.hold_id} if isinstance(exc, AlreadyHeld) else None
    message = str(exc) if exc.code == "invalid_quantity" else HOLD_MESSAGE.get(exc.code, "Hold error")
    return envelope(request, HOLD_STATUS.get(exc.code, 400), exc.code, message, details)


async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    code = HTTP_CODES.get(exc.status_code, "http_error")
    return envelope(request, exc.status_code, code, str(exc.detail), headers=getattr(exc, "headers", None))


async def validation_handler(request: Request, exc: RequestValidationError):
    details = [
        {"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"], "type": e["type"]}
        for e in exc.errors()
    ]
    return envelope(request, 422, "validation_error", "Request validation failed", details)


async def unhandled_handler(request: Request, exc: Exception):
    log.exception("unhandled error on %s %s", request.method, request.url.path)
    return envelope(request, 500, "internal_error", "Internal server error")


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(HoldError, hold_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_handler)
    app.add_exception_handler(Exception, unhandled_handler)
