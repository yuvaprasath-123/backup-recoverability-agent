import asyncio
from pathlib import Path

from .backup_pipeline import BackupIngestionPipeline


CONFIG_PATH = Path(__file__).resolve().with_name("ingestion_config.yaml")


async def main():
    pipeline = await (
        BackupIngestionPipeline(config_path=CONFIG_PATH)
        .with_loader(source_name="reviewed_documents")
        .with_parser()
        .with_chunker()
        .with_indexer()
        .build()
    )

    await pipeline.process_documents_in_batches()


if __name__ == "__main__":
    asyncio.run(main())