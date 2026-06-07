from typing import Any

from loguru import logger
from omegaconf import DictConfig, OmegaConf, open_dict

from application.datamap_pipeline import run_datamap_pipeline
from application.duplodocus_pipeline import (
    is_duplodocus_enabled,
    run_duplodocus_pipeline,
)


class CleaningPipeline:
    def __init__(
        self,
        run_cleaning_pipeline,
        reader,
        chunker,
        repository,
        ingestor,
    ):
        self.run_cleaning_pipeline = run_cleaning_pipeline
        self.jsonl_reader = reader
        self.chunker = chunker
        self.chunk_repository = repository
        self.chunk_ingestor = ingestor

    def apply_dedup_input_paths(
        self,
        cfg: DictConfig,
        dedup_result: dict[str, Any],
    ) -> None:
        """
        Update cfg input paths only when Duplodocus is enabled.

        Important:
        - cfg.paths.input_dir should be a directory.
        - cfg.pipeline.input_path should usually be a glob like *.jsonl.
        """

        if not dedup_result.get("enabled"):
            logger.info("Duplodocus disabled. Keeping original input paths.")
            return

        dedup_input_dir = dedup_result["input_dir"]
        dedup_input_path = dedup_result["input_path"]

        logger.info(
            "Duplodocus enabled. Changing paths.input_dir from {} to {}",
            OmegaConf.select(cfg, "paths.input_dir"),
            dedup_input_dir,
        )

        logger.info(
            "Changing pipeline.input_path from {} to {}",
            OmegaConf.select(cfg, "pipeline.input_path", default=""),
            dedup_input_path,
        )

        with open_dict(cfg):
            cfg.paths.input_dir = dedup_input_dir

            if not cfg.get("pipeline"):
                cfg.pipeline = {}

            cfg.pipeline.input_path = dedup_input_path

            self._update_reader_stage_input_paths(
                cfg=cfg,
                input_path=dedup_input_path,
            )

    def _update_reader_stage_input_paths(
        self,
        cfg: DictConfig,
        input_path: str,
    ) -> None:
        """
        If your Nemo pipeline stages contain a JsonlReader with file_paths,
        update it too.

        This protects you if the stage already resolved its path before runtime.
        """

        stages = OmegaConf.select(cfg, "pipeline.stages", default=None)

        if not stages:
            return

        for stage in stages:
            target = str(stage.get("_target_", ""))

            if "JsonlReader" in target and "file_paths" in stage:
                logger.info(
                    "Updating JsonlReader file_paths from {} to {}",
                    stage.file_paths,
                    input_path,
                )
                stage.file_paths = input_path

    async def run_selected_engine(
        self,
        cfg: DictConfig,
        project_id: str,
    ) -> dict[str, Any]:
        engine = OmegaConf.select(cfg, "pipeline.engine", default="nemo")

        logger.info(
            "Selected cleaning engine={} for project_id={}",
            engine,
            project_id,
        )

        if engine == "nemo":
            return await self.run_cleaning_pipeline(cfg)

        if engine == "datamap":
            return await run_datamap_pipeline(cfg)

        raise ValueError(
            f"Unsupported pipeline.engine={engine}. "
            "Allowed values are: nemo, datamap"
        )

    async def run(
        self,
        cfg: DictConfig,
        project_id: str,
    ) -> dict[str, Any]:
        if not project_id:
            raise ValueError("project_id is required")

        logger.info("Starting cleaning pipeline for project_id={}", project_id)
        logger.info("Original input path: {}", cfg.paths.input_dir)
        logger.info("Output path: {}", cfg.paths.output_dir)
        logger.info("Curated JSONL path: {}", cfg.paths.curated_jsonl_dir)

        engine = OmegaConf.select(cfg, "pipeline.engine", default="nemo")

        original_input_dir = str(OmegaConf.select(cfg, "paths.input_dir", default=""))
        original_pipeline_input_path = str(
            OmegaConf.select(cfg, "pipeline.input_path", default=original_input_dir)
        )

        dedup_result = await run_duplodocus_pipeline(cfg)

        self.apply_dedup_input_paths(
            cfg=cfg,
            dedup_result=dedup_result,
        )

        logger.info("Final input dir: {}", OmegaConf.select(cfg, "paths.input_dir"))
        logger.info(
            "Final pipeline input path: {}",
            OmegaConf.select(cfg, "pipeline.input_path", default=""),
        )

        pipeline_result = await self.run_selected_engine(
            cfg=cfg,
            project_id=project_id,
        )

        output_path = OmegaConf.select(cfg, "pipeline.output_path")

        if not output_path:
            raise ValueError("Missing cfg.pipeline.output_path")

        logger.info(
            "Reading final output from {} for project_id={}",
            output_path,
            project_id,
        )

        dataset = self.jsonl_reader.to_dataset(
            output_path,
            project_id=project_id,
        )

        _, chunks = self.chunker.chunk_dataset(dataset)

        logger.info(
            "Generated {} chunks from cleaned dataset for project_id={}",
            len(chunks),
            project_id,
        )

        ingest_result = await self.chunk_ingestor.ingest(
            chunks=chunks,
        )

        logger.info(
            "Ingested chunks into database for project_id={}",
            project_id,
        )

        return {
            "status": "success",
            "project_id": project_id,
            "engine": engine,
            "deduplication": {
                "enabled": is_duplodocus_enabled(cfg),
                "engine": "duplodocus" if is_duplodocus_enabled(cfg) else None,
                "mode": dedup_result.get("mode"),
                "original_input_dir": original_input_dir,
                "original_pipeline_input_path": original_pipeline_input_path,
                "final_input_dir": str(OmegaConf.select(cfg, "paths.input_dir")),
                "final_pipeline_input_path": str(
                    OmegaConf.select(cfg, "pipeline.input_path", default="")
                ),
                "duplodocus_output_dir": dedup_result.get("output_dir"),
                "duplodocus_storage_dir": dedup_result.get("storage_dir"),
            },
            "message": "Cleaning pipeline finished successfully",
            "paths": {
                "input_path": str(cfg.paths.input_dir),
                "output_path": str(cfg.paths.output_dir),
                "final_output_path": str(output_path),
                "exact_dedup_path": str(cfg.paths.exact_dedup_dir),
                "exact_clean_jsonl_path": str(cfg.paths.exact_clean_jsonl_dir),
                "curated_jsonl_path": str(cfg.paths.curated_jsonl_dir),
                "datamap_work_path": str(
                    OmegaConf.select(cfg, "paths.datamap_work_dir", default="")
                ),
                "duplodocus_output_path": str(
                    OmegaConf.select(cfg, "duplodocus.output_dir", default="")
                ),
                "duplodocus_storage_path": str(
                    OmegaConf.select(cfg, "duplodocus.storage_dir", default="")
                ),
            },
            "total_chunks": len(chunks),
            "pipeline_result": pipeline_result,
            "ingest_result": ingest_result,
        }