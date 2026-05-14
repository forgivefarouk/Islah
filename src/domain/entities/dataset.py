from enum import Enum
from pydantic import BaseModel, Field


class DatasetType(str, Enum):
    INSTRUCTION = "instruction"
    PREFERENCE = "preference"


class InstructDatasetSample(BaseModel):
    instruction: str
    answer: str


class PreferenceDatasetSample(BaseModel):
    instruction: str
    chosen: str
    rejected: str


class InstructDataset(BaseModel):
    samples: list[InstructDatasetSample] = Field(default_factory=list)

    @property
    def num_samples(self) -> int:
        return len(self.samples)


class PreferenceDataset(BaseModel):
    samples: list[PreferenceDatasetSample] = Field(default_factory=list)

    @property
    def num_samples(self) -> int:
        return len(self.samples)


def build_dataset(
    dataset_type: DatasetType,
    *args,
    **kwargs,
) -> InstructDataset | PreferenceDataset:
    if dataset_type == DatasetType.INSTRUCTION:
        return InstructDataset(*args, **kwargs)

    if dataset_type == DatasetType.PREFERENCE:
        return PreferenceDataset(*args, **kwargs)

    raise ValueError(f"Invalid dataset type: {dataset_type}")