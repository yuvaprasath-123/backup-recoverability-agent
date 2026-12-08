import json
from urllib.request import Request, urlopen

from langfuse import get_client


DATASET_NAME = "backup-agent-baseline"
CHAT_URL = "http://127.0.0.1:8000/chat"

langfuse = get_client()
dataset = langfuse.get_dataset(DATASET_NAME)


def run_agent(*, item, **kwargs):
    question = item.input["question"]

    request = Request(
        CHAT_URL,
        data=json.dumps({"question": question}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    with urlopen(request, timeout=180) as response:
        result = json.loads(response.read().decode("utf-8"))

    return result["answer"]


experiment = dataset.run_experiment(
    name="backup-agent-baseline-v1",
    description="First run of the backup agent against its baseline questions",
    task=run_agent,
    max_concurrency=1,
)

print(experiment.format())
langfuse.flush()