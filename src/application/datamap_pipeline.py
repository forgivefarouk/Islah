# import asyncio
# import shutil
# import time
# from pathlib import Path
# from typing import Any

# from loguru import logger
# from omegaconf import DictConfig, OmegaConf


# class DataMapPipelineError(RuntimeError):
#     pass


# class DataMapPipeline:
#     """
#     Runs DataMap as an external CLI command.

#     It uses the inline config from:
#         cfg.datamap.config

#     Then writes it to:
#         cfg.datamap.config_path

#     Then runs:
#         datamap-rs map --input-dir ... --output-dir ... --config ...

#     DataMap writes accepted records into:
#         cfg.datamap.final_dir

#     Then we copy cfg.datamap.final_dir to:
#         cfg.pipeline.output_path

#     So the next steps read the same final output path for both NeMo and DataMap.
#     """

#     def __init__(self, cfg: DictConfig) -> None:
#         self.cfg = cfg

#     def _path(self, value: Any) -> Path:
#         return Path(str(value))

#     def _clear_dir(self, path: Path) -> None:
#         if path.exists():
#             logger.warning("Clearing old directory: {}", path)
#             shutil.rmtree(path)

#         path.mkdir(parents=True, exist_ok=True)

#     def _save_generated_config(self) -> Path:
#         config_path = self._path(self.cfg.datamap.config_path)
#         config_path.parent.mkdir(parents=True, exist_ok=True)

#         if not OmegaConf.select(self.cfg, "datamap.config"):
#             raise ValueError("Missing cfg.datamap.config in YAML")

#         # Resolve interpolations like ${pipeline.text_field}
#         resolved_config = OmegaConf.to_container(
#             self.cfg.datamap.config,
#             resolve=True,
#         )

#         OmegaConf.save(
#             config=OmegaConf.create(resolved_config),
#             f=str(config_path),
#         )

#         logger.info("Generated DataMap config file: {}", config_path)

#         return config_path

#     def _build_command(self, config_path: Path) -> list[str]:
#         binary_path = str(self.cfg.datamap.binary_path)

#         command = [
#             binary_path,
#             "map",
#             "--input-dir",
#             str(self.cfg.datamap.input_dir),
#             "--output-dir",
#             str(self.cfg.datamap.output_dir),
#             "--config",
#             str(config_path),
#         ]

#         return command

#     def _validate_before_run(self) -> None:
#         binary_path = self._path(self.cfg.datamap.binary_path)
#         input_dir = self._path(self.cfg.datamap.input_dir)

#         if not binary_path.exists():
#             raise FileNotFoundError(
#                 f"DataMap binary not found: {binary_path}. "
#                 "Check datamap.binary_path in YAML. "
#                 "Your binary may be named datamap instead of datamap-rs."
#             )

#         if not input_dir.exists():
#             raise FileNotFoundError(f"DataMap input directory not found: {input_dir}")

#         jsonl_files = list(input_dir.rglob("*.jsonl"))
#         if not jsonl_files:
#             raise FileNotFoundError(
#                 f"No JSONL files found in DataMap input directory: {input_dir}"
#             )

#         logger.info(
#             "DataMap input ready. input_dir={}, jsonl_files_count={}",
#             input_dir,
#             len(jsonl_files),
#         )

#     async def run(self) -> dict[str, Any]:
#         start = time.perf_counter()

#         logger.info("Running DataMap pipeline")

#         self._validate_before_run()

#         work_output_dir = self._path(self.cfg.datamap.output_dir)
#         final_dir = self._path(self.cfg.datamap.final_dir)
#         normalized_output_dir = self._path(self.cfg.datamap.normalized_output_dir)

#         overwrite = bool(self.cfg.datamap.get("overwrite", True))

#         if overwrite:
#             self._clear_dir(work_output_dir)

#             if normalized_output_dir.exists():
#                 logger.warning(
#                     "Clearing old normalized DataMap output: {}",
#                     normalized_output_dir,
#                 )
#                 shutil.rmtree(normalized_output_dir)

#         else:
#             work_output_dir.mkdir(parents=True, exist_ok=True)

#         normalized_output_dir.parent.mkdir(parents=True, exist_ok=True)

#         config_path = self._save_generated_config()
#         command = self._build_command(config_path)

#         logger.info("Running DataMap command: {}", " ".join(command))

