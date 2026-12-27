"""A small, per-sheet recipe stored alongside immutable raw data.

Single-process local app: the lock serializes recipe updates and the revision prevents
stale previews from overwriting changes. Atomic replacement avoids partial JSON files.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from pathlib import Path
from threading import RLock
from uuid import uuid4

import pandas as pd

from app.core.config import settings
from app.core.exceptions import DatasetPlatformError
from app.schemas.cleaning import (
    ApplyRequest,
    CleaningPreview,
    CleaningState,
    FitConfig,
    PreviewRequest,
    Recipe,
    Snapshot,
)
from app.services.cleaning import invalid, split_training, transform
from app.services.ingestion import build_preview_rows
from app.services.profiling import profile_bundle
from app.storage.repository import LocalDatasetRepository

LOCK = RLock()
TOKEN_KEY = secrets.token_bytes(32)
MAX_STEPS = 50


def conflict() -> DatasetPlatformError:
    return DatasetPlatformError(
        "The preview is stale or invalid. Reload the cleaning workspace and preview again.",
        status_code=409, code="cleaning_conflict",
    )


def snapshot(frame: pd.DataFrame, dataset_id: str, sheet: str | None) -> Snapshot:
    bundle = profile_bundle(frame, dataset_id, sheet)
    profile = bundle.profile
    sample = frame.iloc[:, :30]
    rows = build_preview_rows(sample, limit=8)
    for row in rows:
        for name, value in row.items():
            if isinstance(value, str) and len(value) > 300:
                row[name] = value[:300] + "..."
    return Snapshot(
        row_count=len(frame), column_count=len(frame.columns),
        missing_cells=profile.missing_cells, duplicate_rows=profile.duplicate_rows,
        outlier_cells=profile.outlier_cells, quality_score=profile.quality_score,
        assessed_weight_percent=bundle.quality.assessed_weight_percent,
        columns=list(frame.columns), preview_columns=list(sample.columns), rows=rows,
    )


class CleaningWorkspace:
    def __init__(self, repo: LocalDatasetRepository, dataset_id: str, sheet: str | None):
        self.dataset_id = dataset_id
        metadata = repo.get_metadata(dataset_id)
        self.sheet = metadata.active_sheet if sheet is None else sheet
        if metadata.file_format == "csv" and self.sheet is not None:
            raise invalid("CSV datasets do not have worksheets.")
        if metadata.file_format == "excel" and self.sheet not in metadata.sheet_names:
            raise invalid("Select a valid worksheet.")
        key = hashlib.sha256(repr(self.sheet).encode()).hexdigest()[:32]
        self.path = repo._dataset_root(dataset_id) / f"cleaning-{key}.json"
        self.raw = repo.load_raw_dataframe(
            dataset_id, settings.allowed_extensions, sheet_name=self.sheet,
        ).dataframe

    def recipe(self) -> Recipe:
        if not self.path.exists():
            return Recipe()
        return Recipe.model_validate_json(self.path.read_text(encoding="utf-8"))

    def save(self, recipe: Recipe) -> None:
        temporary: Path = self.path.with_name(f".cleaning-{uuid4().hex}.tmp")
        try:
            temporary.write_text(recipe.model_dump_json(indent=2), encoding="utf-8")
            os.replace(temporary, self.path)
        finally:
            temporary.unlink(missing_ok=True)

    def replay(self, recipe: Recipe, config: FitConfig) -> tuple[pd.DataFrame, pd.Index]:
        training = split_training(self.raw, config)
        frame = self.raw
        for entry in recipe.history:
            frame, _ = transform(frame, entry.operation, config, training)
        return frame, training

    def analysis_frame(self, source: str, revision: str | None = None):
        """One recipe snapshot for read-only EDA, insights and export."""
        recipe = self.recipe()
        if revision is not None and recipe.revision != revision:
            raise conflict()
        config = recipe.config or FitConfig()
        if source == "cleaned":
            frame, training = self.replay(recipe, config)
        else:
            frame = self.raw
            training = split_training(frame, config)
        training_only = config.mode == "ml"
        if training_only:
            frame = frame.loc[training.intersection(frame.index)]
        return frame, recipe, training_only

    def view(self, frame: pd.DataFrame, config: FitConfig, training: pd.Index) -> Snapshot:
        if config.mode == "ml":
            frame = frame.loc[training.intersection(frame.index)]
        return snapshot(frame, self.dataset_id, self.sheet)

    def state(self, recipe: Recipe | None = None) -> CleaningState:
        recipe = recipe or self.recipe()
        config = recipe.config or FitConfig()
        current, training = self.replay(recipe, config)
        original = self.view(self.raw, config, training)
        return CleaningState(
            recipe=recipe, original=original,
            current=original if not recipe.history else self.view(current, config, training),
            train_rows=len(training) if config.mode == "ml" else None,
            holdout_rows=len(self.raw) - len(training) if config.mode == "ml" else None,
        )

    def token(self, request: PreviewRequest) -> str:
        payload = PreviewRequest(
            revision=request.revision, config=request.config, operation=request.operation,
        ).model_dump_json()
        return hmac.new(
            TOKEN_KEY, f"{self.dataset_id}:{self.sheet!r}:{payload}".encode(), "sha256",
        ).hexdigest()

    def preview(self, recipe: Recipe, request: PreviewRequest) -> CleaningPreview:
        if recipe.revision != request.revision:
            raise conflict()
        if recipe.config is not None and recipe.config != request.config:
            raise invalid("Reset the recipe before changing the fitting configuration.")
        if len(recipe.history) >= MAX_STEPS:
            raise invalid(f"A recipe supports up to {MAX_STEPS} transformations.")
        frame, training = self.replay(recipe, request.config)
        result, change = transform(frame, request.operation, request.config, training)
        if request.config.mode == "ml":
            # Report training changes only; never show holdout data or its quality.
            _, change = transform(
                frame.loc[training], request.operation, request.config, training,
            )
        return CleaningPreview(
            token=self.token(request),
            before=self.view(frame, request.config, training),
            after=self.view(result, request.config, training), change=change,
            train_rows=len(training) if request.config.mode == "ml" else None,
            holdout_rows=len(self.raw) - len(training) if request.config.mode == "ml" else None,
        )

    def apply(self, request: ApplyRequest) -> CleaningState:
        with LOCK:
            recipe = self.recipe()
            if not hmac.compare_digest(self.token(request), request.token):
                raise conflict()
            preview = self.preview(recipe, request)
            updated = Recipe(
                revision=uuid4().hex, config=request.config,
                history=[*recipe.history, preview.change],
            )
            original = self.view(
                self.raw, request.config, split_training(self.raw, request.config),
            )
            state = CleaningState(
                recipe=updated, original=original, current=preview.after,
                train_rows=preview.train_rows, holdout_rows=preview.holdout_rows,
            )
            self.save(updated)
            return state

    def reset(self, revision: str) -> CleaningState:
        with LOCK:
            if self.recipe().revision != revision:
                raise conflict()
            recipe = Recipe(revision=uuid4().hex)
            state = self.state(recipe)
            self.save(recipe)
            return state

    def export(self, partition: str) -> str:
        recipe = self.recipe()
        config = recipe.config or FitConfig()
        frame, training = self.replay(recipe, config)
        if config.mode == "ml":
            if partition not in {"train", "holdout"}:
                raise invalid("Export training and holdout separately in ML mode.")
            frame = frame.loc[training if partition == "train" else frame.index.difference(training)]
        elif partition != "all":
            raise invalid("Analysis mode exports the whole cleaned dataset.")
        return frame.to_csv(index=False)
