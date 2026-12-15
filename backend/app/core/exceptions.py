from typing import Any


class DatasetPlatformError(Exception):
    """Base domain exception mapped to structured HTTP error responses."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 400,
        code: str = "dataset_error",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details or {}


class UnsupportedFileError(DatasetPlatformError):
    def __init__(self, filename: str, allowed: tuple[str, ...]) -> None:
        super().__init__(
            f"Unsupported file type for '{filename}'. Supported extensions: {', '.join(allowed)}.",
            status_code=415,
            code="unsupported_file_type",
            details={"filename": filename, "allowed_extensions": list(allowed)},
        )


class FileTooLargeError(DatasetPlatformError):
    def __init__(self, size_bytes: int, max_bytes: int) -> None:
        max_mb = max_bytes / (1024 * 1024)
        super().__init__(
            f"Uploaded file exceeds the {max_mb:.0f} MB limit.",
            status_code=413,
            code="file_too_large",
            details={"size_bytes": size_bytes, "max_bytes": max_bytes},
        )


class EmptyDatasetError(DatasetPlatformError):
    def __init__(self, message: str = "The uploaded dataset contains no rows or columns.") -> None:
        super().__init__(message, status_code=400, code="empty_dataset")


class DatasetParseError(DatasetPlatformError):
    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=422, code="dataset_parse_error", details=details)


class InvalidSheetError(DatasetPlatformError):
    def __init__(self, sheet_name: str, available_sheets: list[str]) -> None:
        super().__init__(
            f"Worksheet '{sheet_name}' was not found. Available sheets: {', '.join(available_sheets)}.",
            status_code=400,
            code="invalid_sheet",
            details={"requested_sheet": sheet_name, "available_sheets": available_sheets},
        )


class DatasetNotFoundError(DatasetPlatformError):
    def __init__(self, dataset_id: str) -> None:
        super().__init__(
            f"Dataset '{dataset_id}' was not found.",
            status_code=404,
            code="dataset_not_found",
            details={"dataset_id": dataset_id},
        )
