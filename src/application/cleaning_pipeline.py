# import asyncio
# from typing import Any

# import hydra
# from hydra.utils import instantiate
# from omegaconf import DictConfig
# from loguru import logger

# from nemo_curator.pipeline import Pipeline
# from nemo_curator.backends.experimental.ray_data.executor import RayDataExecutor


# class CleaningPipeline:
#     def __init__(self, cfg: DictConfig) -> None:
#         self.cfg = cfg
#         self.pipeline = Pipeline(name=cfg.pipeline.name)

#     def build_pipeline(self) -> Pipeline:
#         logger.info("Building cleaning pipeline: {}", self.cfg.pipeline.name)

#         for stage_cfg in self.cfg.stages:
#             stage = instantiate(stage_cfg)
#             self.pipeline.add_stage(stage)

#             logger.info(
#                 "Added pipeline stage: {}",
#                 stage.__class__.__name__,
#             )

#         return self.pipeline

#     def create_executor(self) -> RayDataExecutor:
#         return RayDataExecutor()

#     async def run(self) -> Any:
#         self.build_pipeline()
#         executor = self.create_executor()

#         logger.info("Starting cleaning pipeline")

#         result = await asyncio.to_thread(
#             self.pipeline.run,
#             executor=executor,
#         )

#         logger.info("Finished cleaning pipeline")

#         return result


# async def run_cleaning_pipeline(cfg: DictConfig) -> Any:
#     cleaning_pipeline = CleaningPipeline(cfg)
#     return await cleaning_pipeline.run()


# @hydra.main(
#     version_base=None,
#     config_path="configs",
#     config_name="pipeline",
# )
# def main(cfg: DictConfig) -> None:
#     asyncio.run(run_cleaning_pipeline(cfg))


# src/application/cleaning_pipeline.py

import asyncio
from typing import Any

from hydra.utils import instantiate
from omegaconf import DictConfig
from loguru import logger

from nemo_curator.pipeline import Pipeline


class CleaningPipeline:
    def __init__(self, cfg: DictConfig) -> None:
        self.cfg = cfg
        self.pipeline = Pipeline(name=cfg.pipeline.name)

    def build_pipeline(self) -> Pipeline:
        logger.info("Building cleaning pipeline: {}", self.cfg.pipeline.name)

        for stage_cfg in self.cfg.stages:
            stage = instantiate(stage_cfg)
            self.pipeline.add_stage(stage)

            logger.info(
                "Added pipeline stage: {}",
                stage.__class__.__name__,
            )

        return self.pipeline


    async def run(self) -> Any:
        self.build_pipeline()

        logger.info("Starting cleaning pipeline")

        result = await asyncio.to_thread(
            self.pipeline.run,
        )

        logger.info("Finished cleaning pipeline")

        return result


async def run_cleaning_pipeline(cfg: DictConfig) -> Any:
    cleaning_pipeline = CleaningPipeline(cfg)
    return await cleaning_pipeline.run()