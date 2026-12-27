from __future__ import annotations

import json
import logging
import os
import re
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

from app.core.exceptions import DatasetNotFoundError
from app.schemas.dataset import DatasetListItem, DatasetMetadata
from app.schemas.profile import ProfileBundle
from app.services.ingestion import ParsedDataset, parse_dataset_bytes
from app.services.type_detector import summarize_columns
from app.storage.profile_cache import cached_profile

logger = logging.getLogger(__name__)
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _sanitize_filename(filename: str) -> str:
    base = Path(filename).name
    cleaned = _SAFE_FILENAME_RE.sub("_", base).strip("._")
    return cleaned or "dataset.csv"


class LocalDatasetRepository:
    """Stores raw uploaded datasets immutably alongside persisted metadata JSON."""

    def __init__(self, datasets_dir: Path) -> None:
        self.datasets_dir = datasets_dir
        self.datasets_dir.mkdir(parents=True, exist_ok=True)

    def _dataset_root(self, dataset_id: str) -> Path:
        # Prevent path traversal by allowing only clean UUID/alphanumeric IDs
        if not re.fullmatch(r"[A-Za-z0-9_-]+", dataset_id):
            raise DatasetNotFoundError(dataset_id)
        return self.datasets_dir / dataset_id

    def create_from_upload(
        self,
        *,
        original_filename: str,
        raw_bytes: bytes,
        parsed: ParsedDataset,
    ) -> DatasetMetadata:
        dataset_id = uuid4().hex[:12]
        root = self._dataset_root(dataset_id)
        raw_dir = root / "raw"
        raw_dir.mkdir(parents=True, exist_ok=True)

        safe_name = _sanitize_filename(original_filename)
        raw_path = raw_dir / safe_name
        raw_path.write_bytes(raw_bytes)

        columns, semantic_counts = summarize_columns(parsed.dataframe)

        metadata = DatasetMetadata(
            dataset_id=dataset_id,
            original_filename=Path(original_filename).name,
            file_format=parsed.file_format,
            file_size_bytes=len(raw_bytes),
            uploaded_at=datetime.now(UTC),
            row_count=int(parsed.dataframe.shape[0]),
            column_count=int(parsed.dataframe.shape[1]),
            encoding=parsed.encoding,
            delimiter=parsed.delimiter,
            sheet_names=parsed.sheet_names or [],
            active_sheet=parsed.active_sheet,
            semantic_type_counts=semantic_counts,
            columns=columns,
        )

        manifest = {
            "metadata": metadata.model_dump(mode="json"),
            "raw_filename": safe_name,
        }
        (root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return metadata

    def get_metadata(self, dataset_id: str) -> DatasetMetadata:
        manifest_path = self._dataset_root(dataset_id) / "manifest.json"
        if not manifest_path.exists():
            raise DatasetNotFoundError(dataset_id)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        return DatasetMetadata.model_validate(manifest["metadata"])

    def load_raw_dataframe(
        self, dataset_id: str, allowed_extensions: tuple[str, ...], sheet_name: str | None = None,
    ) -> ParsedDataset:
        root = self._dataset_root(dataset_id)
        manifest_path = root / "manifest.json"
        if not manifest_path.exists():
            raise DatasetNotFoundError(dataset_id)

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        metadata = DatasetMetadata.model_validate(manifest["metadata"])
        raw_path = root / "raw" / manifest["raw_filename"]
        if not raw_path.exists():
            raise DatasetNotFoundError(dataset_id)

        raw_bytes = raw_path.read_bytes()
        return parse_dataset_bytes(
            metadata.original_filename,
            raw_bytes,
            allowed_extensions=allowed_extensions,
            sheet_name=sheet_name if sheet_name is not None else metadata.active_sheet,
        )

    def get_profile_bundle(
        self, dataset_id: str, allowed_extensions: tuple[str, ...], sheet_name: str | None = None,
    ) -> ProfileBundle:
        return cached_profile(self._dataset_root(dataset_id), dataset_id, allowed_extensions, sheet_name)

    def switch_excel_sheet(
        self,
        dataset_id: str,
        sheet_name: str,
        allowed_extensions: tuple[str, ...],
    ) -> tuple[DatasetMetadata, ParsedDataset]:
        root = self._dataset_root(dataset_id)
        manifest_path = root / "manifest.json"
        if not manifest_path.exists():
            raise DatasetNotFoundError(dataset_id)

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        metadata = DatasetMetadata.model_validate(manifest["metadata"])
        raw_path = root / "raw" / manifest["raw_filename"]
        if not raw_path.exists():
            raise DatasetNotFoundError(dataset_id)

        raw_bytes = raw_path.read_bytes()
        parsed = parse_dataset_bytes(
            metadata.original_filename,
            raw_bytes,
            allowed_extensions=allowed_extensions,
            sheet_name=sheet_name,
        )
        columns, semantic_counts = summarize_columns(parsed.dataframe)
        updated_meta = metadata.model_copy(
            update={
                "row_count": int(parsed.dataframe.shape[0]),
                "column_count": int(parsed.dataframe.shape[1]),
                "active_sheet": parsed.active_sheet,
                "sheet_names": parsed.sheet_names or [],
                "semantic_type_counts": semantic_counts,
                "columns": columns,
            }
        )
        manifest["metadata"] = updated_meta.model_dump(mode="json")
        temporary = root / f".manifest-{uuid4().hex}.tmp"
        temporary.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        try:
            os.replace(temporary, manifest_path)
        finally:
            temporary.unlink(missing_ok=True)
        return updated_meta, parsed

    def list_datasets(self) -> list[DatasetListItem]:
        items: list[DatasetListItem] = []
        if not self.datasets_dir.exists():
            return items

        for entry in self.datasets_dir.iterdir():
            if not entry.is_dir():
                continue
            manifest_path = entry / "manifest.json"
            if not manifest_path.exists():
                continue
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                meta = DatasetMetadata.model_validate(manifest["metadata"])
                items.append(
                    DatasetListItem(
                        dataset_id=meta.dataset_id,
                        original_filename=meta.original_filename,
                        file_format=meta.file_format,
                        file_size_bytes=meta.file_size_bytes,
                        uploaded_at=meta.uploaded_at,
                        row_count=meta.row_count,
                        column_count=meta.column_count,
                        active_sheet=meta.active_sheet,
                    )
                )
            except (OSError, json.JSONDecodeError, ValidationError, KeyError) as exc:
                logger.warning("Skipping unreadable dataset manifest at %s: %s", manifest_path, exc)
                continue

        items.sort(key=lambda item: item.uploaded_at, reverse=True)
        return items
