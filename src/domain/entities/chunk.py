from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import uuid4


@dataclass
class Chunk:
    document_id: str
    filename: str
    text: str
    chunk_index: int
    project_id: str
    id: str = field(default_factory=lambda: str(uuid4()))
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)

    def is_empty(self) -> bool:
        return not self.text or not self.text.strip()

    def text_length(self) -> int:
        return len(self.text)
