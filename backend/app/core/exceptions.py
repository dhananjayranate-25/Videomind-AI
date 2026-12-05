from typing import Any, Optional


class VideoMindError(Exception):
    """Base domain exception with structured error code and HTTP status."""

    def __init__(
        self,
        message: str,
        code: str = "VIDEOMIND_ERROR",
        status_code: int = 400,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}


class ValidationError(VideoMindError):
    def __init__(self, message: str, code: str = "VALIDATION_ERROR", details: Optional[dict[str, Any]] = None):
        super().__init__(message, code=code, status_code=422, details=details)


class VideoUnavailableError(VideoMindError):
    def __init__(self, message: str, code: str = "VIDEO_UNAVAILABLE", details: Optional[dict[str, Any]] = None):
        super().__init__(message, code=code, status_code=400, details=details)


class MediaAccessRestrictedError(VideoMindError):
    """Raised when YouTube media cannot be extracted due to policy, DRM, or access restrictions."""

    def __init__(self, message: str, code: str = "MEDIA_ACCESS_RESTRICTED", details: Optional[dict[str, Any]] = None):
        super().__init__(message, code=code, status_code=403, details=details)


class ResourceNotFoundError(VideoMindError):
    def __init__(self, message: str, code: str = "NOT_FOUND"):
        super().__init__(message, code=code, status_code=404)


class UnauthorizedError(VideoMindError):
    def __init__(self, message: str = "Authentication required", code: str = "UNAUTHORIZED"):
        super().__init__(message, code=code, status_code=401)
