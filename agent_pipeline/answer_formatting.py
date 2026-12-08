from pathlib import Path
import json


POLICY_PDF = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "knowledge_base"
    / "source_pdfs"
    / "dummy_backup_recovery_policy.pdf"
).resolve()


def format_backup_status(messages):
    for message in reversed(messages):
        if getattr(message, "name", None) != "check_backup_recoverability":
            continue

        content = getattr(message, "content", None)
        try:
            payload = content if isinstance(content, dict) else json.loads(content)
        except (TypeError, ValueError):
            return None

        if not isinstance(payload, dict):
            return None

        backup_id = str(payload.get("backup_id", "unknown"))
        result = str(payload.get("result", "UNKNOWN"))
        reason = str(payload.get("reason", "")).strip()
        source = payload.get("source_reference") or (
            "Oracle BACKUP_RECOVERY_RECORDS (FREEPDB1)"
        )

        if result == "RECOVERABLE":
            if reason.lower() == "all checks passed. backup is recoverable.":
                answer = f"Backup {backup_id} is recoverable. All checks passed."
            else:
                answer = f"Backup {backup_id} is recoverable."
                if reason:
                    answer += f" Reason: {reason.rstrip('.')}."
        elif result == "NOT_RECOVERABLE":
            answer = f"Backup {backup_id} is not recoverable."
            if reason:
                answer += f" Reason: {reason.rstrip('.')}."
        elif result == "NOT_FOUND":
            answer = f"Backup {backup_id} was not found in the sample records."
        else:
            answer = f"Backup {backup_id} status: {result}."
            if reason:
                answer += f" Reason: {reason.rstrip('.')}."

        pdf_link = (
            f"\x1b]8;;{POLICY_PDF.as_uri()}\x1b\\"
            "Backup Recovery Policy (PDF)"
            "\x1b]8;;\x1b\\"
        )

        return (
            f"{answer}\n"
            f"Status evidence: {source}\n"
            f"Policy PDF: {pdf_link}"
        )

    return None