#         process = await asyncio.create_subprocess_exec(
#             *command,
#             stdout=asyncio.subprocess.PIPE,
#             stderr=asyncio.subprocess.PIPE,
#         )

#         stdout, stderr = await process.communicate()

#         stdout_text = stdout.decode("utf-8", errors="replace")
#         stderr_text = stderr.decode("utf-8", errors="replace")

#         if process.returncode != 0:
#             raise DataMapPipelineError(
#                 "DataMap command failed\n"
#                 f"Command: {' '.join(command)}\n"
#                 f"STDOUT:\n{stdout_text}\n"
#                 f"STDERR:\n{stderr_text}"
#             )

#         if not final_dir.exists():
#             raise FileNotFoundError(
#                 f"DataMap finished but final_dir was not found: {final_dir}. "
#                 "Expected DataMap accepted output under output_dir/step_final."
#             )

#         final_jsonl_files = list(final_dir.rglob("*.jsonl"))
#         if not final_jsonl_files:
#             raise FileNotFoundError(
#                 f"DataMap final_dir exists but contains no JSONL files: {final_dir}"
#             )

#         shutil.copytree(final_dir, normalized_output_dir)

#         elapsed = round(time.perf_counter() - start, 2)

#         logger.success("DataMap pipeline finished in {} seconds", elapsed)

#         return {
#             "status": "success",
#             "engine": "datamap",
#             "command": command,
#             "input_dir": str(self.cfg.datamap.input_dir),
#             "work_output_dir": str(work_output_dir),
#             "datamap_final_dir": str(final_dir),
#             "final_output_path": str(normalized_output_dir),
#             "generated_config_path": str(config_path),
#             "final_jsonl_files_count": len(final_jsonl_files),
#             "time_seconds": elapsed,
#             "stdout": stdout_text,
#             "stderr": stderr_text,
#         }


# async def run_datamap_pipeline(cfg: DictConfig) -> dict[str, Any]:
#     pipeline = DataMapPipeline(cfg)
#     return await pipeline.run()

import asyncio
import shutil
import time
from pathlib import Path
from typing import Any

from loguru import logger
from omegaconf import DictConfig, OmegaConf


class DataMapPipelineError(RuntimeError):
    pass


