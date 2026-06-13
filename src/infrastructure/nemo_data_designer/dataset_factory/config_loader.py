"""YAML configuration loading and light validation for dataset recipes."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml

_PLACEHOLDER_RE = re.compile(r"\$\{([^}]+)\}")


class ConfigError(ValueError):
    """Raised when the dataset recipe is invalid."""


def load_config(path: str | Path) -> tuple[dict[str, Any], Path]:
    config_path = Path(path).expanduser().resolve()
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with config_path.open("r", encoding="utf-8") as file:
        cfg = yaml.safe_load(file) or {}

    if not isinstance(cfg, dict):
        raise ConfigError("The YAML root must be a mapping/object.")

    cfg = resolve_placeholders(cfg)
    validate_minimal_config(cfg)
    return cfg, config_path.parent


def resolve_placeholders(cfg: dict[str, Any]) -> dict[str, Any]:
    """Resolve ${ENV_VAR} and ${dotted.config.path} placeholders."""

    def resolve_value(value: Any, root: dict[str, Any]) -> Any:
        if isinstance(value, dict):
            return {key: resolve_value(item, root) for key, item in value.items()}
        if isinstance(value, list):
            return [resolve_value(item, root) for item in value]
        if isinstance(value, str):
            return _PLACEHOLDER_RE.sub(lambda match: _resolve_token(match.group(1), root), value)
        return value

    resolved = resolve_value(cfg, cfg)
    return resolve_value(resolved, resolved)


def _resolve_token(token: str, cfg: dict[str, Any]) -> str:
    token = token.strip()
    if not token:
        return ""

    value = get_by_path(cfg, token, default=None)
    if value is not None:
        return str(value)

    return os.environ.get(token, "")


def get_by_path(data: dict[str, Any], path: str, default: Any = None) -> Any:
    current: Any = data
    for part in str(path).split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return default
    return current


def validate_minimal_config(cfg: dict[str, Any]) -> None:
    columns = cfg.get("columns")
    if not isinstance(columns, list):
        raise ConfigError("`columns:` must be an ordered list of column specs.")

    names: set[str] = set()
    for index, column in enumerate(columns, start=1):
        if not isinstance(column, dict):
            raise ConfigError(f"columns[{index}] must be a mapping/object.")
        name = str(column.get("name", "")).strip()
        col_type = str(column.get("type", "")).strip()
        if not name:
            raise ConfigError(f"columns[{index}] is missing required `name`.")
        if not col_type:
            raise ConfigError(f"Column `{name}` is missing required `type`.")
        if name in names:
            raise ConfigError(f"Duplicate column name configured: {name}")
        names.add(name)

    if "model" not in cfg and "models" not in cfg:
        raise ConfigError("Missing `model:` or `models:` section.")
