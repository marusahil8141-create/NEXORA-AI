import os
import sqlite3
import json
import re
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


# =====================================
# DATABASE CONFIGURATION
# =====================================

DB_PATH = Path(__file__).resolve().parents[2] / "nexora.db"
DB_TIMEOUT = 30


# =====================================
# DATABASE CONNECTION
# =====================================

def get_db_connection():

    database_url = os.getenv("DATABASE_URL", "").strip()
    if database_url:
        from app.database.postgres_adapter import connect
        return connect(database_url)

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=DB_TIMEOUT)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


# =====================================
# INITIALIZE DATABASE
# =====================================

def init_db():

    if os.getenv("DATABASE_URL", "").strip():
        conn = get_db_connection()
        try:
            conn.execute("SELECT 1").fetchone()
            required = ("users", "conversations", "messages", "memories", "library_files", "image_billing_accounts", "image_payment_requests", "image_generation_reservations")
            for table in required:
                row = conn.execute("SELECT to_regclass(%s) AS table_name", (f"public.{table}",)).fetchone()
                if not row or not row["table_name"]:
                    raise RuntimeError(f"Required PostgreSQL table is missing: {table}")
            return
        finally:
            conn.close()

    conn = get_db_connection()

    try:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT,
                google_id TEXT UNIQUE,
                is_active INTEGER DEFAULT 1,
                token_version INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                user_id INTEGER REFERENCES users(id)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                sources TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (conversation_id)
                REFERENCES conversations(id)
                ON DELETE CASCADE
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                memory TEXT NOT NULL,
                category TEXT DEFAULT 'general',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                user_id INTEGER REFERENCES users(id),
                UNIQUE(user_id, memory)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS library_files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                stored_filename TEXT NOT NULL UNIQUE,
                file_path TEXT NOT NULL,
                mime_type TEXT,
                file_size INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                user_id INTEGER REFERENCES users(id),
                knowledge_document_id INTEGER
                    REFERENCES knowledge_documents(id)
                    ON DELETE SET NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS learning_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER,
                user_message TEXT NOT NULL,
                assistant_response TEXT,
                learning_type TEXT DEFAULT 'conversation',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                user_id INTEGER REFERENCES users(id),
                FOREIGN KEY (conversation_id)
                REFERENCES conversations(id)
                ON DELETE SET NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message_id INTEGER,
                conversation_id INTEGER,
                rating INTEGER,
                feedback_text TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                user_id INTEGER REFERENCES users(id),
                FOREIGN KEY (message_id)
                REFERENCES messages(id)
                ON DELETE SET NULL,
                FOREIGN KEY (conversation_id)
                REFERENCES conversations(id)
                ON DELETE SET NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS knowledge_documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                source TEXT,
                status TEXT DEFAULT 'pending',
                metadata TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                user_id INTEGER REFERENCES users(id)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS knowledge_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER NOT NULL,
                chunk_index INTEGER NOT NULL,
                content TEXT NOT NULL,
                embedding TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (document_id)
                REFERENCES knowledge_documents(id)
                ON DELETE CASCADE,
                UNIQUE(document_id, chunk_index)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS training_examples (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                input_text TEXT NOT NULL,
                output_text TEXT NOT NULL,
                source TEXT DEFAULT 'manual',
                approved INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                user_id INTEGER REFERENCES users(id)
            )
        """)

        # =====================================
        # SAFE COLUMN MIGRATIONS
        # =====================================

        migrations = {

            "users": {
                "token_version": "INTEGER NOT NULL DEFAULT 0"
            },

            "conversations": {
                "user_id": "INTEGER REFERENCES users(id)"
            },

            "messages": {
                "sources": "TEXT"
            },

            "memories": {
                "category": "TEXT DEFAULT 'general'",
                "updated_at": "TIMESTAMP",
                "user_id": "INTEGER REFERENCES users(id)"
            },

            "library_files": {
                "user_id": "INTEGER REFERENCES users(id)",
                "knowledge_document_id": "INTEGER REFERENCES knowledge_documents(id)"
            },

            "learning_events": {
                "user_id": "INTEGER REFERENCES users(id)"
            },

            "feedback": {
                "user_id": "INTEGER REFERENCES users(id)"
            },

            "knowledge_documents": {
                "user_id": "INTEGER REFERENCES users(id)"
            },

            "training_examples": {
                "user_id": "INTEGER REFERENCES users(id)"
            }
        }

        for table, table_columns in migrations.items():

            existing = {
                row["name"]
                for row in conn.execute(
                    f"PRAGMA table_info({table})"
                ).fetchall()
            }

            for column, definition in table_columns.items():

                if column not in existing:

                    conn.execute(
                        f"ALTER TABLE {table} "
                        f"ADD COLUMN {column} {definition}"
                    )

        conn.execute("""
            UPDATE memories
            SET updated_at = CURRENT_TIMESTAMP
            WHERE updated_at IS NULL
        """)

        # =====================================
        # DATABASE INDEXES
        # =====================================

        indexes = [

            """
            CREATE INDEX IF NOT EXISTS idx_messages_conversation
            ON messages(conversation_id)
            """,

            """
            CREATE INDEX IF NOT EXISTS idx_conversations_user
            ON conversations(user_id)
            """,

            """
            CREATE INDEX IF NOT EXISTS idx_memories_user
            ON memories(user_id)
            """,

            """
            CREATE INDEX IF NOT EXISTS idx_memories_category
            ON memories(category)
            """,

            """
            CREATE INDEX IF NOT EXISTS idx_library_user
            ON library_files(user_id)
            """,

            """
            CREATE INDEX IF NOT EXISTS idx_library_knowledge
            ON library_files(knowledge_document_id)
            """,

            """
            CREATE INDEX IF NOT EXISTS idx_learning_user
            ON learning_events(user_id)
            """,

            """
            CREATE INDEX IF NOT EXISTS idx_feedback_user
            ON feedback(user_id)
            """,

            """
            CREATE INDEX IF NOT EXISTS idx_knowledge_user
            ON knowledge_documents(user_id)
            """,

            """
            CREATE INDEX IF NOT EXISTS idx_training_user
            ON training_examples(user_id)
            """,

            """
            CREATE INDEX IF NOT EXISTS idx_users_email
            ON users(email)
            """
        ]

        for query in indexes:
            conn.execute(query)

        conn.commit()

        print("NEXORA Database Connected Successfully!")

    except Exception:

        conn.rollback()
        raise

    finally:

        conn.close()


# =====================================
# CONVERSATION OWNERSHIP
# =====================================

def user_owns_conversation(conn, chat_id, user_id):

    if user_id is None:
        return False

    row = conn.execute("""
        SELECT id
        FROM conversations
        WHERE id = ? AND user_id = ?
    """, (
        chat_id,
        user_id
    )).fetchone()

    return row is not None


# =====================================
# CHAT HISTORY
# =====================================

def get_chat_history(chat_id, limit=12, user_id=None):

    if user_id is None:
        return []

    conn = get_db_connection()

    try:

        if not user_owns_conversation(
            conn,
            chat_id,
            user_id
        ):
            return []

        rows = conn.execute("""
            SELECT role, content
            FROM messages
            WHERE conversation_id = ?
            ORDER BY id DESC
            LIMIT ?
        """, (
            chat_id,
            limit
        )).fetchall()

        return [
            dict(row)
            for row in reversed(rows)
        ]

    finally:

        conn.close()


# =====================================
# SAVE MESSAGE
# =====================================

def save_message(
    chat_id,
    role,
    content,
    sources=None,
    user_id=None
):

    if user_id is None:
        return None

    conn = get_db_connection()

    try:

        if not user_owns_conversation(
            conn,
            chat_id,
            user_id
        ):
            return None

        sources_json = (
            json.dumps(
                sources,
                ensure_ascii=False
            )
            if sources is not None
            else None
        )

        cursor = conn.execute("""
            INSERT INTO messages (
                conversation_id,
                role,
                content,
                sources
            )
            VALUES (?, ?, ?, ?)
        """, (
            chat_id,
            role,
            content,
            sources_json
        ))

        conn.commit()

        return cursor.lastrowid

    finally:

        conn.close()


# =====================================
# MEMORY FUNCTIONS
# =====================================

def save_memory(
    memory,
    category="general",
    user_id=None
):

    if user_id is None or not memory:
        return None

    memory = memory.strip()
    category = (
        category or "general"
    ).strip() or "general"

    if not memory:
        return None

    conn = get_db_connection()

    try:

        cursor = conn.execute("""
            INSERT OR IGNORE INTO memories (
                memory,
                category,
                user_id
            )
            VALUES (?, ?, ?)
        """, (
            memory,
            category,
            user_id
        ))

        conn.commit()

        return cursor.lastrowid

    finally:

        conn.close()


def get_memories(limit=20, user_id=None):

    if user_id is None:
        return []

    conn = get_db_connection()

    try:

        rows = conn.execute("""
            SELECT memory
            FROM memories
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
        """, (
            user_id,
            limit
        )).fetchall()

        return [
            row["memory"]
            for row in rows
        ]

    finally:

        conn.close()


def get_memory_records(limit=100, user_id=None):

    if user_id is None:
        return []

    conn = get_db_connection()

    try:

        rows = conn.execute("""
            SELECT
                id,
                memory,
                category,
                created_at,
                updated_at
            FROM memories
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
        """, (
            user_id,
            limit
        )).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    finally:

        conn.close()


def delete_memory(memory_id, user_id=None):

    if user_id is None:
        return False

    conn = get_db_connection()

    try:

        cursor = conn.execute("""
            DELETE FROM memories
            WHERE id = ? AND user_id = ?
        """, (
            memory_id,
            user_id
        ))

        conn.commit()

        return cursor.rowcount > 0

    finally:

        conn.close()


def clear_memories(user_id=None):

    if user_id is None:
        return

    conn = get_db_connection()

    try:

        conn.execute("""
            DELETE FROM memories
            WHERE user_id = ?
        """, (user_id,))

        conn.commit()

    finally:

        conn.close()


def get_memories_by_category(
    category,
    user_id=None
):

    if user_id is None:
        return []

    conn = get_db_connection()

    try:

        rows = conn.execute("""
            SELECT memory
            FROM memories
            WHERE category = ?
            AND user_id = ?
            ORDER BY id DESC
        """, (
            category,
            user_id
        )).fetchall()

        return [
            row["memory"]
            for row in rows
        ]

    finally:

        conn.close()


# =====================================
# LIBRARY FUNCTIONS
# =====================================

def save_library_file(
    filename,
    stored_filename,
    file_path,
    mime_type=None,
    file_size=0,
    user_id=None
):

    if user_id is None:
        return None

    conn = get_db_connection()

    try:

        cursor = conn.execute("""
            INSERT INTO library_files (
                filename,
                stored_filename,
                file_path,
                mime_type,
                file_size,
                user_id
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            filename,
            stored_filename,
            str(file_path),
            mime_type,
            file_size,
            user_id
        ))

        conn.commit()

        return cursor.lastrowid

    finally:

        conn.close()


