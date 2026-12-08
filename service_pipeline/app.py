import asyncio
from pathlib import Path
from typing import Literal

import yaml
from fastapi import HTTPException
from fastapi.responses import FileResponse
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import Field, field_validator

from iat_agent.interfaces.interfaces import ConfigCrate, InputCrate
from iat_agent.pipelines.pipeline import IATAgentPipeline
from iat_service.iat_app import IATApp
from iat_service.models import (
    IATAppRouters,
    IATRequest,
    IATResponse,
    IATRouterArgs,
    IATServiceConfig,
)
from iat_service.router import IATRouter

from agent_pipeline.answer_formatting import format_backup_status
from agent_pipeline.backup_agent_tools import (
    CheckBackupInput,
    SearchBackupInput,
)


PROJECT_DIR = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_DIR / "agent_pipeline" / "agent_config.yaml"
STATIC_DIR = Path(__file__).resolve().parent / "static"
SOURCE_PDF_DIR = PROJECT_DIR / "data" / "knowledge_base" / "source_pdfs"

SOURCE_PDFS = {
    "backup-policy": (
        "dummy_backup_recovery_policy.pdf",
        "Backup Recovery Policy.pdf",
    ),
    "version-guide": (
        "dummy_database_version_compatibility_guide.pdf",
        "Database Version Compatibility Guide.pdf",
    ),
    "key-access": (
        "dummy_encryption_wallet_key_recovery_procedure.pdf",
        "Encryption Wallet and Key Access Procedure.pdf",
    ),
    "transaction-logs": (
        "dummy_redo_transaction_log_requirements.pdf",
        "Redo and Transaction Log Requirements.pdf",
    ),
}


class ChatRequest(IATRequest):
    question: str = Field(
        min_length=1,
        description="A question about backup recoverability guidance.",
    )

    @field_validator("question")
    @classmethod
    def trim_question(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Question must not be empty.")
        return value


class ChatResponse(IATResponse):
    status: Literal["COMPLETE"]
    answer: str


class BackupAgentService:
    def __init__(self):
        self.pipeline = None
        self.init_lock = asyncio.Lock()
        self.run_lock = asyncio.Lock()

    async def get_pipeline(self):
        if self.pipeline is None:
            async with self.init_lock:
                if self.pipeline is None:
                    config_data = yaml.safe_load(
                        CONFIG_PATH.read_text(encoding="utf-8")
                    )
                    config = ConfigCrate(**config_data)
                    config.lambdas[
                        "search_backup_knowledge"
                    ].lambda_schema = SearchBackupInput
                    config.lambdas[
                        "check_backup_recoverability"
                    ].lambda_schema = CheckBackupInput
                    self.pipeline = await IATAgentPipeline.instantiate(config)

        return self.pipeline

    async def answer(self, question: str) -> str:
        async with self.run_lock:
            pipeline = await self.get_pipeline()
            result = await pipeline.lowcode_pipeline_async(
                pipeline_input=InputCrate(
                    pipeline_placeholders={
                        "messages": [HumanMessage(content=question)]
                    }
                ),
                predefined_runtime_graph_label="backup_graph",
                framework_config={"recursion_limit": 8},
            )

        messages = result.output.get("messages", [])
        status_answer = format_backup_status(messages)
        if status_answer:
            return status_answer

        answer = next(
            (
                message.content
                for message in reversed(messages)
                if isinstance(message, AIMessage)
            ),
            None,
        )
        if not isinstance(answer, str) or not answer.strip():
            raise RuntimeError("The agent returned no text answer.")

        if "</think>" in answer:
            before, after = answer.rsplit("</think>", 1)
            answer = after if after.strip() else before
        elif "<think>" in answer:
            raise RuntimeError("The model returned unfinished working notes.")

        if "<think>" in answer:
            raise RuntimeError("The model returned unfinished working notes.")

        answer = answer.replace("</think>", "").strip()
        if not answer:
            raise RuntimeError("The model returned no final answer.")

        return answer

    async def cleanup(self):
        if self.pipeline is not None:
            await self.pipeline.acleanup()


class ChatRouter(IATRouter):
    async def __call__(self, request: ChatRequest) -> ChatResponse:
        service = self.additional_kwargs["backup_service"]

        try:
            answer = await service.answer(request.question)
        except Exception as error:
            raise HTTPException(
                status_code=503,
                detail=f"Agent request failed: {type(error).__name__}",
            ) from error

        return ChatResponse(status="COMPLETE", answer=answer)


service = BackupAgentService()

service_config = IATServiceConfig(
    routers={
        "chat": IATAppRouters(
            label="chat",
            router_class=ChatRouter,
            router_args=IATRouterArgs(
                path="/chat",
                methods=["POST"],
                response_model=ChatResponse,
            ),
            additional_kwargs={"backup_service": service},
        )
    }
)

iat_application = IATApp(
    config=service_config,
    router_args=list(service_config.routers.values()),
    middlewares=[],
    shutdown_hooks={"backup_agent": service.cleanup},
    health_checks_calls={},
)

app = iat_application.app
app.title = "Backup Recoverability Agent"
app.version = "1.0.0"


@app.get("/", include_in_schema=False)
async def chat_ui():
    return FileResponse(
        STATIC_DIR / "index.html",
        media_type="text/html",
    )


@app.get("/documents/{document_id}", include_in_schema=False)
async def source_pdf(document_id: str):
    document = SOURCE_PDFS.get(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    filename, display_name = document
    return FileResponse(
        SOURCE_PDF_DIR / filename,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{display_name}"'
        },
    )