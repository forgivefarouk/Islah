from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal
from uuid import uuid4


@dataclass
class Document:
    filename: str
    text: str
    project_id: str
    id: str = field(default_factory=lambda: str(uuid4()))
    source_type: Literal["pdf", "txt", "docx", "html", "jsonl", "unknown"] = "pdf"
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)

    def is_empty(self) -> bool:
        return not self.text or not self.text.strip()

    def text_length(self) -> int:
        return len(self.text)
