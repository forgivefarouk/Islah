from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from loguru import logger
from omegaconf import DictConfig, OmegaConf


def is_duplodocus_enabled(cfg: DictConfig) -> bool:
    return bool(OmegaConf.select(cfg, "duplodocus.enabled", default=False))


def _clean_dir(path: Path) -> None:
    if path.exists():
        logger.info("Removing old directory: {}", path)
        shutil.rmtree(path)

    path.mkdir(parents=True, exist_ok=True)


def _run_command(cmd: list[str]) -> None:
    logger.info("Running command: {}", " ".join(cmd))

    result = subprocess.run(
        cmd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    if result.stdout:
        logger.info(result.stdout)

    if result.stderr:
        logger.warning(result.stderr)

    if result.returncode != 0:
        raise RuntimeError(
            "Duplodocus failed.\n"
            f"Exit code: {result.returncode}\n"
            f"Command: {' '.join(cmd)}\n"
            f"STDOUT:\n{result.stdout}\n"
            f"STDERR:\n{result.stderr}"
        )


async def run_duplodocus_pipeline(cfg: DictConfig) -> dict[str, Any]:
    """
    Run Duplodocus before the selected cleaning engine.

    This function does not mutate cfg.
    It only runs deduplication and returns the new input paths.
    """

    if not is_duplodocus_enabled(cfg):
        original_input_dir = OmegaConf.select(cfg, "paths.input_dir")
        original_input_path = OmegaConf.select(
            cfg,
            "pipeline.input_path",
            default=original_input_dir,
        )

        return {
            "enabled": False,
            "input_dir": original_input_dir,
            "input_path": original_input_path,
            "output_dir": None,
        }

    binary_path = Path(
        OmegaConf.select(
            cfg,
            "duplodocus.binary_path",
            default="external/duplodocus/target/release/duplodocus",
        )
    )

    if not binary_path.exists():
        raise FileNotFoundError(
            f"Duplodocus binary not found at: {binary_path}. "
            "Run: cd external/duplodocus && cargo build --release"
        )

    mode = OmegaConf.select(cfg, "duplodocus.mode", default="minhash_memory")

    input_dir = Path(
        OmegaConf.select(
            cfg,
            "duplodocus.input_dir",
            default=OmegaConf.select(cfg, "paths.input_dir"),
        )
    )

    output_dir = Path(
        OmegaConf.select(
            cfg,
            "duplodocus.output_dir",
            default="data/outputs/duplodocus_deduped",
        )
    )

    storage_dir = Path(
        OmegaConf.select(
            cfg,
            "duplodocus.storage_dir",
            default="data/work/duplodocus",
        )
    )

    text_key = OmegaConf.select(cfg, "duplodocus.text_key", default="text")
    threads = OmegaConf.select(cfg, "duplodocus.threads", default=None)

    clean_output_dir = bool(
        OmegaConf.select(cfg, "duplodocus.clean_output_dir", default=True)
    )

    clean_storage_dir = bool(
        OmegaConf.select(cfg, "duplodocus.clean_storage_dir", default=True)
    )

    if not input_dir.exists():
        raise FileNotFoundError(f"Duplodocus input_dir does not exist: {input_dir}")

    if not list(input_dir.glob("*.jsonl")):
        raise FileNotFoundError(
            f"No .jsonl files found in Duplodocus input_dir: {input_dir}"
        )

    if clean_output_dir:
        _clean_dir(output_dir)
    else:
        output_dir.mkdir(parents=True, exist_ok=True)

    cmd = [str(binary_path)]

    if threads:
        cmd += ["--threads", str(threads)]

    logger.info("Running Duplodocus mode={} input_dir={}", mode, input_dir)

    if mode == "exact_memory":
        hash_bits = int(OmegaConf.select(cfg, "duplodocus.hash_bits", default=128))
        hash_key = OmegaConf.select(cfg, "duplodocus.hash_key", default=None)
        annotate_key = OmegaConf.select(cfg, "duplodocus.annotate_key", default=None)

        cmd += [
            "exact-dedup-memory",
            "--input-dir",
            str(input_dir),
            "--output-dir",
            str(output_dir),
            "--text-key",
            str(text_key),
            "--hash-bits",
            str(hash_bits),
        ]

        if hash_key:
            cmd += ["--hash-key", str(hash_key)]

        if annotate_key:
            cmd += ["--annotate-key", str(annotate_key)]

    elif mode == "minhash_memory":
        if clean_storage_dir and storage_dir.exists():
            logger.info("Removing old Duplodocus storage dir: {}", storage_dir)
            shutil.rmtree(storage_dir)

        storage_dir.mkdir(parents=True, exist_ok=True)

        num_buckets = int(OmegaConf.select(cfg, "duplodocus.num_buckets", default=20))
        bucket_size = int(OmegaConf.select(cfg, "duplodocus.bucket_size", default=5))
        ngram_size = int(OmegaConf.select(cfg, "duplodocus.ngram_size", default=5))
        tokenizer = OmegaConf.select(cfg, "duplodocus.tokenizer", default=None)
        remove_duplicates = bool(
            OmegaConf.select(cfg, "duplodocus.remove_duplicates", default=True)
        )
        cleanup_storage = bool(
            OmegaConf.select(cfg, "duplodocus.cleanup_storage", default=True)
        )

        cmd += [
            "minhash-memory",
            "--input-dir",
            str(input_dir),
            "--storage-dir",
            str(storage_dir),
            "--output-dir",
            str(output_dir),
            "--text-key",
            str(text_key),
            "--num-buckets",
            str(num_buckets),
            "--bucket-size",
            str(bucket_size),
            "--ngram-size",
            str(ngram_size),
            "--remove-duplicates",
            str(remove_duplicates).lower(),
        ]

        if tokenizer:
            cmd += ["--tokenizer", str(tokenizer)]

        if cleanup_storage:
            cmd += ["--cleanup-storage"]

    else:
        raise ValueError(
            f"Unsupported duplodocus.mode={mode}. "
            "Allowed values are: exact_memory, minhash_memory"
        )

    _run_command(cmd)

    pipeline_input_path = OmegaConf.select(
        cfg,
        "duplodocus.pipeline_input_path",
        default=f"{output_dir}/*.jsonl",
    )

    return {
        "enabled": True,
        "mode": mode,
        "input_dir": str(output_dir),
        "input_path": str(pipeline_input_path),
        "output_dir": str(output_dir),
        "storage_dir": str(storage_dir),
    }