def get_library_files(
    limit=100,
    user_id=None
):

    if user_id is None:
        return []

    conn = get_db_connection()

    try:

        rows = conn.execute("""
            SELECT
                id,
                filename,
                stored_filename,
                mime_type,
                file_size,
                created_at,
                knowledge_document_id
            FROM library_files
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
        """, (
            user_id,
            limit
        )).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    finally:

        conn.close()


def get_library_file(
    file_id,
    user_id=None
):

    if user_id is None:
        return None

    conn = get_db_connection()

    try:

        row = conn.execute("""
            SELECT *
            FROM library_files
            WHERE id = ?
            AND user_id = ?
        """, (
            file_id,
            user_id
        )).fetchone()

        return dict(row) if row else None

    finally:

        conn.close()


# =====================================
# LINK LIBRARY FILE WITH KNOWLEDGE DOC
# =====================================

def link_library_file_to_knowledge(
    file_id,
    document_id,
    user_id
):

    if not file_id or not document_id or not user_id:
        return False

    conn = get_db_connection()

    try:

        cursor = conn.execute("""
            UPDATE library_files

            SET knowledge_document_id = ?

            WHERE id = ?
            AND user_id = ?

            AND EXISTS (
                SELECT 1
                FROM knowledge_documents
                WHERE id = ?
                AND user_id = ?
            )
        """, (
            document_id,
            file_id,
            user_id,
            document_id,
            user_id
        ))

        conn.commit()

        return cursor.rowcount > 0

    except Exception:

        conn.rollback()
        raise

    finally:

        conn.close()


