import logging
##logging.disable(logging.CRITICAL)
import asyncio
from pathlib import Path
from agent_pipeline.answer_formatting import format_backup_status

import yaml
from langchain_core.messages import AIMessage, HumanMessage
from iat_agent.interfaces.interfaces import ConfigCrate, InputCrate
from iat_agent.pipelines.pipeline import IATAgentPipeline

from agent_pipeline.backup_agent_tools import (
    CheckBackupInput,
    SearchBackupInput,
)


CONFIG_PATH = Path(__file__).resolve().with_name("agent_config.yaml")
GRAPH_NAME = "backup_graph"


async def main():
    config_data = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    config = ConfigCrate(**config_data)
    config.lambdas["search_backup_knowledge"].lambda_schema = SearchBackupInput
    config.lambdas["check_backup_recoverability"].lambda_schema = CheckBackupInput

    pipeline = await IATAgentPipeline.instantiate(config)
    question = input("Ask a backup recoverability question: ").strip()
    if not question:
        raise ValueError("Enter a question.")

    try:
        result = await pipeline.lowcode_pipeline_async(
            pipeline_input=InputCrate(
                pipeline_placeholders={
                    "messages": [HumanMessage(content=question)]
                }
            ),
            predefined_runtime_graph_label=GRAPH_NAME,
            framework_config={"recursion_limit": 8},
        )
    finally:
        await pipeline.acleanup()

    messages = result.output.get("messages", [])
    status_answer = format_backup_status(messages)
    if status_answer:
        print("\nAgent:\n" + status_answer)
        return
    answer = next(
        (
            message.content
            for message in reversed(messages)
            if isinstance(message, AIMessage)
        ),
        None,
    )
    if not isinstance(answer, str) or not answer.strip():
        raise RuntimeError("The IAT agent returned no text answer.")

    if "</think>" in answer:
        before, after = answer.rsplit("</think>", 1)
        answer = after if after.strip() else before
    elif "<think>" in answer:
        raise RuntimeError("The model returned unfinished working notes.")

    if "<think>" in answer:
        raise RuntimeError("The model returned unfinished working notes.")
    answer = answer.replace("</think>", "").strip()
    if not answer:
        raise RuntimeError("The IAT agent returned no final answer.")

    print("\nAgent:\n" + answer)


if __name__ == "__main__":
    asyncio.run(main())