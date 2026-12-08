import os

import oracledb


EXPECTED_USER = "BACKUP_RECOVERY"
EXPECTED_CONTAINER = "FREEPDB1"
TABLE_NAME = "BACKUP_KNOWLEDGE_EMBEDDINGS"

REQUIRED_COLUMNS = {
    "ID",
    "TEXT",
    "PRESERVED_ORIGINAL_TEXT",
    "EMBEDDING",
    "METADATA",
    "CREATED_AT",
}


def main():
    required_environment_variables = (
        "IAT_BACKUP_USER",
        "IAT_BACKUP_PASSWORD",
        "IAT_BACKUP_DSN",
    )

    for name in required_environment_variables:
        if not os.environ.get(name):
            raise RuntimeError(f"Missing environment variable: {name}")

    database_user = os.environ["IAT_BACKUP_USER"].strip()

    if database_user.upper() != EXPECTED_USER:
        raise RuntimeError(f"Use the {EXPECTED_USER} database user.")

    with oracledb.connect(
        user=database_user,
        password=os.environ["IAT_BACKUP_PASSWORD"],
        dsn=os.environ["IAT_BACKUP_DSN"],
    ) as connection:
        with connection.cursor() as cursor:
            # Confirm which user and database container Python connected to.
            cursor.execute(
                "SELECT USER, SYS_CONTEXT('USERENV', 'CON_NAME') FROM dual"
            )
            user, container = cursor.fetchone()

            print("Python database session:", user, container)

            if (
                user.upper() != EXPECTED_USER
                or container.upper() != EXPECTED_CONTAINER
            ):
                raise RuntimeError(
                    f"Expected {EXPECTED_USER} in {EXPECTED_CONTAINER}; "
                    f"connected to {user} in {container}."
                )

            
            cursor.execute(
                "SELECT COUNT(*) FROM user_tables WHERE table_name = :name",
                name=TABLE_NAME,
            )
            table_exists = cursor.fetchone()[0] > 0

            if table_exists:
                print("Table already exists; leaving it unchanged.")
            else:
                cursor.execute("""
                    CREATE TABLE BACKUP_KNOWLEDGE_EMBEDDINGS (
                        id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                        text CLOB NOT NULL,
                        preserved_original_text CLOB,
                        embedding VECTOR(1024, FLOAT32) NOT NULL,
                        metadata CLOB NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        CONSTRAINT backup_knowledge_metadata_json
                            CHECK (metadata IS JSON)
                    )
                """)
                print("Created table:", TABLE_NAME)

            # Confirm that all required columns are present.
            cursor.execute(
                "SELECT column_name FROM user_tab_columns "
                "WHERE table_name = :name",
                name=TABLE_NAME,
            )
            columns = {row[0] for row in cursor.fetchall()}

            missing_columns = REQUIRED_COLUMNS - columns
            if missing_columns:
                missing = ", ".join(sorted(missing_columns))
                raise RuntimeError(f"The table is missing columns: {missing}")

            print("Table is ready for ingestion.")


if __name__ == "__main__":
    main()