# =====================================
# DELETE LIBRARY + KNOWLEDGE DATA
# =====================================

def delete_library_file(
    file_id,
    user_id=None
):

    if user_id is None:
        return False

    conn = get_db_connection()

    try:

        conn.execute("BEGIN IMMEDIATE")

        file_row = conn.execute("""
            SELECT
                id,
                knowledge_document_id
            FROM library_files
            WHERE id = ?
            AND user_id = ?
        """, (
            file_id,
            user_id
        )).fetchone()

        if file_row is None:

            conn.rollback()
            return False

        document_id = file_row[
            "knowledge_document_id"
        ]

        # DELETE ONLY THE OWNER'S KNOWLEDGE DOCUMENT
        # Knowledge chunks are deleted through ON DELETE CASCADE.

        if document_id is not None:

            conn.execute("""
                DELETE FROM knowledge_documents
                WHERE id = ?
                AND user_id = ?
            """, (
                document_id,
                user_id
            ))

        # DELETE LIBRARY RECORD

        cursor = conn.execute("""
            DELETE FROM library_files
            WHERE id = ?
            AND user_id = ?
        """, (
            file_id,
            user_id
        ))

        if cursor.rowcount != 1:

            conn.rollback()
            return False

        conn.commit()

        return True

    except Exception:

        conn.rollback()
        raise

    finally:

        conn.close()


