"""Domain entities for synthetic SFT generation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class SyntheticSFTRecipe:
    """Generic recipe loaded from YAML.

    The recipe keeps the project core independent from NeMo Data Designer.
    Infrastructure adapters decide how to execute it.
    """

    name: str
    config: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SyntheticSFTGenerationResult:
    """Result returned by the synthetic-data generation use case."""

    dataset_name: str
    generated_rows: int
    valid_rows: int
    rejected_rows: int
    final_jsonl_path: str
    final_csv_path: str
    rejected_jsonl_path: str
    validation_report_csv_path: str
