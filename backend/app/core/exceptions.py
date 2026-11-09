"""Custom application exceptions for KisanSaathi-AI.

Provides a unified domain exception hierarchy ensuring consistent error envelopes
and zero-leakage error handling across the application.
"""

from typing import Any, Dict, List, Optional


def _scrub(value: Any) -> Any:
    """Safely scrub secrets from exception messages or details."""
    try:
        from app.core.security import scrub_secrets
        return scrub_secrets(value)
    except (ImportError, AttributeError):
        return value


class AppException(Exception):
    """Base application exception for all domain errors."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        error_code: str = "BAD_REQUEST",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        clean_message = _scrub(message) if message else ""
        clean_details = _scrub(details) if details else {}
        super().__init__(clean_message)
        self.message = clean_message
        self.status_code = status_code
        self.error_code = error_code
        self.details = clean_details


class ServiceException(AppException):
    """Raised when an external AI or data provider service (Gnani, Gemini, Open-Meteo) fails."""

    def __init__(
        self,
        provider: str,
        message: str,
        status_code: int = 502,
        retryable: bool = False,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        extra_details = {"provider": provider, "retryable": retryable}
        if details:
            extra_details.update(details)
        super().__init__(
            message=message,
            status_code=status_code,
            error_code=f"{provider.upper()}_SERVICE_ERROR",
            details=extra_details,
        )


class CredentialValidationError(AppException):
    """Raised when critical provider credentials fail startup or runtime validation."""

    def __init__(self, message: str) -> None:
        super().__init__(
            message=message,
            status_code=500,
            error_code="CREDENTIAL_VALIDATION_ERROR",
        )


class AudioProcessingError(AppException):
    """Raised when audio conversion, transcription input, or decoding fails."""

    def __init__(
        self,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=400,
            error_code="AUDIO_PROCESSING_ERROR",
            details=details,
        )


class ImageProcessingError(AppException):
    """Raised when image upload, format inspection, or decoding fails."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status_code,
            error_code="IMAGE_PROCESSING_ERROR",
            details=details,
        )


class SafetyViolationException(AppException):
    """Raised when input or generated agricultural advice violates CIBRC safety rules."""

    def __init__(
        self,
        message: str,
        blocked_chemicals: Optional[List[str]] = None,
        escalated: bool = False,
    ) -> None:
        super().__init__(
            message=message,
            status_code=400,
            error_code="SAFETY_VIOLATION",
            details={
                "blocked_chemicals": blocked_chemicals or [],
                "escalated": escalated,
                "emergency_contact": "1800-180-1551 (Kisan Call Centre)",
            },
        )


class ResourceNotFoundError(AppException):
    """Raised when a requested database or domain resource does not exist."""

    def __init__(self, resource_type: str, resource_id: str) -> None:
        super().__init__(
            message=f"{resource_type} with ID '{resource_id}' was not found.",
            status_code=404,
            error_code="RESOURCE_NOT_FOUND",
            details={"resource_type": resource_type, "resource_id": resource_id},
        )
