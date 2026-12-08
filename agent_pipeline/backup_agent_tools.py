import asyncio
import json

from pydantic import BaseModel, Field
from iat_agent.lambdas.lambda_type import LambdaFunction

from agent_pipeline.decision_logic import evaluate_recoverability
from retrieval_pipeline.backup_retrieval import search_backup_knowledge


class SearchBackupInput(BaseModel):
    question: str = Field(
        min_length=1,
        description="Question about backup recoverability guidance.",
    )


class SearchBackupKnowledge(LambdaFunction):
    def __call__(self, question: str) -> str:
        result = asyncio.run(
            search_backup_knowledge(question=question, limit=5)
        )

        unique_results = []
        seen = set()

        for passage in result.get("results", []):
            key = (
                passage.get("document_id"),
                passage.get("page"),
                passage.get("text"),
            )
            if key in seen:
                continue
            seen.add(key)
            unique_results.append(passage)

        return json.dumps(
            {
                "status": result["status"],
                "results": unique_results,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )


class CheckBackupInput(BaseModel):
    backup_id: str = Field(
        min_length=1,
        description="Exact backup ID from the sample backup records.",
    )


class CheckBackupRecoverability(LambdaFunction):
    def __call__(self, backup_id: str) -> str:
        result = evaluate_recoverability(backup_id)
        result["source_reference"] = "Oracle BACKUP_RECOVERY_RECORDS (FREEPDB1)"
        return json.dumps(result, ensure_ascii=False)