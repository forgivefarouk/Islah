import asyncio
import glob
import os
import shutil
import time
from pathlib import Path
from typing import Any

import ray
from hydra.utils import instantiate
from loguru import logger
from omegaconf import DictConfig, OmegaConf

from nemo_curator.backends.xenna import XennaExecutor
from nemo_curator.pipeline import Pipeline


class DedupCleaningPipeline:
    """
    Pipeline flow:

    1. Connect to existing Ray cluster.
    2. Clear old output directories.
    3. Optionally run exact deduplication identification.
    4. Optionally run duplicate removal only if duplicate IDs exist.
    5. If exact deduplication is disabled, copy original input files.
    6. If exact_clean_jsonl is empty, copy original input files there.
    7. Split exact_clean_jsonl/*.jsonl into exact_clean_jsonl_sharded/*.jsonl.
    8. Patch cleaning pipeline config to read from exact_clean_jsonl_sharded/*.jsonl.
    9. Run cleaning pipeline with Xenna batch mode.
    """

    _job_lock = asyncio.Lock()

    def __init__(self, cfg: DictConfig) -> None:
        self.cfg = cfg

    # ------------------------------------------------------------------
    # Ray helpers
    # ------------------------------------------------------------------

    def connect_to_ray(self) -> None:
        if ray.is_initialized():
            logger.info("Ray already initialized")
            logger.info("Ray cluster resources: {}", ray.cluster_resources())
            logger.info("Ray available resources: {}", ray.available_resources())
            return

        ray_address = os.getenv("RAY_ADDRESS")

        if not ray_address:
            raise RuntimeError(
                "RAY_ADDRESS is not set. "
                "Example: export RAY_ADDRESS=$(hostname -I | awk '{print $1}'):6379"
            )

        logger.info("Connecting to Ray at {}", ray_address)

        ray.init(
            address=ray_address,
            ignore_reinit_error=True,
            log_to_driver=True,
        )

        logger.success("Connected to Ray")
        logger.info("Ray cluster resources: {}", ray.cluster_resources())
        logger.info("Ray available resources: {}", ray.available_resources())

    def validate_ray_cluster(self) -> None:
        if not ray.is_initialized():
            self.connect_to_ray()

        nodes = ray.nodes()
        alive_nodes = [node for node in nodes if node.get("Alive") or node.get("alive")]

        logger.info("Ray nodes: {}", nodes)

        if not alive_nodes:
            raise RuntimeError("No alive Ray nodes found")

        cluster_resources = ray.cluster_resources()
        total_cpus = cluster_resources.get("CPU", 0)
        total_gpus = cluster_resources.get("GPU", 0)

        if total_cpus <= 0:
            raise RuntimeError(
                f"Ray cluster has no CPU resources. "
                f"cluster_resources={cluster_resources}"
            )

        logger.success(
            "Ray validation passed. alive_nodes={}, total_cpus={}, total_gpus={}",
            len(alive_nodes),
            total_cpus,
            total_gpus,
        )

    def ensure_ray_ready(self) -> None:
        """
        Some NeMo/Ray executors may call ray.shutdown() internally.
        This reconnects when needed.
        """

        if not ray.is_initialized():
            logger.warning("Ray was not initialized. Reconnecting...")
            self.connect_to_ray()

        self.validate_ray_cluster()

    # ------------------------------------------------------------------
    # Path helpers
    # ------------------------------------------------------------------

    def get_exact_clean_sharded_dir(self) -> Path:
        """
        Supports both cases:

        Case 1: YAML has:
            paths.exact_clean_jsonl_sharded_dir

        Case 2: YAML does not have it:
            default to ${paths.output_dir}/exact_clean_jsonl_sharded
        """

        sharded_dir = self.cfg.paths.get("exact_clean_jsonl_sharded_dir", None)

        if sharded_dir:
            return Path(str(sharded_dir))

        default_dir = Path(str(self.cfg.paths.output_dir)) / "exact_clean_jsonl_sharded"

        OmegaConf.update(
            self.cfg,
            "paths.exact_clean_jsonl_sharded_dir",
            str(default_dir),
            force_add=True,
        )

        logger.warning(
            "paths.exact_clean_jsonl_sharded_dir was not found in config. "
            "Using default: {}",
            default_dir,
        )

        return default_dir

    def get_final_output_dir(self) -> Path:
        """
        Common final output path.

        Prefer:
            pipeline.output_path

        Fallback:
            paths.curated_jsonl_dir
        """

        output_path = OmegaConf.select(
            self.cfg,
            "pipeline.output_path",
            default=self.cfg.paths.curated_jsonl_dir,
        )

        return Path(str(output_path))

    def clear_output_dir(self, path: str | Path) -> None:
        path = Path(str(path))

        if path.exists():
            logger.warning("Clearing old output directory: {}", path)
            shutil.rmtree(path)

        path.mkdir(parents=True, exist_ok=True)

    def _get_files_by_extensions(
        self,
        path: str | Path,
        extensions: set[str],
        recursive: bool = False,
        only_non_empty: bool = True,
    ) -> list[Path]:
        """
        Supports:
        - directory path
        - file path
        - glob path like /path/*.jsonl
        """

        path_str = str(path)
        path_obj = Path(path_str)

        files: list[Path] = []

        if "*" in path_str:
            files = [Path(p) for p in glob.glob(path_str, recursive=recursive)]

        elif path_obj.is_file():
            files = [path_obj]

        elif path_obj.is_dir():
            collected: list[Path] = []

            for ext in extensions:
                if recursive:
                    collected.extend(path_obj.rglob(f"*{ext}"))
                else:
                    collected.extend(path_obj.glob(f"*{ext}"))

            files = collected

        else:
            return []

        result: list[Path] = []

        for file in files:
            if not file.is_file():
                continue

            if file.suffix not in extensions:
                continue

            if only_non_empty and file.stat().st_size <= 0:
                continue

            result.append(file)

        return sorted(result)

    def _get_jsonl_files(
        self,
        path: str | Path,
        recursive: bool = False,
        only_non_empty: bool = True,
    ) -> list[Path]:
        return self._get_files_by_extensions(
            path=path,
            extensions={".jsonl"},
            recursive=recursive,
            only_non_empty=only_non_empty,
        )

    def _get_dedup_id_files(self) -> list[Path]:
        """
        Your config:

            ids_to_remove_path:
                ${paths.exact_dedup_dir}/ExactDuplicateIds

        Depending on NeMo version, IDs may be written as parquet/json/jsonl.
        """

        ids_path = self.cfg.dedup.remove_exact_workflow.ids_to_remove_path

        return self._get_files_by_extensions(
            path=ids_path,
            extensions={".jsonl", ".json", ".parquet"},
            recursive=True,
            only_non_empty=True,
        )

    def duplicate_ids_exist(self) -> bool:
        id_files = self._get_dedup_id_files()

        if not id_files:
            logger.warning(
                "No duplicate ID files found under {}. "
                "This probably means there are no duplicates.",
                self.cfg.dedup.remove_exact_workflow.ids_to_remove_path,
            )
            return False

        logger.info(
            "Found {} duplicate ID file(s): {}",
            len(id_files),
            [str(file) for file in id_files],
        )

        return True

    # ------------------------------------------------------------------
    # Fallback if exact_clean_jsonl is empty
    # ------------------------------------------------------------------

    def copy_original_input_to_exact_clean_output(self) -> list[Path]:
        """
        Copy original input JSONL files into exact_clean_jsonl.

        Used when:
        - exact deduplication is disabled
        - or dedup found no duplicates
        - or duplicate removal produced no output
        """

        input_dir = Path(str(self.cfg.paths.input_dir))
        exact_clean_dir = Path(str(self.cfg.paths.exact_clean_jsonl_dir))

        exact_clean_dir.mkdir(parents=True, exist_ok=True)

        input_files = self._get_jsonl_files(
            path=input_dir,
            recursive=True,
            only_non_empty=True,
        )

        if not input_files:
            raise FileNotFoundError(
                f"No input JSONL files found in {input_dir}. "
                f"Cannot prepare exact_clean_jsonl."
            )

        copied_files: list[Path] = []

        for index, source_file in enumerate(input_files):
            destination_file = exact_clean_dir / source_file.name

            if destination_file.exists():
                destination_file = exact_clean_dir / f"part_{index:05d}_{source_file.name}"

            shutil.copy2(source_file, destination_file)
            copied_files.append(destination_file)

            logger.info(
                "Copied input file to exact_clean_jsonl: {} -> {}",
                source_file,
                destination_file,
            )

        logger.success(
            "Prepared exact_clean_jsonl with {} file(s)",
            len(copied_files),
        )

        return copied_files

    def ensure_exact_clean_output_exists(self) -> list[Path]:
        """
        Makes sure this path has JSONL files:

            ${paths.exact_clean_jsonl_dir}/*.jsonl
        """

        exact_clean_dir = Path(str(self.cfg.paths.exact_clean_jsonl_dir))
        exact_clean_dir.mkdir(parents=True, exist_ok=True)

        clean_files = self._get_jsonl_files(
            path=exact_clean_dir,
            recursive=False,
            only_non_empty=True,
        )

        if clean_files:
            logger.info(
                "exact_clean_jsonl already contains {} JSONL file(s)",
                len(clean_files),
            )
            return clean_files

        logger.warning(
            "exact_clean_jsonl is empty: {}. "
            "Using original input JSONL files as fallback.",
            exact_clean_dir,
        )

        return self.copy_original_input_to_exact_clean_output()

    # ------------------------------------------------------------------
    # Split exact_clean_jsonl into shards
    # ------------------------------------------------------------------

    def split_jsonl_files_for_cleaning(
        self,
        lines_per_file: int = 1000,
    ) -> list[Path]:
        """
        Split:

            ${paths.exact_clean_jsonl_dir}/*.jsonl

        into:

            ${paths.exact_clean_jsonl_sharded_dir}/part_00000.jsonl
            ${paths.exact_clean_jsonl_sharded_dir}/part_00001.jsonl
            ...
        """

        source_dir = Path(str(self.cfg.paths.exact_clean_jsonl_dir))
        sharded_dir = self.get_exact_clean_sharded_dir()

        if sharded_dir.exists():
            logger.warning("Clearing old sharded directory: {}", sharded_dir)
            shutil.rmtree(sharded_dir)

        sharded_dir.mkdir(parents=True, exist_ok=True)

        source_files = self._get_jsonl_files(
            path=source_dir,
            recursive=False,
            only_non_empty=True,
        )

        if not source_files:
            raise FileNotFoundError(
                f"No JSONL files found in {source_dir}. "
                f"Cannot create cleaning shards."
            )

        created_files: list[Path] = []
        current_out = None
        current_line_count = 0
        shard_index = 0

        try:
            for source_file in source_files:
                logger.info("Splitting source JSONL file: {}", source_file)

                with source_file.open("r", encoding="utf-8") as src:
                    for line in src:
                        if not line.strip():
                            continue

                        if current_out is None or current_line_count >= lines_per_file:
                            if current_out is not None:
                                current_out.close()

                            shard_path = sharded_dir / f"part_{shard_index:05d}.jsonl"
                            current_out = shard_path.open("w", encoding="utf-8")
                            created_files.append(shard_path)

                            logger.info("Created shard: {}", shard_path)

                            shard_index += 1
                            current_line_count = 0

                        current_out.write(line)
                        current_line_count += 1

        finally:
            if current_out is not None:
                current_out.close()

        if not created_files:
            raise RuntimeError(
                f"Splitting finished but no shard files were created from {source_dir}"
            )

        logger.success(
            "Created {} cleaning shard file(s) in {} using {} lines per file",
            len(created_files),
            sharded_dir,
            lines_per_file,
        )

        return created_files

    def patch_cleaning_pipeline_to_use_shards(self) -> str:
        """
        Force the cleaning pipeline to read from:

            exact_clean_jsonl_sharded/*.jsonl
        """

        sharded_dir = self.get_exact_clean_sharded_dir()
        sharded_glob = str(sharded_dir / "*.jsonl")

        OmegaConf.update(
            self.cfg,
            "pipeline.input_path",
            sharded_glob,
            merge=False,
        )

        for stage_cfg in self.cfg.pipeline.stages:
            target = str(stage_cfg.get("_target_", ""))

            if target.endswith("JsonlReader") or "JsonlReader" in target:
                OmegaConf.update(
                    stage_cfg,
                    "file_paths",
                    sharded_glob,
                    merge=False,
                    force_add=True,
                )

                logger.info(
                    "Patched JsonlReader file_paths to sharded input: {}",
                    sharded_glob,
                )

        logger.info("Patched pipeline.input_path to: {}", sharded_glob)

        return sharded_glob

    # ------------------------------------------------------------------
    # Dedup steps
    # ------------------------------------------------------------------

    async def run_exact_deduplication(self) -> Any:
        logger.info("Step 1: Running exact duplicate identification")

        self.ensure_ray_ready()

        exact_workflow = instantiate(self.cfg.dedup.exact_workflow)

        result = exact_workflow.run()

        logger.success("Exact duplicate identification finished")

        return result

    async def run_exact_duplicate_removal(self) -> Any:
        """
        Runs duplicate removal only if duplicate IDs exist.

        If no duplicate IDs exist, we skip removal and later copy original
        input JSONL files into exact_clean_jsonl.
        """

        logger.info("Step 2: Checking duplicate IDs before removal")

        if not self.duplicate_ids_exist():
            logger.warning(
                "Skipping duplicate removal because no duplicate IDs were found."
            )

            return {
                "skipped": True,
                "reason": "no_duplicate_ids_found",
                "output_path": str(self.cfg.paths.exact_clean_jsonl_dir),
            }

        logger.info("Step 2: Removing exact duplicate rows")

        self.ensure_ray_ready()

        remove_exact_workflow = instantiate(
            self.cfg.dedup.remove_exact_workflow,
        )

        result = remove_exact_workflow.run()

        logger.success("Exact duplicate removal finished")

        return result

    # ------------------------------------------------------------------
    # Cleaning pipeline
    # ------------------------------------------------------------------

    def build_cleaning_pipeline(self) -> Pipeline:
        logger.info("Step 3: Building cleaning pipeline: {}", self.cfg.pipeline.name)

        pipeline = Pipeline(name=self.cfg.pipeline.name)

        for stage_cfg in self.cfg.pipeline.stages:
            stage = instantiate(stage_cfg)
            pipeline.add_stage(stage)

            logger.info(
                "Added pipeline stage: {}",
                stage.__class__.__name__,
            )

        return pipeline

    async def run_cleaning_pipeline(self) -> Any:
        logger.info("Step 3: Running cleaning pipeline")

        self.ensure_ray_ready()

        sharded_input_glob = self.patch_cleaning_pipeline_to_use_shards()

        sharded_files = self._get_jsonl_files(
            path=sharded_input_glob,
            recursive=False,
            only_non_empty=True,
        )

        if not sharded_files:
            raise FileNotFoundError(
                f"No sharded JSONL files found for cleaning: {sharded_input_glob}"
            )

        logger.info(
            "Cleaning pipeline input ready. File count: {}. Files: {}",
            len(sharded_files),
            [str(file) for file in sharded_files],
        )

        pipeline = self.build_cleaning_pipeline()

        executor = XennaExecutor(
            config={
                "execution_mode": "batch",
                "cpu_allocation_percentage": 0.85,
                "max_workers_per_stage": 4,
                "logging_interval": 10,
                "ignore_failures": False,
            }
        )

        result = pipeline.run(executor=executor)

        logger.success("Cleaning pipeline finished")

        return result

    # ------------------------------------------------------------------
    # Main runner
    # ------------------------------------------------------------------

    async def run(self) -> dict[str, Any]:
        async with self._job_lock:
            self.connect_to_ray()
            self.validate_ray_cluster()

            total_start = time.perf_counter()

            logger.info("Loaded Hydra config:\n{}", OmegaConf.to_yaml(self.cfg))

            run_exact_deduplication = bool(
                self.cfg.get("run_exact_deduplication", True)
            )

            exact_clean_sharded_dir = self.get_exact_clean_sharded_dir()
            final_output_dir = self.get_final_output_dir()

            # Clear old outputs from previous runs.
            # If exact deduplication is disabled, do not clear exact_dedup_dir.
            if run_exact_deduplication:
                self.clear_output_dir(self.cfg.paths.exact_dedup_dir)

            self.clear_output_dir(self.cfg.paths.exact_clean_jsonl_dir)
            self.clear_output_dir(exact_clean_sharded_dir)
            self.clear_output_dir(final_output_dir)

            exact_result = None
            removal_result = None
            exact_time = 0.0
            removal_time = 0.0

            if run_exact_deduplication:
                # Step 1: exact duplicate identification
                exact_start = time.perf_counter()
                exact_result = await self.run_exact_deduplication()
                exact_time = time.perf_counter() - exact_start

                # Step 2: duplicate removal, or skip if no duplicate IDs
                removal_start = time.perf_counter()
                removal_result = await self.run_exact_duplicate_removal()
                removal_time = time.perf_counter() - removal_start

                # Step 2.5: guarantee exact_clean_jsonl has JSONL files
                clean_input_files = self.ensure_exact_clean_output_exists()

            else:
                logger.info(
                    "Exact deduplication skipped because "
                    "run_exact_deduplication=false"
                )

                exact_result = {
                    "skipped": True,
                    "reason": "run_exact_deduplication=false",
                }

                removal_result = {
                    "skipped": True,
                    "reason": "run_exact_deduplication=false",
                }

                # If dedup is disabled, original input becomes the cleaning input.
                clean_input_files = self.copy_original_input_to_exact_clean_output()

            logger.info(
                "Final cleaning input ready with {} JSONL file(s)",
                len(clean_input_files),
            )

            # Step 2.6: split exact_clean_jsonl into shard files
            shard_lines_per_file = int(
                self.cfg.pipeline.get("shard_lines_per_file", 1000)
            )

            sharded_clean_input_files = self.split_jsonl_files_for_cleaning(
                lines_per_file=shard_lines_per_file,
            )

            logger.info(
                "Sharded cleaning input ready with {} JSONL file(s)",
                len(sharded_clean_input_files),
            )

            # Step 3: always run NeMo cleaning pipeline
            cleaning_start = time.perf_counter()
            cleaning_result = await self.run_cleaning_pipeline()
            cleaning_time = time.perf_counter() - cleaning_start

            total_time = time.perf_counter() - total_start

            logger.success(
                "NeMo dedup/cleaning pipeline finished in {:.2f} seconds",
                total_time,
            )

            return {
                "status": "success",
                "engine": "nemo",
                "run_exact_deduplication": run_exact_deduplication,
                "exact_result": str(exact_result),
                "removal_result": str(removal_result),
                "cleaning_result": str(cleaning_result),
                "exact_time_seconds": round(exact_time, 2),
                "removal_time_seconds": round(removal_time, 2),
                "cleaning_time_seconds": round(cleaning_time, 2),
                "total_time_seconds": round(total_time, 2),
                "dedup_output_path": str(self.cfg.paths.exact_dedup_dir),
                "exact_clean_jsonl_path": str(self.cfg.paths.exact_clean_jsonl_dir),
                "exact_clean_jsonl_sharded_path": str(exact_clean_sharded_dir),
                "final_output_path": str(final_output_dir),
                "clean_input_files_count": len(clean_input_files),
                "clean_input_files": [str(file) for file in clean_input_files],
                "sharded_clean_input_files_count": len(sharded_clean_input_files),
                "sharded_clean_input_files": [
                    str(file) for file in sharded_clean_input_files
                ],
                "shard_lines_per_file": shard_lines_per_file,
            }


async def run_cleaning_pipeline(cfg: DictConfig) -> dict[str, Any]:
    pipeline = DedupCleaningPipeline(cfg)
    return await pipeline.run()