import uuid
from typing import Any
from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse


class ERPException(HTTPException):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: Any = None,
    ) -> None:
        self.code = code
        self.message = message
        self.details = details
        super().__init__(status_code=status_code, detail={"code": code, "message": message, "details": details})


def bad_request(message: str, code: str = "ERR_INVALID_TRANSITION", details: Any = None) -> ERPException:
    return ERPException(status.HTTP_400_BAD_REQUEST, code, message, details)


def unauthorized(message: str = "Invalid authentication credentials", details: Any = None) -> ERPException:
    return ERPException(status.HTTP_401_UNAUTHORIZED, "ERR_AUTH_INVALID", message, details)


def forbidden(message: str = "Access or Segregation of Duties denied", details: Any = None) -> ERPException:
    return ERPException(status.HTTP_403_FORBIDDEN, "ERR_RBAC_OR_SOD_DENIED", message, details)


def not_found(entity: str, entity_id: Any = None) -> ERPException:
    msg = f"{entity} not found" if entity_id is None else f"{entity} ({entity_id}) not found"
    return ERPException(status.HTTP_404_NOT_FOUND, "ERR_ENTITY_NOT_FOUND", msg)


def conflict(message: str, code: str = "ERR_STOCK_CREDIT_LOCK", details: Any = None) -> ERPException:
    return ERPException(status.HTTP_409_CONFLICT, code, message, details)


def unprocessable(message: str, code: str = "ERR_VALIDATION_UNBALANCED", details: Any = None) -> ERPException:
    return ERPException(422, code, message, details)


def account_locked(message: str = "Account temporarily locked due to failed login attempts") -> ERPException:
    return ERPException(status.HTTP_423_LOCKED, "ERR_ACCOUNT_LOCKED", message)


async def erp_exception_handler(request: Request, exc: ERPException) -> JSONResponse:
    trace_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": exc.code,
            "message": exc.message,
            "details": exc.details,
            "trace_id": trace_id,
        },
        headers={"X-Request-ID": trace_id},
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    trace_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "code": "ERR_INTERNAL_SERVER",
            "message": "An unexpected internal error occurred.",
            "details": None,
            "trace_id": trace_id,
        },
        headers={"X-Request-ID": trace_id},
    )