# =====================================
# LEARNING ENGINE FUNCTIONS
# =====================================

def save_learning_event(
    user_message,
    assistant_response=None,
    conversation_id=None,
    learning_type="conversation",
    user_id=None
):

    if user_id is None or not user_message:
        return None

    user_message = user_message.strip()

    if not user_message:
        return None

    conn = get_db_connection()

    try:

        if conversation_id is not None:

            if not user_owns_conversation(
                conn,
                conversation_id,
                user_id
            ):
                return None

        cursor = conn.execute("""
            INSERT INTO learning_events (
                conversation_id,
                user_message,
                assistant_response,
                learning_type,
                user_id
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            conversation_id,
            user_message,
            assistant_response,
            learning_type,
            user_id
        ))

        conn.commit()

        return cursor.lastrowid

    finally:

        conn.close()


def get_learning_events(
    limit=50,
    user_id=None
):

    if user_id is None:
        return []

    conn = get_db_connection()

    try:

        rows = conn.execute("""
            SELECT *
            FROM learning_events
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
        """, (
            user_id,
            limit
        )).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    finally:

        conn.close()


# =====================================
# FEEDBACK FUNCTIONS
# =====================================

def save_feedback(
    rating=None,
    feedback_text=None,
    message_id=None,
    conversation_id=None,
    user_id=None
):

    if user_id is None:
        return None

    if rating is not None and not 1 <= rating <= 5:
        raise ValueError(
            "Rating must be between 1 and 5."
        )

    conn = get_db_connection()

    try:

        if conversation_id is not None:

            if not user_owns_conversation(
                conn,
                conversation_id,
                user_id
            ):
                return None

        if message_id is not None:

            row = conn.execute("""
                SELECT messages.id
                FROM messages

                JOIN conversations
                  ON conversations.id = messages.conversation_id

                WHERE messages.id = ?
                AND conversations.user_id = ?
            """, (
                message_id,
                user_id
            )).fetchone()

            if row is None:
                return None

        cursor = conn.execute("""
            INSERT INTO feedback (
                message_id,
                conversation_id,
                rating,
                feedback_text,
                user_id
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            message_id,
            conversation_id,
            rating,
            feedback_text,
            user_id
        ))

        conn.commit()

        return cursor.lastrowid

    finally:

        conn.close()


