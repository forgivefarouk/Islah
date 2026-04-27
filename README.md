
1- First step

pdf_curation_app/
├── src/
│   └── app/
│       ├── domain/
│       │   ├── document.py
│       │   └── chunk.py
│       │
│       ├── application/
│       │   ├── ports.py
│       │   ├── cleaning.py
│       │   ├── chunking.py
│       │   └── ingest_document_use_case.py
│       │
│       ├── infrastructure/
│       │   ├── readers/
│       │   │   ├── pdf_reader.py
│       │   │   └── txt_reader.py
│       │   │
│       │   ├── mongo_repository.py
│       │   └── config.py
│       │
│       └── main.py
│
├── uploads/
├── .env
├── requirements.txt
└── README.md








data_curation_app/
│
├── configs/
│   ├── cleaning.yaml
│   ├── deduplication.yaml
│   ├── chunking.yaml
│   └── dataset_generation.yaml
│
├── src/
│   └── data_curation/
│       │
│       ├── domain/
│       │   ├── document.py
│       │   ├── chunk.py
│       │   └── dataset_item.py
│       │
│       ├── application/
│       │   ├── ports/
│       │   │   ├── readers.py
│       │   │   ├── repositories.py
│       │   │   ├── cleaners.py
│       │   │   ├── deduplicators.py
│       │   │   ├── chunkers.py
│       │   │   └── dataset_generators.py
│       │   │
│       │   ├── services/
│       │   │   ├── cleaning_service.py
│       │   │   ├── deduplication_service.py
│       │   │   ├── chunking_service.py
│       │   │   └── dataset_generation_service.py
│       │   │
│       │   └── use_cases/
│       │       ├── clean_text.py
│       │       ├── process_documents.py
│       │       └── generate_finetune_dataset.py
│       │
│       ├── adapters/
│       │   ├── api/
│       │   │   ├── schemas.py
│       │   │   └── routes.py
│       │   │
│       │   ├── workflows/
│       │   │   └── data_curation_workflow.py
│       │   │
│       │   └── factories/
│       │       ├── cleaner_factory.py
│       │       ├── deduplicator_factory.py
│       │       ├── chunker_factory.py
│       │       └── dataset_generator_factory.py
│       │
│       ├── infrastructure/
│       │   ├── config/
│       │   │   └── loader.py
│       │   │
│       │   ├── readers/
│       │   │   ├── txt_reader.py
│       │   │   ├── pdf_reader.py
│       │   │   └── jsonl_reader.py
│       │   │
│       │   ├── writers/
│       │   │   └── jsonl_writer.py
│       │   │
│       │   ├── database/
│       │   │   ├── mongo_document_repository.py
│       │   │   └── qdrant_vector_repository.py
│       │   │
│       │   ├── workers/
│       │   │   ├── ray_runner.py
│       │   │   └── celery_tasks.py
│       │   │
│       │   └── web/
│       │       └── fastapi_app.py
│       │
│       └── main.py
│
├── tests/
│   ├── unit/
│   └── integration/
│
├── pyproject.toml
├── README.md
└── .env

