import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "nexora.db"


def columns(conn, table):
    return {
        row["name"]
        for row in conn.execute(
            f"PRAGMA table_info({table})"
        ).fetchall()
    }


def table_exists(conn, table):
    return conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type='table' AND name=?
        """,
        (table,)
    ).fetchone() is not None


def add_user_id(conn, table):
    if not table_exists(conn, table):
        return

    if "user_id" not in columns(conn, table):
        conn.execute(
            f"ALTER TABLE {table} ADD COLUMN user_id INTEGER REFERENCES users(id)"
        )
        print(f"Added user_id to {table}")


def migrate_memories(conn):
    if not table_exists(conn, "memories"):
        return

    old_columns = columns(conn, "memories")

    conn.execute("""
        CREATE TABLE memories_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            memory TEXT NOT NULL,
            category TEXT DEFAULT 'general',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            user_id INTEGER REFERENCES users(id),
            UNIQUE(user_id, memory)
        )
    """)

    def value(name, fallback):
        return name if name in old_columns else fallback

    conn.execute(f"""
        INSERT OR IGNORE INTO memories_new (
            id, memory, category, created_at, updated_at, user_id
        )
        SELECT
            {value('id', 'NULL')},
            {value('memory', "''")},
            {value('category', "'general'")},
            {value('created_at', 'CURRENT_TIMESTAMP')},
            {value('updated_at', 'CURRENT_TIMESTAMP')},
            {value('user_id', 'NULL')}
        FROM memories
    """)

    conn.execute("DROP TABLE memories")
    conn.execute("ALTER TABLE memories_new RENAME TO memories")

    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_memories_user
        ON memories(user_id)
    """)

    print("Memories migrated successfully.")


def migrate():
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}")

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    try:
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("BEGIN")

        if not table_exists(conn, "users"):
            raise RuntimeError("Users table does not exist.")

        # Account-wise memory storage
        migrate_memories(conn)

        # Add ownership columns to personal data tables
        for table in [
            "library_files",
            "learning_events",
            "feedback",
            "knowledge_documents",
            "training_examples",
        ]:
            add_user_id(conn, table)

        # Recover ownership where a conversation identifies the owner
        if table_exists(conn, "learning_events"):
            conn.execute("""
                UPDATE learning_events
                SET user_id = (
                    SELECT user_id
                    FROM conversations
                    WHERE conversations.id = learning_events.conversation_id
                )
                WHERE user_id IS NULL
                  AND conversation_id IS NOT NULL
            """)

        if table_exists(conn, "feedback"):
            conn.execute("""
                UPDATE feedback
                SET user_id = (
                    SELECT user_id
                    FROM conversations
                    WHERE conversations.id = feedback.conversation_id
                )
                WHERE user_id IS NULL
                  AND conversation_id IS NOT NULL
            """)

        # Ownership indexes
        for table in [
            "library_files",
            "learning_events",
            "feedback",
            "knowledge_documents",
            "training_examples",
        ]:
            if table_exists(conn, table):
                conn.execute(
                    f"CREATE INDEX IF NOT EXISTS idx_{table}_user "
                    f"ON {table}(user_id)"
                )

        conn.commit()
        print("\nMigration completed successfully.")

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    migrate()