from iat_rag_ingestion.components.indexers.base import BaseIndexer
from iat_rag_ingestion.components.indexers.oracle_indexer import (
    OracleVectorIndexer,
)
from iat_rag_ingestion.core.core import IATIngestionPipeline

from local_embeddings import LocalQwenEmbeddings
from .backup_parser import ReviewedJSONParser


class LocalOracleIndexer(OracleVectorIndexer):
    def __init__(self, config, db_config):
        # Use the IAT indexer setup, with local Ollama embeddings.
        BaseIndexer.__init__(self)

        self.config = config
        self.db_config = db_config
        self.db_table_name = db_config.embeddings_table_name
        self.embeddings = LocalQwenEmbeddings()
        self.lexical_config = None
        self.stats = {
            "total_chunks": 0,
            "indexed_chunks": 0,
            "failed_chunks": 0,
        }

    async def _embed_documents_with_auth_retry(self, texts):
        return await self.embeddings.aembed_documents(texts)

    def _reload_embeddings_client(self):
        self.embeddings = LocalQwenEmbeddings()

    async def cleanup(self):
        pass


class BackupIngestionPipeline(IATIngestionPipeline):
    def with_parser(self):
        self._parser = ReviewedJSONParser(
            self.config_manager.parser_config,
            self.config_manager.validator_config,
            self._source_config,
            self.config_manager.logging_config,
        )
        return self

    def with_indexer(self):
        config = self.config_manager.indexing_config
        database = self.config_manager.config.databases[
            config.vector_store
        ]
        self._indexer = LocalOracleIndexer(config, database)
        return self