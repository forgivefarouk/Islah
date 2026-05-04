import json
from pathlib import Path

from datasets import load_dataset
from tqdm import tqdm


DATASET_NAME = "HuggingFaceFW/fineweb-edu"
DATASET_CONFIG = "sample-10BT"
SPLIT = "train"
LIMIT = 1_000_000

OUTPUT_PATH = Path("fineweb_edu_1m.jsonl")


def main() -> None:
    dataset = load_dataset(
        DATASET_NAME,
        DATASET_CONFIG,
        split=SPLIT,
        streaming=True,
    )

    written = 0

    with OUTPUT_PATH.open("w", encoding="utf-8") as f:
        for row in tqdm(dataset, total=LIMIT):
            if written >= LIMIT:
                break

            row_id = row.get("id")
            text = row.get("text")

            if row_id is None or not text:
                continue

            output_row = {
                "id": row_id,
                "text": text,
            }

            f.write(json.dumps(output_row, ensure_ascii=False) + "\n")
            written += 1

    print(f"Saved {written:,} rows to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()