def get_feedback(
    limit=100,
    user_id=None
):

    if user_id is None:
        return []

    conn = get_db_connection()

    try:

        rows = conn.execute("""
            SELECT *
            FROM feedback
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
        """, (
            user_id,
            limit
        )).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    finally:

        conn.close()


# =====================================
# KNOWLEDGE DOCUMENT FUNCTIONS
# =====================================

def save_knowledge_document(
    title,
    source=None,
    status="pending",
    metadata=None,
    user_id=None
):

    if user_id is None:
        return None

    conn = get_db_connection()

    try:

        metadata_json = (
            json.dumps(
                metadata,
                ensure_ascii=False
            )
            if metadata is not None
            else None
        )

        cursor = conn.execute("""
            INSERT INTO knowledge_documents (
                title,
                source,
                status,
                metadata,
                user_id
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            title,
            source,
            status,
            metadata_json,
            user_id
        ))

        conn.commit()

        return cursor.lastrowid

    finally:

        conn.close()


def get_knowledge_documents(
    limit=100,
    user_id=None
):

    if user_id is None:
        return []

    conn = get_db_connection()

    try:

        rows = conn.execute("""
            SELECT *
            FROM knowledge_documents
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
        """, (
            user_id,
            limit
        )).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    finally:

        conn.close()


def save_knowledge_chunks(
    document_id,
    chunks,
    user_id=None
):

    if user_id is None:
        return False

    conn = get_db_connection()

    try:

        document = conn.execute("""
            SELECT id
            FROM knowledge_documents
            WHERE id = ?
            AND user_id = ?
        """, (
            document_id,
            user_id
        )).fetchone()

        if document is None:
            return False

        for index, chunk in enumerate(chunks):

            if not isinstance(chunk, str) or not chunk.strip():
                continue

            conn.execute("""
                INSERT INTO knowledge_chunks (
                    document_id,
                    chunk_index,
                    content
                )
                VALUES (?, ?, ?)
                ON CONFLICT(document_id, chunk_index)
                DO UPDATE SET content = excluded.content
            """, (
                document_id,
                index,
                chunk.strip()
            ))

        conn.commit()

        return True

    except Exception:

        conn.rollback()
        raise

    finally:

        conn.close()


# =====================================
# ATOMIC KNOWLEDGE DOCUMENT + CHUNKS
# =====================================

def save_knowledge_document_with_chunks(
    title,
    chunks,
    source=None,
    status="processed",
    metadata=None,
    user_id=None
):

    if user_id is None:
        raise ValueError("User ID is required.")

    if not isinstance(title, str) or not title.strip():
        raise ValueError("Document title is required.")

    if not isinstance(chunks, (list, tuple)):
        raise ValueError("Chunks must be a list.")

    valid_chunks = [
        chunk.strip()
        for chunk in chunks
        if isinstance(chunk, str) and chunk.strip()
    ]

    if not valid_chunks:
        raise ValueError("No valid knowledge chunks provided.")

    conn = get_db_connection()

    try:

        metadata_json = (
            json.dumps(
                metadata,
                ensure_ascii=False
            )
            if metadata is not None
            else None
        )

        cursor = conn.execute("""
            INSERT INTO knowledge_documents (
                title,
                source,
                status,
                metadata,
                user_id
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            title.strip(),
            source,
            status,
            metadata_json,
            user_id
        ))

        document_id = cursor.lastrowid

        chunk_rows = [
            (document_id, index, chunk)
            for index, chunk in enumerate(valid_chunks)
        ]

        conn.executemany("""
            INSERT INTO knowledge_chunks (
                document_id,
                chunk_index,
                content
            )
            VALUES (?, ?, ?)
        """, chunk_rows)

        conn.commit()

        return document_id

    except Exception:

        conn.rollback()
        raise

    finally:

        conn.close()


