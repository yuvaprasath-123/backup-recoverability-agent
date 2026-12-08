from .backup_tools import get_backup_record

def evaluate_recoverability(backup_id: str):
    record = get_backup_record(backup_id)

    if not record:
        return {
            "backup_id": backup_id,
            "result": "UNKNOWN",
            "reason": "Backup ID was not found."
        }

    failed_checks = []

    if not record["backup_file_available"]:
        failed_checks.append("Backup file is not available")

    if not record["transaction_logs_available"]:
        failed_checks.append("Required transaction logs are missing")

    if not record["encryption_key_available"]:
        failed_checks.append("Encryption key is not available")


    if not record["database_version_compatible"]:
        failed_checks.append("Database version is not compatible")

    if failed_checks:
        return {
            "backup_id": backup_id,
            "result": "NOT_RECOVERABLE",
            "reason": "; ".join(failed_checks)
        }

    return {
        "backup_id": backup_id,
        "result": "RECOVERABLE",
        "reason": "All checks passed. Backup is recoverable."
    }