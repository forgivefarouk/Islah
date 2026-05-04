from pathlib import Path

from hydra import compose, initialize_config_dir
from omegaconf import DictConfig


def load_hydra_config(
    config_name: str = "pipeline",
    overrides: list[str] | None = None,
) -> DictConfig:
    project_root = Path(__file__).resolve().parents[3]
    config_dir = project_root / "configs"

    if overrides is None:
        overrides = []

    with initialize_config_dir(
        version_base=None,
        config_dir=str(config_dir),
    ):
        cfg = compose(
            config_name=config_name,
            overrides=overrides,
        )

    return cfg