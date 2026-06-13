"""Post-generation deterministic quality filters."""

from __future__ import annotations

import json
from typing import Any

import pandas as pd


def build_quality_mask(df: pd.DataFrame, filters: list[dict[str, Any]] | None) -> pd.Series:
    mask = pd.Series(True, index=df.index)

    for filter_cfg in filters or []:
        if not bool(filter_cfg.get("enabled", True)):
            continue

        filter_type = str(filter_cfg.get("type", "")).strip().lower()
        if filter_type == "judge_score":
            mask &= judge_score_mask(df, filter_cfg)
        elif filter_type == "required_non_empty":
            mask &= required_non_empty_mask(df, filter_cfg)
        elif filter_type == "valid_json":
            mask &= valid_json_mask(df, filter_cfg)
        elif filter_type == "forbidden_phrases":
            mask &= forbidden_phrases_mask(df, filter_cfg)
        else:
            raise ValueError(f"Unsupported quality filter type: {filter_type}")

    return mask


def required_non_empty_mask(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.Series:
    mask = pd.Series(True, index=df.index)
    for column in [str(item) for item in cfg.get("columns", [])]:
        if column not in df.columns:
            return pd.Series(False, index=df.index)
        mask &= df[column].fillna("").astype(str).str.strip().ne("")
    return mask


def judge_score_mask(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.Series:
    column = str(cfg.get("column", ""))
    score_name = str(cfg.get("score_name", "constraint_compliance"))
    pass_value = str(cfg.get("pass_value", "PASS"))

    if not column or column not in df.columns:
        return pd.Series(False, index=df.index)

    return df[column].apply(lambda value: _judge_value_passes(value, score_name, pass_value))


def valid_json_mask(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.Series:
    column = str(cfg.get("column", ""))
    if not column or column not in df.columns:
        return pd.Series(False, index=df.index)

    def is_valid_json(value: Any) -> bool:
        if isinstance(value, (dict, list)):
            return True
        try:
            json.loads(str(value))
            return True
        except Exception:
            return False

    return df[column].apply(is_valid_json)


def forbidden_phrases_mask(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.Series:
    column = str(cfg.get("column", ""))
    phrases = [str(item).lower() for item in cfg.get("phrases", [])]

    if not column or column not in df.columns or not phrases:
        return pd.Series(True, index=df.index)

    return df[column].apply(lambda value: not any(phrase in str(value or "").lower() for phrase in phrases))


def _judge_value_passes(value: Any, score_name: str, pass_value: str) -> bool:
    if value is None:
        return False

    if isinstance(value, dict):
        candidates = [
            value.get(score_name),
            value.get("score"),
            value.get("value"),
        ]
        scores = value.get("scores")
        if isinstance(scores, dict):
            candidates.append(scores.get(score_name))
        return any(_judge_value_passes(candidate, score_name, pass_value) for candidate in candidates)

    if isinstance(value, list):
        return any(_judge_value_passes(item, score_name, pass_value) for item in value)

    text = str(value).strip()
    if not text:
        return False

    if text == pass_value:
        return True

    try:
        decoded = json.loads(text)
    except Exception:
        decoded = None

    if decoded is not None:
        return _judge_value_passes(decoded, score_name, pass_value)

    return pass_value.lower() in text.lower()
