# from pathlib import Path

# from hydra import compose, initialize_config_dir
# from loguru import logger
# from omegaconf import DictConfig


# def load_hydra_config(
#     config_name: str = "dedup_then_pipeline",
#     overrides: list[str] | None = None,
# ) -> DictConfig:
#     project_root = Path(__file__).resolve().parents[3]
#     config_dir = project_root / "configs"

#     if overrides is None:
#         overrides = []

#     if not config_dir.exists():
#         raise FileNotFoundError(f"Hydra config directory not found: {config_dir}")

#     logger.info("Loading Hydra config from: {}", config_dir)
#     logger.info("Config name: {}", config_name)
#     logger.info("Overrides: {}", overrides)

#     with initialize_config_dir(
#         version_base=None,
#         config_dir=str(config_dir),
#     ):
#         cfg = compose(
#             config_name=config_name,
#             overrides=overrides,
#         )

#     return cfg

from pathlib import Path
import re

from hydra import compose, initialize_config_dir
from loguru import logger
from omegaconf import DictConfig, OmegaConf


def validate_project_id(project_id: str) -> str:
    """
    Prevent unsafe paths like:
    ../../other_project
    project/abc
    project abc
    """
    if not project_id:
        raise ValueError("project_id is required")

    if not re.match(r"^[a-zA-Z0-9_-]+$", project_id):
        raise ValueError(
            "Invalid project_id. Only letters, numbers, underscore, and dash are allowed."
        )

    return project_id


def load_hydra_config(
    config_name: str = "dedup_then_pipeline",
    project_id: str | None = None,
    overrides: list[str] | None = None,
) -> DictConfig:
    project_root = Path(__file__).resolve().parents[3]
    config_dir = project_root / "configs"

    if overrides is None:
        overrides = []

    if not config_dir.exists():
        raise FileNotFoundError(f"Hydra config directory not found: {config_dir}")

    if project_id is not None:
        project_id = validate_project_id(project_id)

        project_overrides = [
            f"runtime.project_id={project_id}",
        ]

        overrides = project_overrides + overrides

    logger.info("Loading Hydra config from: {}", config_dir)
    logger.info("Config name: {}", config_name)
    logger.info("Overrides: {}", overrides)

    with initialize_config_dir(
        version_base=None,
        config_dir=str(config_dir),
    ):
        cfg = compose(
            config_name=config_name,
            overrides=overrides,
        )

    OmegaConf.resolve(cfg)

    return cfg