class DataMapPipeline:
    """
    Runs DataMap through FastAPI.

    Flow:
    1. Read inline config from cfg.datamap.config.
    2. Generate DataMap YAML file at cfg.datamap.config_path.
    3. Run:
        datamap-rs map --input-dir ... --output-dir ... --config ...
    4. Copy:
        cfg.datamap.final_dir
       to:
        cfg.pipeline.output_path

    This makes DataMap output compatible with the same next steps:
        curated_jsonl -> chunking -> MongoDB
    """

    def __init__(self, cfg: DictConfig) -> None:
        self.cfg = cfg

    def _path(self, value: Any) -> Path:
        return Path(str(value))

    def _clear_dir(self, path: Path) -> None:
        if path.exists():
            logger.warning("Clearing old directory: {}", path)
            shutil.rmtree(path)

        path.mkdir(parents=True, exist_ok=True)

    def _resolve_binary_path(self) -> Path:
        """
        Uses datamap.binary_path from YAML.

        If YAML points to datamap-rs but the real binary is datamap,
        this tries the sibling fallback automatically.
        """

        binary_path = self._path(self.cfg.datamap.binary_path)

        if binary_path.exists():
            return binary_path

        fallback_binary = binary_path.with_name("datamap")

        if fallback_binary.exists():
            logger.warning(
                "Configured DataMap binary was not found: {}. "
                "Using fallback binary: {}",
                binary_path,
                fallback_binary,
            )
            return fallback_binary

        raise FileNotFoundError(
            f"DataMap binary not found: {binary_path}. "
            f"Fallback also not found: {fallback_binary}. "
            "Check datamap.binary_path in dedup_then_pipeline.yaml."
        )

    def _validate_input_dir(self) -> None:
        input_dir = self._path(self.cfg.datamap.input_dir)

        if not input_dir.exists():
            raise FileNotFoundError(f"DataMap input directory not found: {input_dir}")

        jsonl_files = list(input_dir.rglob("*.jsonl"))

        if not jsonl_files:
            raise FileNotFoundError(
                f"No JSONL files found in DataMap input directory: {input_dir}"
            )

        logger.info(
            "DataMap input ready. input_dir={}, jsonl_files_count={}",
            input_dir,
            len(jsonl_files),
        )

    def _save_generated_config(self) -> Path:
        """
        Writes cfg.datamap.config into cfg.datamap.config_path.

        This means you do not need a separate manual file like:
            configs/datamap/filter_and_hash.yaml
        """

        config_path = self._path(self.cfg.datamap.config_path)
        config_path.parent.mkdir(parents=True, exist_ok=True)

        datamap_config = OmegaConf.select(self.cfg, "datamap.config")

        if not datamap_config:
            raise ValueError("Missing cfg.datamap.config in dedup_then_pipeline.yaml")

        resolved_config = OmegaConf.to_container(
            self.cfg.datamap.config,
            resolve=True,
        )

        OmegaConf.save(
            config=OmegaConf.create(resolved_config),
            f=str(config_path),
        )

        logger.info("Generated DataMap config file: {}", config_path)

        return config_path

    def _build_command(
        self,
        binary_path: Path,
        config_path: Path,
    ) -> list[str]:
        return [
            str(binary_path),
            "map",
            "--input-dir",
            str(self.cfg.datamap.input_dir),
            "--output-dir",
            str(self.cfg.datamap.output_dir),
            "--config",
            str(config_path),
        ]

    async def run(self) -> dict[str, Any]:
        start = time.perf_counter()

        logger.info("Running DataMap pipeline")

        binary_path = self._resolve_binary_path()
        self._validate_input_dir()

        work_output_dir = self._path(self.cfg.datamap.output_dir)
        datamap_final_dir = self._path(self.cfg.datamap.final_dir)
        normalized_output_dir = self._path(self.cfg.datamap.normalized_output_dir)

        overwrite = bool(self.cfg.datamap.get("overwrite", True))

        if overwrite:
            self._clear_dir(work_output_dir)

            if normalized_output_dir.exists():
                logger.warning(
                    "Clearing old final output directory: {}",
                    normalized_output_dir,
                )
                shutil.rmtree(normalized_output_dir)

        else:
            work_output_dir.mkdir(parents=True, exist_ok=True)

        normalized_output_dir.parent.mkdir(parents=True, exist_ok=True)

        config_path = self._save_generated_config()

        command = self._build_command(
            binary_path=binary_path,
            config_path=config_path,
        )

        logger.info("Running DataMap command: {}", " ".join(command))

        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        stdout, stderr = await process.communicate()

        stdout_text = stdout.decode("utf-8", errors="replace")
        stderr_text = stderr.decode("utf-8", errors="replace")

        if process.returncode != 0:
            raise DataMapPipelineError(
                "DataMap command failed\n"
                f"Command: {' '.join(command)}\n"
                f"STDOUT:\n{stdout_text}\n"
                f"STDERR:\n{stderr_text}"
            )

        if not datamap_final_dir.exists():
            raise FileNotFoundError(
                f"DataMap finished but final_dir was not found: {datamap_final_dir}. "
                "Expected DataMap accepted output under datamap.output_dir/step_final."
            )

        final_jsonl_files = list(datamap_final_dir.rglob("*.jsonl"))

        if not final_jsonl_files:
            raise FileNotFoundError(
                f"DataMap final_dir exists but contains no JSONL files: "
                f"{datamap_final_dir}"
            )

        shutil.copytree(
            datamap_final_dir,
            normalized_output_dir,
            dirs_exist_ok=True,
        )

        copied_jsonl_files = list(normalized_output_dir.rglob("*.jsonl"))

        elapsed = round(time.perf_counter() - start, 2)

        logger.success(
            "DataMap pipeline finished in {} seconds. Output: {}",
            elapsed,
            normalized_output_dir,
        )

        return {
            "status": "success",
            "engine": "datamap",
            "command": command,
            "input_dir": str(self.cfg.datamap.input_dir),
            "work_output_dir": str(work_output_dir),
            "datamap_final_dir": str(datamap_final_dir),
            "final_output_path": str(normalized_output_dir),
            "generated_config_path": str(config_path),
            "final_jsonl_files_count": len(final_jsonl_files),
            "copied_jsonl_files_count": len(copied_jsonl_files),
            "time_seconds": elapsed,
            "stdout": stdout_text,
            "stderr": stderr_text,
        }


async def run_datamap_pipeline(cfg: DictConfig) -> dict[str, Any]:
    pipeline = DataMapPipeline(cfg)
    return await pipeline.run()