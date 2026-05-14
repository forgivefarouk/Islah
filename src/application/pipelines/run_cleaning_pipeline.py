
from application.cleaning_pipeline import run_cleaning_pipeline
from infrastructure.readers.jsonl_reader import JSONLReader
from application.chunking import RecursiveTextChunker
from infrastructure.db.mongo.repositories.mongo_chunk_repository import MongoChunkRepository
from application.ingest_chunk import ChunkIngestor
from loguru import logger

class CleaningPipeline:

    def __init__(self,run_cleaning_pipeline , reader , Chunker , repository , ingestor):
        self.run_cleaning_pipeline = run_cleaning_pipeline
        self.jsonl_reader = reader
        self.chunker = Chunker
        self.chunk_repository = repository
        self.chunk_ingestor = ingestor


    async def run(self, cfg):

        await self.run_cleaning_pipeline(cfg)

        dataset = self.jsonl_reader.to_dataset(cfg.pipeline.output_path)

        # chunk it
        _, chunks = self.chunker.chunk_dataset(dataset)

        logger.info(f"Generated {len(chunks)} chunks from cleaned dataset")

        #save chunks in database
        await self.chunk_ingestor.ingest(chunks)
        
        logger.info(f"Ingested {len(chunks)} chunks into the database")

        return {
            "status": "success",
            "message": "Cleaning pipeline finished successfully",
        }