# =====================================
# KNOWLEDGE SEARCH
# =====================================

def search_knowledge_chunks(
    query,
    limit=5,
    user_id=None
):

    if not query or not query.strip() or user_id is None:
        return []

    query = query.strip().lower()

    words = re.findall(
        r"\w+",
        query,
        flags=re.UNICODE
    )

    stop_words = {

        "the", "is", "are", "was", "were",
        "what", "which", "who", "where",
        "when", "how", "and", "or", "in",
        "on", "at", "to", "for", "of",
        "with", "from", "about", "this",
        "that", "me", "my",

        "શું", "છે", "અને", "મને", "માં",
        "મારી", "મારું", "મારા", "કે",
        "આ", "તે", "તો", "એક", "વિશે",
        "માહિતી", "સમજાવો", "કરો",
        "કરેલી", "માટે",

        "है", "और", "क्या", "में", "का",
        "की", "के", "मुझे", "यह", "वह"
    }

    keywords = list(dict.fromkeys(
        word
        for word in words
        if len(word) >= 2 and word not in stop_words
    ))

    conn = get_db_connection()

    try:

        rows = conn.execute("""
            SELECT
                kc.id,
                kc.document_id,
                kc.chunk_index,
                kc.content,
                kd.title

            FROM knowledge_chunks kc

            JOIN knowledge_documents kd
              ON kd.id = kc.document_id

            WHERE kd.status = 'processed'
            AND kd.user_id = ?

            ORDER BY kc.id DESC
            LIMIT 2000
        """, (user_id,)).fetchall()

        documents = [
            dict(row)
            for row in rows
        ]

        ranked_results = []

        for item in documents:

            content = item["content"].lower()
            title = item["title"].lower()

            score = 0

            for keyword in keywords:

                if keyword in content:
                    score += 2

                if keyword in title:
                    score += 3

            if query in content:
                score += 10

            if query in title:
                score += 10

            if score > 0:

                item["relevance_score"] = score

                ranked_results.append(item)

        ranked_results.sort(
            key=lambda item: (
                item["relevance_score"],
                item["id"]
            ),
            reverse=True
        )

        return ranked_results[:limit]

    finally:

        conn.close()


# =====================================
# TRAINING DATASET FUNCTIONS
# =====================================

def save_training_example(
    input_text,
    output_text,
    source="manual",
    approved=False,
    user_id=None
):

    if user_id is None:
        return None

    if (
        not isinstance(input_text, str)
        or not isinstance(output_text, str)
        or not input_text.strip()
        or not output_text.strip()
    ):
        return None

    conn = get_db_connection()

    try:

        cursor = conn.execute("""
            INSERT INTO training_examples (
                input_text,
                output_text,
                source,
                approved,
                user_id
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            input_text.strip(),
            output_text.strip(),
            source,
            1 if approved else 0,
            user_id
        ))

        conn.commit()

        return cursor.lastrowid

    finally:

        conn.close()


def get_training_examples(
    approved_only=True,
    limit=500,
    user_id=None
):

    if user_id is None:
        return []

    conn = get_db_connection()

    try:

        if approved_only:

            rows = conn.execute("""
                SELECT *
                FROM training_examples
                WHERE approved = 1
                AND user_id = ?
                ORDER BY id DESC
                LIMIT ?
            """, (
                user_id,
                limit
            )).fetchall()

        else:

            rows = conn.execute("""
                SELECT *
                FROM training_examples
                WHERE user_id = ?
                ORDER BY id DESC
                LIMIT ?
            """, (
                user_id,
                limit
            )).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    finally:

        conn.close()


def approve_training_example(
    example_id,
    user_id=None
):

    if user_id is None:
        return False

    conn = get_db_connection()

    try:

        cursor = conn.execute("""
            UPDATE training_examples
            SET approved = 1
            WHERE id = ?
            AND user_id = ?
        """, (
            example_id,
            user_id
        ))

        conn.commit()

        return cursor.rowcount > 0

    finally:

        conn.close()
