"""Unified service-layer error model for the UI UX Pro Max MCP package."""

from __future__ import annotations

from ..models import ErrorInfo, JsonDict, failure_response


class UiuxProMaxError(Exception):
    """Base exception type for recoverable service-layer errors."""

    code = "uiux_error"
    default_message = "UI UX Pro Max service error."
    retryable = False

    def __init__(
        self,
        message: str | None = None,
        *,
        details: JsonDict | None = None,
        retryable: bool | None = None,
    ) -> None:
        self.message = message or self.default_message
        self.details = details or {}
        self.retryable = self.retryable if retryable is None else retryable
        super().__init__(self.message)

    def to_error_info(self) -> ErrorInfo:
        return ErrorInfo(
            code=self.code,
            message=self.message,
            details=self.details,
            retryable=self.retryable,
        )


class ValidationError(UiuxProMaxError):
    code = "validation_error"
    default_message = "Input validation failed."


class UnsupportedDomainError(ValidationError):
    code = "unsupported_domain"
    default_message = "Unsupported knowledge domain."


class UnsupportedStackError(ValidationError):
    code = "unsupported_stack"
    default_message = "Unsupported stack."


class UnsupportedOutputFormatError(ValidationError):
    code = "unsupported_output_format"
    default_message = "Unsupported output format."


class DataFileNotFoundError(UiuxProMaxError):
    code = "data_file_not_found"
    default_message = "Required data file was not found."


class PathValidationError(UiuxProMaxError):
    code = "path_validation_error"
    default_message = "Invalid path input."


class WorkspaceBoundaryError(PathValidationError):
    code = "workspace_boundary_error"
    default_message = (
        "Target path must stay inside the workspace root. If this MCP is being used from another workspace, update UIUX_PRO_MAX_MCP_WORKSPACE_ROOT in the MCP client config to that workspace root. If the model selected the wrong write location, change output_dir to '.' or another path relative to the configured workspace root."
    )


class FileConflictError(UiuxProMaxError):
    code = "file_conflict"
    default_message = "Target file already exists."


class PersistenceError(UiuxProMaxError):
    code = "persistence_error"
    default_message = "Failed to persist files."


class InternalServiceError(UiuxProMaxError):
    code = "internal_error"
    default_message = "Unexpected internal service error."
    retryable = True


def to_error_response(error: Exception) -> JsonDict:
    """Convert known and unknown exceptions into the standard response envelope."""

    if isinstance(error, UiuxProMaxError):
        return failure_response(error.to_error_info())

    internal_error = InternalServiceError(
        details={
            "exception_type": error.__class__.__name__,
            "message": str(error),
        }
    )
    return failure_response(internal_error.to_error_info())
