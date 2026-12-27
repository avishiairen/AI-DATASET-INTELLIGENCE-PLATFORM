from __future__ import annotations

import hashlib
import json
import logging
import os
from pathlib import Path
from threading import Lock
from uuid import uuid4

from pydantic import ValidationError

from app.core.exceptions import DatasetNotFoundError, InvalidSheetError
from app.schemas.dataset import DatasetMetadata
from app.schemas.profile import ProfileBundle
from app.services.ingestion import parse_dataset_bytes
from app.services.profiling import profile_bundle

logger = logging.getLogger(__name__)
PROFILE_VERSION = "phase2-v2"
# A bounded per-process lock pool prevents three simultaneous endpoint calls
# recomputing the same sheet; atomic replacement also protects other workers.
_LOCKS = [Lock() for _ in range(64)]


def cached_profile(
    root: Path, dataset_id: str, allowed_extensions: tuple[str, ...],
    sheet_name: str | None = None,
) -> ProfileBundle:
    manifest_path = root / "manifest.json"
    if not manifest_path.exists():
        raise DatasetNotFoundError(dataset_id)
    with _LOCKS[hash(str(root)) % len(_LOCKS)]:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        metadata = DatasetMetadata.model_validate(manifest["metadata"])
        sheet = metadata.active_sheet if sheet_name is None else sheet_name
        if sheet_name is not None and sheet not in metadata.sheet_names:
            raise InvalidSheetError(sheet_name, metadata.sheet_names)
        raw = root / "raw" / manifest["raw_filename"]
        if not raw.exists():
            raise DatasetNotFoundError(dataset_id)
        info = raw.stat()
        # Raw files are immutable by design. The stat guard also invalidates
        # the cache if an operator changes the archive outside the application.
        key = hashlib.sha256(json.dumps(
            [PROFILE_VERSION, sheet, raw.name, info.st_size, info.st_mtime_ns],
            ensure_ascii=False,
        ).encode()).hexdigest()
        location = root / f"profile-{key}.json"
        if location.exists():
            try:
                return ProfileBundle.model_validate_json(location.read_text(encoding="utf-8"))
            except (OSError, ValidationError) as exc:
                logger.warning("Ignoring unreadable profile cache for %s: %s", dataset_id, exc)

        parsed = parse_dataset_bytes(
            metadata.original_filename, raw.read_bytes(),
            allowed_extensions=allowed_extensions, sheet_name=sheet,
        )
        bundle = profile_bundle(parsed.dataframe, dataset_id, parsed.active_sheet)
        temp = root / f".profile-{uuid4().hex}.tmp"
        try:
            temp.write_text(bundle.model_dump_json(), encoding="utf-8")
            os.replace(temp, location)
        except OSError:
            logger.warning("Unable to persist profile for %s", dataset_id, exc_info=True)
        finally:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                logger.warning("Unable to remove temporary profile file", exc_info=True)
        return bundle
