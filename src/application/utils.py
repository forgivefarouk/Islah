import re
import json
from datasets import Dataset


def normalize_whitespace(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()





def load_pdf_pages_from_json(file_path: str) -> Dataset:
    with open(file_path, "r") as file:
        data = json.load(file)

    return Dataset.from_dict(
        {
            "id": [data["id"]],
            "document_id": [data["document_id"]],
            "filename": [data["filename"]],
            "source_type": [data["source_type"]],
            "page": [data["page"]],
            "text": [data["text"]],
            "metadata": [data["metadata"]],
            "word_count": [data["word_count"]],
        }
    )



def load_pdf_pages_from_jsonl(file_path: str) -> Dataset:
    records = []

    with open(file_path, "r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()

            if line:
                records.append(json.loads(line))

    return Dataset.from_dict(
        {
            "id": [item["id"] for item in records],
            "document_id": [item["document_id"] for item in records],
            "filename": [item["filename"] for item in records],
            "source_type": [item["source_type"] for item in records],
            "page": [item["page"] for item in records],
            "text": [item["text"] for item in records],
            "metadata": [item["metadata"] for item in records],
            "word_count": [item["word_count"] for item in records],
        }
    )