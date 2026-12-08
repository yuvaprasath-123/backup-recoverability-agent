import asyncio
import json
import math
import os

from iat_common.db import OracleDB
from iat_common.models.database import IATDBConfig
from iat_rag_retrieval.models import RetrievalQueryConfig
from iat_rag_retrieval.retriever import IATRAGRetriever

from local_embeddings import LocalQwenEmbeddings


TABLE_NAME = "BACKUP_KNOWLEDGE_EMBEDDINGS"


def decode_metadata(value):
    if hasattr(value, "read"):
        value = value.read()
    if isinstance(value, (str, bytes, bytearray)):
        value = json.loads(value)
    if not isinstance(value, dict):
        raise TypeError("Expected JSON metadata.")
    return value


async def search_backup_knowledge(question, limit=3):
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Enter a question.")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 5:
        raise ValueError("Limit must be an integer from 1 to 5.")

    for name in ("IAT_BACKUP_USER", "IAT_BACKUP_PASSWORD", "IAT_BACKUP_DSN"):
        if not os.environ.get(name):
            raise RuntimeError(f"Missing environment variable: {name}")

    if os.environ["IAT_BACKUP_USER"].upper() != "BACKUP_RECOVERY":
        raise RuntimeError("Use the BACKUP_RECOVERY database user.")

    query_vector = await LocalQwenEmbeddings().aembed_query(question.strip())
    if (
        len(query_vector) != 1024
        or not all(math.isfinite(float(value)) for value in query_vector)
        or not any(query_vector)
    ):
        raise ValueError("Expected a valid 1024-value query embedding.")

    database = OracleDB(
        config=IATDBConfig(
            user=os.environ["IAT_BACKUP_USER"],
            password=os.environ["IAT_BACKUP_PASSWORD"],
            dsn=os.environ["IAT_BACKUP_DSN"],
            min_pool_size=1,
            max_pool_size=2,
        ),
        auth_config=None,
    )

    try:
        identity = await database.dql(
            "SELECT USER AS USERNAME, "
            "SYS_CONTEXT('USERENV', 'CON_NAME') AS CONTAINER_NAME FROM dual",
            {},
        )
        username = str(identity["USERNAME"].iloc[0]).upper()
        container = str(identity["CONTAINER_NAME"].iloc[0]).upper()
        if username != "BACKUP_RECOVERY" or container != "FREEPDB1":
            raise RuntimeError("Connected to the wrong Oracle user or container.")

        query_config = RetrievalQueryConfig(
            query=f"""
                SELECT
                    id AS CHUNK_ID,
                    text AS CONTENT,
                    1 - VECTOR_DISTANCE(
                        embedding,
                        TO_VECTOR(:query_vector, 1024, FLOAT32),
                        COSINE
                    ) AS SCORE,
                    metadata AS METADATA
                FROM {TABLE_NAME}
                ORDER BY SCORE DESC, CHUNK_ID
                FETCH FIRST :result_limit ROWS ONLY
            """,
            params={
                "query_vector": json.dumps(query_vector),
                "result_limit": limit,
            },
            id_col="CHUNK_ID",
            content_col="CONTENT",
            score_col="SCORE",
            additional_metadata_cols=["METADATA"],
            retrieval_source="backup_recovery_oracle",
            retrieval_method="semantic",
        )

        results = await IATRAGRetriever(db=database).fetch_result_single_retrieval(
            query_config
        )

        passages = []
        for result in results:
            metadata = decode_metadata(result.result_metadata["METADATA"])
            passages.append({
                "chunk_id": result.id,
                "text": result.content,
                "score": result.score,
                "document_id": metadata.get("document_id"),
                "title": metadata.get("title"),
                "page": metadata.get("page_number"),
                "source_reference": metadata.get("source_reference"),
                "category": metadata.get("category"),
            })

        return {
            "status": "CANDIDATES" if passages else "INSUFFICIENT_EVIDENCE",
            "results": passages,
        }
    finally:
        if not await database.close(force=True):
            print("Warning: database pool cleanup reported a failure.")


async def main():
    question = input("Ask a backup recoverability question: ").strip()
    result = await search_backup_knowledge(question)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
