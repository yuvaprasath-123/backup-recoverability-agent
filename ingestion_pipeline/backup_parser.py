import hashlib
import json
from pathlib import Path

from iat_rag_ingestion.components.parsers.parser_processor import ParserProcessor
from iat_rag_ingestion.models.document_models import (
    DocumentStructure,
    ParsedDocument,
)


ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_BASE = ROOT / "data" / "knowledge_base"
CLEANED = (KNOWLEDGE_BASE / "cleaned").resolve()
SOURCES_FILE = KNOWLEDGE_BASE / "sources.json"


def read_sources():
    sources = json.loads(SOURCES_FILE.read_text(encoding="utf-8-sig"))
    document_ids = [item["document_id"] for item in sources]

    if not sources or len(document_ids) != len(set(document_ids)):
        raise ValueError("The source list is empty or has duplicate document IDs.")

    return sources


def parse_reviewed_document(raw_document):
    path = Path(raw_document.metadata["path"]).resolve()

    if path.parent != CLEANED:
        raise ValueError("The JSON file is not inside the cleaned folder.")

    matches = [
        item
        for item in read_sources()
        if (KNOWLEDGE_BASE / item["ingestion_file"]).resolve() == path
    ]

    if len(matches) != 1:
        raise ValueError("The JSON file must have one matching source entry.")

    source = matches[0]

    if not (
        source["approval_status"] == "APPROVED"
        and source["cleaned_review_status"] == "APPROVED"
        and source["ingestion_hold"] is False
    ):
        raise ValueError("This sample document is not approved for ingestion.")

    original_pdf = (
        KNOWLEDGE_BASE / "source_pdfs" / source["filename"]
    ).resolve()

    if original_pdf.parent != (KNOWLEDGE_BASE / "source_pdfs").resolve():
        raise ValueError("The original PDF is not in the source_pdfs folder.")

    pdf_hash = hashlib.sha256(original_pdf.read_bytes()).hexdigest()
    if pdf_hash != source["file_hash"]:
        raise ValueError("The original PDF has changed since it was registered.")

    content = raw_document.content
    if isinstance(content, str):
        content = content.encode("utf-8")

    json_hash = hashlib.sha256(content).hexdigest()
    if json_hash != source["ingestion_file_hash"]:
        raise ValueError("The reviewed JSON has changed since it was registered.")

    payload = json.loads(content.decode("utf-8-sig"))

    if (
        payload["document_id"] != source["document_id"]
        or payload["original_filename"] != source["filename"]
        or payload["source_reference"] != source["source_reference"]
    ):
        raise ValueError("The JSON details do not match the source list.")

    pages = payload["pages"]
    page_numbers = [page["original_page"] for page in pages]

    if (
        not pages
        or page_numbers != source["retained_pdf_pages"]
        or len(page_numbers) != len(set(page_numbers))
    ):
        raise ValueError("The page numbers do not match the source list.")

    metadata = {
        **source,
        "path": str(path),
    }

    structures = []
    for page in pages:
        page_text = page["text"]

        if not isinstance(page_text, str) or not page_text.strip():
            raise ValueError("A page has no readable text.")

        structures.append(
            DocumentStructure(
                structure_type="text",
                content=page_text,
                metadata={
                    **metadata,
                    "page_number": page["original_page"],
                },
            )
        )

    return ParsedDocument(
        id=raw_document.id,
        structures=structures,
        metadata=metadata,
    )


class ReviewedJSONParser(ParserProcessor):
    def _parse_document(self, raw_doc, config, logging_config=None):
        document_id = str(raw_doc.id)
        path = str(raw_doc.metadata["path"])

        try:
            parsed = parse_reviewed_document(raw_doc)
            return document_id, path, parsed, None
        except Exception as error:
            return document_id, path, None, error