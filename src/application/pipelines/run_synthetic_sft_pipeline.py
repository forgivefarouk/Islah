from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from loguru import logger
from omegaconf import DictConfig, OmegaConf

from application.synthetic_sft_generation import GenerateSyntheticSFTUseCase
from infrastructure.config.hydra_loader import load_hydra_config
from infrastructure.db.mongo.repositories.mongo_chunk_repository import MongoChunkRepository
from infrastructure.nemo_data_designer import NemoDataDesignerSFTGenerator


class SyntheticSFTPipeline:
    """
    Pipeline flow kept from the previous implementation:

    1. Load the Hydra config.
    2. Read project chunks from MongoDB.
    3. Export Mongo chunks to a JSONL seed file.
    4. Patch the config with runtime.project_id, seed.path, and runtime.output_dir.
    5. Run the config-driven NeMo Data Designer generator.
    """

    def _normalize_chunk_to_seed_row(self, chunk: Any) -> dict[str, Any] | None:
        text = str(getattr(chunk, "text", "") or "").strip()
        if not text:
            return None

        metadata = getattr(chunk, "metadata", {}) or {}
        if not isinstance(metadata, dict):
            metadata = {}

        nested_metadata = metadata.get("metadata", {}) or {}
        if not isinstance(nested_metadata, dict):
            nested_metadata = {}

        document_id = str(getattr(chunk, "document_id", "") or "")
        chunk_index = getattr(chunk, "chunk_index", None)
        filename = str(getattr(chunk, "filename", "") or "")

        return {
            "text": text,
            "doc_id": str(metadata.get("doc_id") or nested_metadata.get("doc_id") or document_id),
            "document_id": document_id,
            "chunk_id": str(metadata.get("chunk_id") or nested_metadata.get("chunk_id") or chunk_index or ""),
            "chunk_index": chunk_index,
            "title": str(metadata.get("title") or nested_metadata.get("title") or ""),
            "section": str(metadata.get("section") or nested_metadata.get("section") or ""),
            "domain": str(metadata.get("domain") or nested_metadata.get("domain") or ""),
            "filename": filename,
            "metadata": metadata,
        }

    async def _export_project_chunks_to_seed_jsonl(
        self,
        project_id: str,
        output_path: Path,
        seed_limit: int = 0,
    ) -> dict[str, Any]:
        if not project_id:
            raise ValueError("project_id is required")

        output_path.parent.mkdir(parents=True, exist_ok=True)

        repository = MongoChunkRepository(project_id=project_id)
        try:
            chunks = await repository.get_chunks()
        except TypeError:
            chunks = await repository.get_chunks(project_id=project_id)

        chunks = sorted(
            chunks,
            key=lambda chunk: (
                str(getattr(chunk, "document_id", "") or ""),
                int(getattr(chunk, "chunk_index", 0) or 0),
                str(getattr(chunk, "filename", "") or ""),
            ),
        )

        if seed_limit and seed_limit > 0:
            chunks = chunks[:seed_limit]

        exported_count = 0
        with output_path.open("w", encoding="utf-8") as file:
            for chunk in chunks:
                row = self._normalize_chunk_to_seed_row(chunk)
                if row is None:
                    continue
                file.write(json.dumps(row, ensure_ascii=False) + "\n")
                exported_count += 1

        if exported_count <= 0:
            raise ValueError(f"No valid Mongo chunks found for project_id={project_id}")

        logger.success(
            "Exported {} Mongo chunks for project_id={} to {}",
            exported_count,
            project_id,
            output_path,
        )

        return {
            "project_id": project_id,
            "seed_path": str(output_path),
            "exported_chunks": exported_count,
            "seed_limit": seed_limit,
        }

    def _get_base_data_dir(self, cfg: DictConfig) -> Path:
        base_data_dir = OmegaConf.select(
            cfg,
            "runtime.base_data_dir",
            default="/mnt/d/workspace/enterprise_ai/Islah/data",
        )
        return Path(str(base_data_dir)).expanduser()

    def _should_export_seed_from_mongo(self, cfg: DictConfig) -> bool:
        if not bool(OmegaConf.select(cfg, "seed.enabled", default=True)):
            return False

        seed_path = OmegaConf.select(cfg, "seed.path", default=None)
        source_type = str(OmegaConf.select(cfg, "seed.source_type", default="auto") or "auto").lower()

        if seed_path and source_type in {"jsonl", "file", "local_file"}:
            return False

        return source_type in {"auto", "mongo", "mongodb", "repo_mongo", "jsonl"}

    def _patch_config_for_project_run(
        self,
        cfg: DictConfig,
        project_id: str,
        seed_path: Path | None,
        output_dir: Path,
    ) -> None:
        OmegaConf.update(cfg, "runtime.project_id", project_id, merge=False, force_add=True)
        OmegaConf.update(cfg, "runtime.output_dir", str(output_dir), merge=False, force_add=True)

        if seed_path is not None:
            OmegaConf.update(cfg, "seed.enabled", True, merge=False, force_add=True)
            OmegaConf.update(cfg, "seed.source_type", "jsonl", merge=False, force_add=True)
            OmegaConf.update(cfg, "seed.format", "jsonl", merge=False, force_add=True)
            OmegaConf.update(cfg, "seed.path", str(seed_path), merge=False, force_add=True)
            OmegaConf.update(cfg, "seed.text_field", "text", merge=False, force_add=True)

    async def run(
        self,
        project_id: str,
        config_name: str,
        overrides: list[str] | None = None,
        seed_limit: int = 0,
    ) -> dict[str, Any]:
        if not project_id:
            raise ValueError("project_id is required")

        cfg = load_hydra_config(
            config_name=config_name,
            project_id=project_id,
            overrides=overrides or [],
        )

        logger.info(
            "Loaded Synthetic SFT config for project_id={}:\n{}",
            project_id,
            OmegaConf.to_yaml(cfg),
        )

        base_data_dir = self._get_base_data_dir(cfg)
        project_sft_dir = base_data_dir / "outputs" / project_id / "synthetic_sft"
        seed_path = project_sft_dir / "seed" / "mongo_chunks_seed.jsonl"

        run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_dir = project_sft_dir / run_id

        seed_result: dict[str, Any]
        exported_seed_path: Path | None = None

        if self._should_export_seed_from_mongo(cfg):
            exported_seed_path = seed_path
            seed_result = await self._export_project_chunks_to_seed_jsonl(
                project_id=project_id,
                output_path=seed_path,
                seed_limit=seed_limit,
            )
        else:
            seed_result = {
                "project_id": project_id,
                "seed_path": str(OmegaConf.select(cfg, "seed.path", default="")),
                "exported_chunks": 0,
                "seed_limit": seed_limit,
                "source": "configured_seed_path",
            }

        self._patch_config_for_project_run(
            cfg=cfg,
            project_id=project_id,
            seed_path=exported_seed_path,
            output_dir=output_dir,
        )

        use_case = GenerateSyntheticSFTUseCase(
            generator=NemoDataDesignerSFTGenerator(),
        )
        generation_result = await use_case.execute(cfg)

        return {
            "status": "success",
            "project_id": project_id,
            "message": "Synthetic SFT generation finished successfully",
            "seed": seed_result,
            "output_dir": str(output_dir),
            "generation_result": generation_result,
        }
