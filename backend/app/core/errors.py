from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base application exception mapped to standardized JSON error payloads."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: Any | None = None,
    ) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details
        super().__init__(message)


class AuthenticationError(AppError):
    def __init__(self, message: str = "Authentication required or invalid credentials.", details: Any = None) -> None:
        super().__init__(code="AUTHENTICATION_ERROR", message=message, status_code=401, details=details)


class AuthorizationError(AppError):
    def __init__(self, message: str = "You do not have permission to perform this action.", details: Any = None) -> None:
        super().__init__(code="AUTHORIZATION_ERROR", message=message, status_code=403, details=details)


class NotFoundError(AppError):
    def __init__(self, message: str = "Requested resource was not found.", details: Any = None) -> None:
        super().__init__(code="NOT_FOUND", message=message, status_code=404, details=details)


class ValidationError(AppError):
    def __init__(self, message: str = "Input validation failed.", details: Any = None) -> None:
        super().__init__(code="VALIDATION_ERROR", message=message, status_code=422, details=details)


class ConflictError(AppError):
    def __init__(self, message: str = "Resource conflict occurred.", details: Any = None) -> None:
        super().__init__(code="CONFLICT", message=message, status_code=409, details=details)


class InvalidStateTransitionError(AppError):
    def __init__(self, message: str = "Invalid analysis state transition.", details: Any = None) -> None:
        super().__init__(code="INVALID_STATE_TRANSITION", message=message, status_code=409, details=details)


class FileParsingError(AppError):
    def __init__(self, message: str = "Failed to parse uploaded file.", details: Any = None) -> None:
        super().__init__(code="FILE_PARSING_ERROR", message=message, status_code=400, details=details)


def register_exception_handlers(app: FastAPI) -> None:
    """Register global standardized exception handlers on the FastAPI app."""

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "REQUEST_VALIDATION_ERROR",
                    "message": "Invalid request payload or parameters.",
                    "details": exc.errors(),
                }
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, _exc: Exception) -> JSONResponse:
        # Never leak stack traces, secrets, or private resume content to clients
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_SERVER_ERROR",
                    "message": "An unexpected internal error occurred.",
                    "details": None,
                }
            },
        )
