"""Prompt loading helpers for config-driven columns."""

from __future__ import annotations

from pathlib import Path
from typing import Any


class PromptError(ValueError):
    """Raised when a prompt spec is invalid."""


def load_prompt(prompt_spec: Any, base_dir: Path) -> str:
    """Load a prompt from raw text, inline spec, or file spec."""
    if prompt_spec is None:
        raise PromptError("Prompt spec is required.")

    if isinstance(prompt_spec, str):
        return prompt_spec

    if not isinstance(prompt_spec, dict):
        raise PromptError(
            f"Prompt spec must be a string or mapping, got: {type(prompt_spec).__name__}"
        )

    source = str(prompt_spec.get("source", "inline")).lower().strip()

    if source == "inline":
        return str(prompt_spec.get("text", prompt_spec.get("value", "")))

    if source == "file":
        path_text = str(prompt_spec.get("path", "")).strip()

        if not path_text:
            raise PromptError("File prompt requires `path`.")

        path = resolve_path(path_text, base_dir)

        if not path.exists():
            raise FileNotFoundError(
                "Prompt file not found. "
                f"Resolved path: {path}. "
                f"Configured path: {path_text}. "
                f"Base dir: {base_dir}. "
                f"CWD: {Path.cwd()}."
            )

        return path.read_text(encoding="utf-8")

    raise PromptError(f"Unsupported prompt source: {source}")


def resolve_path(path_text: str, base_dir: Path) -> Path:
    path = Path(path_text).expanduser()

    if path.is_absolute():
        return path

    candidates: list[Path] = [
        Path.cwd() / path,
        base_dir / path,
        Path.cwd() / "src" / path,
        base_dir / "src" / path,
    ]

    # Special support for configs that say:
    # ./infrastructure/...
    # while the real project layout is:
    # ./src/infrastructure/...
    path_parts = path.parts

    if path_parts and path_parts[0] == "infrastructure":
        candidates.extend(
            [
                Path.cwd() / "src" / path,
                base_dir / "src" / path,
            ]
        )

    # Special support for configs that say:
    # ./prompts/generic/...
    # while the real project layout is:
    # ./src/infrastructure/nemo_data_designer/prompts/...
    if "prompts" in path_parts:
        filename = path.name
        candidates.extend(
            [
                Path.cwd()
                / "src"
                / "infrastructure"
                / "nemo_data_designer"
                / "prompts"
                / filename,
                base_dir
                / "src"
                / "infrastructure"
                / "nemo_data_designer"
                / "prompts"
                / filename,
            ]
        )

    for candidate in candidates:
        candidate = candidate.resolve()
        if candidate.exists():
            return candidate

    return candidates[0].resolve()