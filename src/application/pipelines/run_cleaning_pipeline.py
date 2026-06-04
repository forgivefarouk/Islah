# from loguru import logger


# class CleaningPipeline:
#     def __init__(
#         self,
#         run_cleaning_pipeline,
#         reader,
#         chunker,
#         repository,
#         ingestor,
#     ):
#         self.run_cleaning_pipeline = run_cleaning_pipeline
#         self.jsonl_reader = reader
#         self.chunker = chunker
#         self.chunk_repository = repository
#         self.chunk_ingestor = ingestor

#     async def run(self, cfg, project_id: str):
#         if not project_id:
#             raise ValueError("project_id is required")

#         logger.info("Starting cleaning pipeline for project_id={}", project_id)
#         logger.info("Input path: {}", cfg.paths.input_dir)
#         logger.info("Output path: {}", cfg.paths.output_dir)
#         logger.info("Curated JSONL path: {}", cfg.paths.curated_jsonl_dir)

#         cleaning_result = await self.run_cleaning_pipeline(cfg)

#         dataset = self.jsonl_reader.to_dataset(cfg.pipeline.output_path, project_id=project_id)

#         _, chunks = self.chunker.chunk_dataset(dataset)

#         logger.info(
#             "Generated {} chunks from cleaned dataset for project_id={}",
#             len(chunks),
#             project_id,
#         )
        

#         ingest_result = await self.chunk_ingestor.ingest(
#             chunks=chunks,
#         )

#         logger.info(
#             "Ingested chunks into database for project_id={}",
#             project_id,
#         )

#         return {
#             "status": "success",
#             "project_id": project_id,
#             "message": "Cleaning pipeline finished successfully",
#             "paths": {
#                 "input_path": str(cfg.paths.input_dir),
#                 "output_path": str(cfg.paths.output_dir),
#                 "exact_dedup_path": str(cfg.paths.exact_dedup_dir),
#                 "exact_clean_jsonl_path": str(cfg.paths.exact_clean_jsonl_dir),
#                 "curated_jsonl_path": str(cfg.paths.curated_jsonl_dir),
#             },
#             "total_chunks": len(chunks),
#             "cleaning_result": cleaning_result,
#             "ingest_result": ingest_result,
#         }

from typing import Any

from loguru import logger
from omegaconf import DictConfig, OmegaConf

from application.datamap_pipeline import run_datamap_pipeline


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
        logger.info("Input path: {}", cfg.paths.input_dir)
        logger.info("Output path: {}", cfg.paths.output_dir)
        logger.info("Curated JSONL path: {}", cfg.paths.curated_jsonl_dir)

        engine = OmegaConf.select(cfg, "pipeline.engine", default="nemo")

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
            },
            "total_chunks": len(chunks),
            "pipeline_result": pipeline_result,
            "ingest_result": ingest_result,
        }