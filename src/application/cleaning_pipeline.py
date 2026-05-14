import asyncio
import time
from typing import Any

from hydra.utils import instantiate
from loguru import logger
from omegaconf import DictConfig, OmegaConf

from nemo_curator.pipeline import Pipeline


class DedupCleaningPipeline:
    def __init__(self, cfg: DictConfig) -> None:
        self.cfg = cfg
        self.pipeline = Pipeline(name=cfg.pipeline.name)

    async def run_exact_deduplication(self) -> Any:
        logger.info("Step 1: Running exact duplicate identification")

        exact_workflow = instantiate(self.cfg.dedup.exact_workflow)

        result = await asyncio.to_thread(
            exact_workflow.run,
        )

        logger.success("Exact duplicate identification finished")

        return result

    async def run_exact_duplicate_removal(self) -> Any:
        logger.info("Step 2: Removing exact duplicate rows")

        remove_exact_workflow = instantiate(
            self.cfg.dedup.remove_exact_workflow,
        )

        result = await asyncio.to_thread(
            remove_exact_workflow.run,
        )

        logger.success("Exact duplicate removal finished")

        return result

    def build_cleaning_pipeline(self) -> Pipeline:
        logger.info("Step 3: Building cleaning pipeline: {}", self.cfg.pipeline.name)

        for stage_cfg in self.cfg.pipeline.stages:
            stage = instantiate(stage_cfg)
            self.pipeline.add_stage(stage)

            logger.info(
                "Added pipeline stage: {}",
                stage.__class__.__name__,
            )

        return self.pipeline

    async def run_cleaning_pipeline(self) -> Any:
        self.build_cleaning_pipeline()

        logger.info("Running cleaning pipeline")

        result = await asyncio.to_thread(
            self.pipeline.run,
        )

        logger.success("Cleaning pipeline finished")

        return result

    async def run(self) -> dict[str, Any]:
        total_start = time.perf_counter()

        logger.info("Loaded Hydra config:\n{}", OmegaConf.to_yaml(self.cfg))

        exact_start = time.perf_counter()
        exact_result = await self.run_exact_deduplication()
        exact_time = time.perf_counter() - exact_start

        removal_start = time.perf_counter()
        removal_result = await self.run_exact_duplicate_removal()
        removal_time = time.perf_counter() - removal_start

        cleaning_start = time.perf_counter()
        cleaning_result = await self.run_cleaning_pipeline()
        cleaning_time = time.perf_counter() - cleaning_start

        total_time = time.perf_counter() - total_start

        logger.success(
            "Dedup + cleaning pipeline finished in {:.2f} seconds",
            total_time,
        )

        return {
            "exact_result": str(exact_result),
            "removal_result": str(removal_result),
            "cleaning_result": str(cleaning_result),
            "exact_time_seconds": round(exact_time, 2),
            "removal_time_seconds": round(removal_time, 2),
            "cleaning_time_seconds": round(cleaning_time, 2),
            "total_time_seconds": round(total_time, 2),
            "dedup_output_path": str(self.cfg.dedup.remove_exact_workflow.output_path),
            "final_output_path": str(self.cfg.pipeline.output_path),
        }


async def run_cleaning_pipeline(cfg: DictConfig) -> dict[str, Any]:
    pipeline = DedupCleaningPipeline(cfg)
    return await pipeline.run()