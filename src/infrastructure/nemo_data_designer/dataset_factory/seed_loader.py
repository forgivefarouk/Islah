"""Seed dataset resolution for config-driven NeMo Data Designer generation."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
from loguru import logger

from infrastructure.nemo_data_designer.dataset_factory.mongo_seed_reader import (
    RepoMongoSeedUnavailable,
    read_seed_rows_from_repo_mongo,
)
from infrastructure.nemo_data_designer.dataset_factory.prompt_loader import resolve_path


class SeedConfigError(ValueError):
    """Raised when seed configuration cannot be resolved."""


@dataclass
class ResolvedSeedSource:
    path: Path
    records: int
    source_type: str
    text_field: str
    id_fields: list[str]


class SeedResolver:
    """Resolve seed input from JSONL, pipeline-exported seed, repo Mongo, or PyMongo."""

    def __init__(self, cfg: dict[str, Any], config_dir: Path) -> None:
        self.cfg = cfg
        self.config_dir = config_dir

    def resolve(
        self,
        seed_cfg: dict[str, Any],
        *,
        dataset_name: str,
        output_dir: Path,
    ) -> ResolvedSeedSource | None:
        if not bool(seed_cfg.get("enabled", True)):
            logger.info("Seed dataset disabled.")
            return None

        text_field = str(seed_cfg.get("text_field", "text"))
        id_fields = self._list_of_strings(seed_cfg.get("id_fields", []))
        metadata_fields = self._list_of_strings(seed_cfg.get("metadata_fields", []))
        keep_fields = self._seed_keep_fields(text_field=text_field, id_fields=id_fields, metadata_fields=metadata_fields)
        limit = int(seed_cfg.get("limit", 0) or 0)

        explicit_path = seed_cfg.get("path") or os.getenv("ISLAH_SEED_PATH") or os.getenv("SEED_JSONL_PATH")
        if explicit_path:
            return self._resolve_existing_seed_file(
                explicit_path,
                source_type="jsonl",
                text_field=text_field,
                id_fields=id_fields,
            )

        pipeline_seed = self._pipeline_exported_seed_path()
        if pipeline_seed and pipeline_seed.exists():
            return self._resolve_existing_seed_file(
                pipeline_seed,
                source_type="pipeline_exported_jsonl",
                text_field=text_field,
                id_fields=id_fields,
            )

        source_type = str(seed_cfg.get("source_type", "auto") or "auto").lower().strip()
        if source_type in {"auto", "mongo", "mongodb", "repo_mongo"}:
            project_id = self._project_id()
            if project_id:
                try:
                    rows = read_seed_rows_from_repo_mongo(
                        project_id=project_id,
                        keep_fields=keep_fields,
                        text_field=text_field,
                        id_fields=id_fields,
                        metadata_fields=metadata_fields,
                        limit=limit,
                    )
                    return self._write_rows_as_seed(
                        rows=rows,
                        output_dir=output_dir,
                        dataset_name=dataset_name,
                        source_type="repo_mongo",
                        text_field=text_field,
                        id_fields=id_fields,
                    )
                except RepoMongoSeedUnavailable as exc:
                    logger.warning("Repo Mongo seed reader unavailable: {}", exc)

            if os.getenv("MONGODB_URI") or os.getenv("MONGO_URI"):
                rows = self._read_seed_rows_with_pymongo(
                    seed_cfg=seed_cfg,
                    keep_fields=keep_fields,
                    text_field=text_field,
                    id_fields=id_fields,
                    metadata_fields=metadata_fields,
                    limit=limit,
                )
                return self._write_rows_as_seed(
                    rows=rows,
                    output_dir=output_dir,
                    dataset_name=dataset_name,
                    source_type="pymongo",
                    text_field=text_field,
                    id_fields=id_fields,
                )

        if source_type in {"none", "disabled"}:
            return None

        raise SeedConfigError(
            "Could not resolve seed input. Set seed.path, keep seed.source_type=auto with runtime.project_id, "
            "or provide ISLAH_SEED_PATH/SEED_JSONL_PATH."
        )

    def _resolve_existing_seed_file(
        self,
        path_value: str | Path,
        *,
        source_type: str,
        text_field: str,
        id_fields: list[str],
    ) -> ResolvedSeedSource:
        path = resolve_path(str(path_value), self.config_dir)
        if not path.exists():
            raise FileNotFoundError(f"Seed JSONL file not found: {path}")

        rows = self._read_jsonl(path)
        self._validate_seed_rows(rows, path=path, text_field=text_field, id_fields=id_fields)
        return ResolvedSeedSource(
            path=path,
            records=len(rows),
            source_type=source_type,
            text_field=text_field,
            id_fields=id_fields,
        )

    def _pipeline_exported_seed_path(self) -> Path | None:
        project_id = self._project_id()
        base_data_dir = self._runtime_value("base_data_dir")
        if not project_id or not base_data_dir:
            return None
        return (
            Path(str(base_data_dir)).expanduser()
            / "outputs"
            / project_id
            / "synthetic_sft"
            / "seed"
            / "mongo_chunks_seed.jsonl"
        )

    def _project_id(self) -> str:
        return str(
            self._runtime_value("project_id")
            or os.getenv("ISLAH_PROJECT_ID")
            or os.getenv("PROJECT_ID")
            or ""
        ).strip()

    def _runtime_value(self, key: str) -> Any:
        runtime = self.cfg.get("runtime", {}) if isinstance(self.cfg.get("runtime"), dict) else {}
        return runtime.get(key)

    def _seed_keep_fields(self, *, text_field: str, id_fields: list[str], metadata_fields: list[str]) -> list[str]:
        default_fields = [
            text_field,
            "doc_id",
            "document_id",
            "chunk_id",
            "chunk_index",
            "title",
            "section",
            "domain",
            "filename",
        ]
        return self._dedupe([*default_fields, *id_fields, *metadata_fields])

    def _read_seed_rows_with_pymongo(
        self,
        *,
        seed_cfg: dict[str, Any],
        keep_fields: list[str],
        text_field: str,
        id_fields: list[str],
        metadata_fields: list[str],
        limit: int,
    ) -> list[dict[str, Any]]:
        try:
            from pymongo import MongoClient
        except Exception as exc:
            raise SeedConfigError("pymongo is required for direct Mongo seed loading.") from exc

        uri = os.getenv("MONGODB_URI") or os.getenv("MONGO_URI")
        database_name = seed_cfg.get("database") or os.getenv("MONGO_DATABASE") or os.getenv("MONGODB_DATABASE")
        collection_name = seed_cfg.get("collection") or os.getenv("MONGO_COLLECTION") or "chunks"
        project_id = self._project_id()

        if not uri or not database_name:
            raise SeedConfigError("Direct Mongo seed loading requires MONGODB_URI/MONGO_URI and MONGO_DATABASE.")

        query: dict[str, Any] = {}
        if project_id:
            query["project_id"] = project_id

        client = MongoClient(uri)
        try:
            cursor = client[str(database_name)][str(collection_name)].find(query)
            if limit > 0:
                cursor = cursor.limit(limit)
            rows = [
                self._mongo_doc_to_seed_row(
                    doc=doc,
                    keep_fields=keep_fields,
                    text_field=text_field,
                    id_fields=id_fields,
                    metadata_fields=metadata_fields,
                )
                for doc in cursor
            ]
            return [row for row in rows if str(row.get(text_field, "")).strip()]
        finally:
            client.close()

    def _mongo_doc_to_seed_row(
        self,
        *,
        doc: dict[str, Any],
        keep_fields: list[str],
        text_field: str,
        id_fields: list[str],
        metadata_fields: list[str],
    ) -> dict[str, Any]:
        metadata = doc.get("metadata") if isinstance(doc.get("metadata"), dict) else {}
        nested_metadata = metadata.get("metadata") if isinstance(metadata.get("metadata"), dict) else {}
        wanted_fields = self._dedupe([*keep_fields, *id_fields, *metadata_fields, text_field])
        row: dict[str, Any] = {}

        for field in wanted_fields:
            value = doc.get(field, metadata.get(field, nested_metadata.get(field, "")))
            row[field] = self._json_safe_value(value)

        row[text_field] = self._json_safe_value(doc.get(text_field) or doc.get("text") or "")
        return row

    def _write_rows_as_seed(
        self,
        *,
        rows: list[dict[str, Any]],
        output_dir: Path,
        dataset_name: str,
        source_type: str,
        text_field: str,
        id_fields: list[str],
    ) -> ResolvedSeedSource:
        if not rows:
            raise SeedConfigError(f"No valid seed rows found from {source_type}.")

        seed_dir = output_dir / "seed"
        seed_dir.mkdir(parents=True, exist_ok=True)
        path = seed_dir / f"{dataset_name}_seed.jsonl"
        self._write_jsonl(path, rows)
        self._validate_seed_rows(rows, path=path, text_field=text_field, id_fields=id_fields)

        logger.success("Resolved {} seed rows from {} into {}", len(rows), source_type, path)
        return ResolvedSeedSource(
            path=path,
            records=len(rows),
            source_type=source_type,
            text_field=text_field,
            id_fields=id_fields,
        )

    @staticmethod
    def _read_jsonl(path: Path) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        with path.open("r", encoding="utf-8") as file:
            for line_number, line in enumerate(file, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    value = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise SeedConfigError(f"Invalid JSONL at {path}:{line_number}: {exc}") from exc
                if not isinstance(value, dict):
                    raise SeedConfigError(f"JSONL seed row must be an object at {path}:{line_number}")
                rows.append(value)
        return rows

    @staticmethod
    def _validate_seed_rows(
        rows: list[dict[str, Any]],
        *,
        path: Path,
        text_field: str,
        id_fields: list[str],
    ) -> None:
        if not rows:
            raise SeedConfigError(f"Seed JSONL has no rows: {path}")

        for index, row in enumerate(rows, start=1):
            if text_field not in row:
                raise SeedConfigError(f"Seed row {index} in {path} is missing required text field: {text_field}")
            if not str(row.get(text_field, "")).strip():
                raise SeedConfigError(f"Seed row {index} in {path} has an empty `{text_field}` field.")

        optional_missing = sorted({field for row in rows for field in id_fields if field and field not in row})
        if optional_missing:
            logger.warning(
                "Seed file {} is missing optional id/metadata fields in some rows: {}",
                path,
                ", ".join(optional_missing),
            )

    @staticmethod
    def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
        with path.open("w", encoding="utf-8") as file:
            for row in rows:
                file.write(json.dumps(row, ensure_ascii=False) + "\n")

    @staticmethod
    def _list_of_strings(value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        return [str(value).strip()] if str(value).strip() else []

    @staticmethod
    def _dedupe(values: list[str]) -> list[str]:
        result: list[str] = []
        seen: set[str] = set()
        for value in values:
            value = str(value).strip()
            if value and value not in seen:
                seen.add(value)
                result.append(value)
        return result

    @staticmethod
    def _json_safe_value(value: Any) -> Any:
        if value is None:
            return ""
        if isinstance(value, (str, int, float, bool, list, dict)):
            return value
        if hasattr(value, "isoformat"):
            return value.isoformat()
        return str(value)

    @staticmethod
    def _dataframe_to_seed_rows(df: pd.DataFrame, *, keep_fields: list[str], text_field: str) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for _, row in df.iterrows():
            item: dict[str, Any] = {}
            for field in keep_fields:
                if field not in df.columns:
                    continue
                value = row[field]
                if pd.isna(value):
                    value = ""
                item[field] = value.item() if hasattr(value, "item") else value
            if str(item.get(text_field, "")).strip():
                rows.append(item)
        return rows
