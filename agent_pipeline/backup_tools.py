import os

import oracledb


EXPECTED_USER = "BACKUP_RECOVERY"
EXPECTED_CONTAINER = "FREEPDB1"


def load_backup_records():
    for name in ("IAT_BACKUP_USER", "IAT_BACKUP_PASSWORD", "IAT_BACKUP_DSN"):
        if not os.environ.get(name):
            raise RuntimeError(f"Missing environment variable: {name}")

    database_user = os.environ["IAT_BACKUP_USER"].strip()
    if database_user.upper() != EXPECTED_USER:
        raise RuntimeError(f"Use the {EXPECTED_USER} database user.")

    records = {}
    with oracledb.connect(
        user=database_user,
        password=os.environ["IAT_BACKUP_PASSWORD"],
        dsn=os.environ["IAT_BACKUP_DSN"],
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT USER, SYS_CONTEXT('USERENV', 'CON_NAME') FROM dual"
            )
            user, container = cursor.fetchone()
            if user.upper() != EXPECTED_USER or container.upper() != EXPECTED_CONTAINER:
                raise RuntimeError(
                    f"Expected {EXPECTED_USER} in {EXPECTED_CONTAINER}; "
                    f"connected to {user} in {container}."
                )

            cursor.execute("""
                SELECT
                    backup_id,
                    backup_file_available,
                    transaction_logs_available,
                    encryption_key_available,
                    database_version_compatible
                FROM BACKUP_RECOVERY_RECORDS
            """)
            for row in cursor.fetchall():
                records[row[0]] = {
                    "backup_file_available": bool(row[1]),
                    "transaction_logs_available": bool(row[2]),
                    "encryption_key_available": bool(row[3]),
                    "database_version_compatible": bool(row[4]),
                }

    return records


def get_backup_record(backup_id: str):
    return load_backup_records().get(backup_id)


def check_backup_file(backup_id: str):
    record = get_backup_record(backup_id)
    if not record:
        return {"backup_id": backup_id, "status": "NOT_FOUND"}
    return {
        "backup_id": backup_id,
        "backup_file_available": record["backup_file_available"],
    }


def check_transaction_logs(backup_id: str):
    record = get_backup_record(backup_id)
    if not record:
        return {"backup_id": backup_id, "status": "NOT_FOUND"}
    return {
        "backup_id": backup_id,
        "transaction_logs_available": record["transaction_logs_available"],
    }


def check_encryption_key(backup_id: str):
    record = get_backup_record(backup_id)
    if not record:
        return {"backup_id": backup_id, "status": "NOT_FOUND"}
    return {
        "backup_id": backup_id,
        "encryption_key_available": record["encryption_key_available"],
    }


def check_database_version(backup_id: str):
    record = get_backup_record(backup_id)
    if not record:
        return {"backup_id": backup_id, "status": "NOT_FOUND"}
    return {
        "backup_id": backup_id,
        "database_version_compatible": record["database_version_compatible"],
    }