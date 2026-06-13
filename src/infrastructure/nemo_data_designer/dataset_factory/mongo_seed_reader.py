"""Read seed rows from Islah's existing Mongo infrastructure."""

from __future__ import annotations

import asyncio
import threading
from typing import Any, Awaitable


class RepoMongoSeedUnavailable(RuntimeError):
    """Raised when the repo Mongo layer cannot be used for seed loading."""


def read_seed_rows_from_repo_mongo(
    *,
    project_id: str,
    keep_fields: list[str],
    text_field: str,
    id_fields: list[str],
    metadata_fields: list[str],
    limit: int = 0,
) -> list[dict[str, Any]]:
    if not project_id:
        raise RepoMongoSeedUnavailable("project_id is required to load seed chunks from Mongo.")

    return _run_async_blocking(
        _read_seed_rows_from_repo_mongo_async(
            project_id=project_id,
            keep_fields=keep_fields,
            text_field=text_field,
            id_fields=id_fields,
            metadata_fields=metadata_fields,
            limit=limit,
        )
    )


async def _read_seed_rows_from_repo_mongo_async(
    *,
    project_id: str,
    keep_fields: list[str],
    text_field: str,
    id_fields: list[str],
    metadata_fields: list[str],
    limit: int,
) -> list[dict[str, Any]]:
    try:
        from infrastructure.db.mongo.mongo import mongo
        from infrastructure.db.mongo.repositories.mongo_chunk_repository import MongoChunkRepository
    except Exception as exc:
        raise RepoMongoSeedUnavailable(
            "Could not import Islah Mongo connector/repository. Expected "
            "infrastructure.db.mongo.mongo and MongoChunkRepository."
        ) from exc

    connected_here = False

    try:
        try:
            mongo.get_database()
        except RuntimeError:
            await mongo.connect()
            connected_here = True

        repository = MongoChunkRepository(project_id=project_id)
        try:
            chunks = await repository.get_chunks()
        except TypeError:
            chunks = await repository.get_chunks(project_id=project_id)

        chunks = sorted(
            chunks,
            key=lambda chunk: (
                str(getattr(chunk, "document_id", "") or ""),
                _safe_int(getattr(chunk, "chunk_index", 0)),
                str(getattr(chunk, "filename", "") or ""),
            ),
        )

        if limit > 0:
            chunks = chunks[:limit]

        rows = [
            _chunk_to_seed_row(
                chunk=chunk,
                keep_fields=keep_fields,
                text_field=text_field,
                id_fields=id_fields,
                metadata_fields=metadata_fields,
            )
            for chunk in chunks
        ]
        return [row for row in rows if str(row.get(text_field, "")).strip()]

    finally:
        if connected_here:
            await mongo.close()


def _run_async_blocking(awaitable: Awaitable[list[dict[str, Any]]]) -> list[dict[str, Any]]:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(awaitable)

    result_box: dict[str, Any] = {}

    def runner() -> None:
        try:
            result_box["result"] = asyncio.run(awaitable)
        except BaseException as exc:
            result_box["error"] = exc

    thread = threading.Thread(target=runner, daemon=True)
    thread.start()
    thread.join()

    if "error" in result_box:
        raise result_box["error"]
    return result_box.get("result", [])


def _chunk_to_seed_row(
    *,
    chunk: Any,
    keep_fields: list[str],
    text_field: str,
    id_fields: list[str],
    metadata_fields: list[str],
) -> dict[str, Any]:
    metadata = _safe_metadata(getattr(chunk, "metadata", {}) or {})
    nested_metadata = _safe_metadata(metadata.get("metadata", {}) or {})

    wanted_fields = _dedupe([*keep_fields, *id_fields, *metadata_fields, text_field])
    row: dict[str, Any] = {}

    for field in wanted_fields:
        row[field] = _json_safe_value(
            _field_value(
                field=field,
                chunk=chunk,
                metadata=metadata,
                nested_metadata=nested_metadata,
                text_field=text_field,
            )
        )

    row[text_field] = _json_safe_value(getattr(chunk, "text", row.get(text_field, "")) or "")
    return row


def _field_value(
    *,
    field: str,
    chunk: Any,
    metadata: dict[str, Any],
    nested_metadata: dict[str, Any],
    text_field: str,
) -> Any:
    if field == text_field or field == "text":
        return getattr(chunk, "text", "")
    if field == "project_id":
        return getattr(chunk, "project_id", "")
    if field == "document_id":
        return getattr(chunk, "document_id", "") or _metadata_value(metadata, nested_metadata, "document_id", "doc_id")
    if field == "doc_id":
        return _metadata_value(metadata, nested_metadata, "doc_id", "document_id") or getattr(chunk, "document_id", "")
    if field == "filename":
        return getattr(chunk, "filename", "") or _metadata_value(metadata, nested_metadata, "filename", "source_file")
    if field in {"chunk_id", "chunk_index"}:
        return _metadata_value(metadata, nested_metadata, field, "chunk_id", "chunk_index", "id") or getattr(chunk, "chunk_index", "")
    if field in {"title", "section", "domain", "source", "page", "page_number", "created_at"}:
        return _metadata_value(metadata, nested_metadata, field)
    if field in metadata:
        return metadata[field]
    if field in nested_metadata:
        return nested_metadata[field]
    return getattr(chunk, field, "")


def _metadata_value(metadata: dict[str, Any], nested_metadata: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = metadata.get(key)
        if value not in (None, ""):
            return value
        value = nested_metadata.get(key)
        if value not in (None, ""):
            return value
    return ""


def _safe_metadata(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _json_safe_value(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, (str, int, float, bool, list, dict)):
        return value
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _safe_int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _dedupe(values: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        value = str(value).strip()
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return result
