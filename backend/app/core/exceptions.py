import uuid
from typing import Any, Optional

from fastapi import HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


_DEFAULT_KM_MESSAGES: dict[str, str] = {
    "BAD_REQUEST": "សំណើមិនត្រឹមត្រូវ។",
    "ERR_INVALID_TRANSITION": "ស្ថានភាពឯកសារមិនអនុញ្ញាតឱ្យផ្លាស់ប្តូរទេ។",
    "AUTH_INVALID_CREDENTIALS": "ឈ្មោះអ្នកប្រើ ឬពាក្យសម្ងាត់មិនត្រឹមត្រូវ។",
    "AUTH_MFA_REQUIRED": "ត្រូវការលេខកូដផ្ទៀងផ្ទាត់ MFA (TOTP)។",
    "TOKEN_REUSED": "រកឃើញការប្រើថូខឹនឡើងវិញ; សម័យប្រើប្រាស់ត្រូវបានដកហូត។",
    "FORBIDDEN": "គ្មានសិទ្ធិចូលប្រើ ឬផ្ទុយនឹងគោលការណ៍បំបែកភារកិច្ច (SoD)។",
    "NOT_FOUND": "រកមិនឃើញទិន្នន័យដែលបានស្នើសុំទេ។",
    "CONFLICT": "មានការប៉ះទង្គិចទិន្នន័យ ឬទិន្នន័យមានរួចហើយ។",
    "STALE_VERSION": "ទិន្នន័យត្រូវបានកែប្រែដោយអ្នកប្រើផ្សេងរួចហើយ សូមផ្ទុកឡើងវិញ។",
    "VALIDATION_ERROR": "ទិន្នន័យបញ្ចូលមិនត្រឹមត្រូវ។",
    "UNKNOWN_FIELD": "មានវាលទិន្នន័យដែលមិនត្រូវបានអនុញ្ញាត។",
    "PASSWORD_REUSED": "មិនអាចប្រើពាក្យសម្ងាត់ចាស់ទាំង ៥ ចុងក្រោយឡើងវិញបានទេ។",
    "IDEMPOTENCY_KEY_REUSED": "សោ Idempotency-Key ត្រូវបានប្រើរួចហើយសម្រាប់សំណើផ្សេងទៀត។",
    "CROSS_COMPANY_REFERENCE": "មិនអនុញ្ញាតឱ្យយោងទិន្នន័យឆ្លងក្រុមហ៊ុនទេ។",
    "ERR_PERIOD_CLOSED": "ការិយបរិច្ឆេទគណនេយ្យត្រូវបានបិទ មិនអាចកត់ត្រាបានទេ។",
    "ERR_VALIDATION_UNBALANCED": "បញ្ជីគណនេយ្យមិនមានតុល្យភាព (ឥណពន្ធ ≠ ឥណទាន)។",
    "ERR_STOCK_CREDIT_LOCK": "ស្តុកមិនគ្រប់គ្រាន់ ឬលើសកម្រិតឥណទានអតិថិជន។",
    "ACCOUNT_LOCKED": "គណនីត្រូវបានចាក់សោជាបណ្តោះអាសន្នដោយសារបរាជ័យចូលច្រើនដង។",
    "RATE_LIMITED": "សំណើច្រើនពេក សូមព្យាយាមម្តងទៀតនៅពេលក្រោយ។",
    "INTERNAL_ERROR": "មានបញ្ហាបច្ចេកទេសខាងក្នុងប្រព័ន្ធ។",
}


class ERPException(HTTPException):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: Any = None,
        message_km: Optional[str] = None,
    ) -> None:
        self.code = code
        self.message = message
        self.message_km = message_km or _DEFAULT_KM_MESSAGES.get(code, message)
        self.details = details
        super().__init__(
            status_code=status_code,
            detail={
                "code": code,
                "message": message,
                "message_km": self.message_km,
                "details": details,
            },
        )


def bad_request(
    message: str,
    code: str = "BAD_REQUEST",
    details: Any = None,
    message_km: Optional[str] = None,
) -> ERPException:
    return ERPException(status.HTTP_400_BAD_REQUEST, code, message, details, message_km)


def unauthorized(
    message: str = "Invalid username/email or password",
    details: Any = None,
    code: str = "AUTH_INVALID_CREDENTIALS",
    message_km: Optional[str] = None,
) -> ERPException:
    return ERPException(status.HTTP_401_UNAUTHORIZED, code, message, details, message_km)


def forbidden(
    message: str = "Access or Segregation of Duties denied",
    details: Any = None,
    code: str = "FORBIDDEN",
    message_km: Optional[str] = None,
) -> ERPException:
    return ERPException(status.HTTP_403_FORBIDDEN, code, message, details, message_km)


def not_found(entity: str, entity_id: Any = None, message_km: Optional[str] = None) -> ERPException:
    msg = f"{entity} not found" if entity_id is None else f"{entity} ({entity_id}) not found"
    return ERPException(status.HTTP_404_NOT_FOUND, "NOT_FOUND", msg, message_km=message_km)


def conflict(
    message: str,
    code: str = "CONFLICT",
    details: Any = None,
    message_km: Optional[str] = None,
) -> ERPException:
    return ERPException(status.HTTP_409_CONFLICT, code, message, details, message_km)


def stale_version(entity: str, expected: int, actual: int) -> ERPException:
    return ERPException(
        status.HTTP_409_CONFLICT,
        "STALE_VERSION",
        f"{entity} has been modified concurrently (expected row_version={expected}, actual={actual})",
        details={"expected_row_version": expected, "actual_row_version": actual},
    )


def unprocessable(
    message: str,
    code: str = "VALIDATION_ERROR",
    details: Any = None,
    message_km: Optional[str] = None,
) -> ERPException:
    return ERPException(422, code, message, details, message_km)


def account_locked(
    message: str = "Account temporarily locked due to failed login attempts",
    message_km: Optional[str] = None,
) -> ERPException:
    return ERPException(status.HTTP_423_LOCKED, "ACCOUNT_LOCKED", message, message_km=message_km)


def rate_limited(message: str = "Too many requests", details: Any = None) -> ERPException:
    return ERPException(status.HTTP_429_TOO_MANY_REQUESTS, "RATE_LIMITED", message, details)


async def erp_exception_handler(request: Request, exc: ERPException) -> JSONResponse:
    trace_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.code,
                "message": exc.message,
                "message_km": exc.message_km,
                "details": exc.details,
                "request_id": trace_id,
            }
        },
        headers={"X-Request-ID": trace_id},
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    trace_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    errors = exc.errors()
    has_extra = any(e.get("type") == "extra_forbidden" for e in errors)
    code = "UNKNOWN_FIELD" if has_extra else "VALIDATION_ERROR"
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": code,
                "message": "Request validation failed",
                "message_km": _DEFAULT_KM_MESSAGES[code],
                "details": errors,
                "request_id": trace_id,
            }
        },
        headers={"X-Request-ID": trace_id},
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    trace_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected internal error occurred.",
                "message_km": _DEFAULT_KM_MESSAGES["INTERNAL_ERROR"],
                "details": None,
                "request_id": trace_id,
            }
        },
        headers={"X-Request-ID": trace_id},
    )
