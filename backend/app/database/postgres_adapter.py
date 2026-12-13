"""Small compatibility adapter for the existing NEXORA SQL layer.

The adapter intentionally supports the SQLite-style SQL constructs currently
used by this project while using PostgreSQL through psycopg 3.
"""
from __future__ import annotations

import re
import sqlite3
from typing import Any

import psycopg
from psycopg.rows import dict_row


_INSERT_RE = re.compile(r"^\s*INSERT\s+INTO\s+([a-zA-Z_][\w]*)", re.I)


def _translate_sql(sql: str) -> tuple[str, bool]:
    sql = sql.strip()
    sql = re.sub(
        r"^BEGIN\s+IMMEDIATE\s*;?$",
        "BEGIN ISOLATION LEVEL SERIALIZABLE",
        sql,
        flags=re.I,
    )

    ignore = bool(re.match(r"^INSERT\s+OR\s+IGNORE\s+INTO\b", sql, re.I))

    if ignore:
        sql = re.sub(
            r"^INSERT\s+OR\s+IGNORE\s+INTO\b",
            "INSERT INTO",
            sql,
            flags=re.I,
        )
        sql = sql.rstrip().rstrip(";") + " ON CONFLICT DO NOTHING"

    # Project SQL uses question marks exclusively as positional placeholders.
    sql = sql.replace("?", "%s")
    return sql, ignore


class CursorCompat:
    def __init__(
        self,
        cursor: Any,
        lastrowid: Any = None,
        buffered_row: Any = None,
    ):
        self._cursor = cursor
        self.lastrowid = lastrowid
        self._buffered_row = buffered_row

    @property
    def rowcount(self):
        return self._cursor.rowcount

    def execute(self, sql: str, params: Any = None):
        translated, ignore = _translate_sql(sql)
        insert = _INSERT_RE.match(translated)

        # INSERT OR IGNORE may target tables without an "id" column.
        add_returning = bool(
            insert
            and not ignore
            and not re.search(r"\bRETURNING\b", translated, re.I)
        )

        if add_returning:
            translated = translated.rstrip().rstrip(";") + " RETURNING id"

        self._buffered_row = None
        self.lastrowid = None

        self._cursor.execute(translated, params or ())

        if add_returning:
            self._buffered_row = self._cursor.fetchone()
            self.lastrowid = (
                self._buffered_row["id"] if self._buffered_row else None
            )

        return self

    def fetchone(self):
        if self._buffered_row is not None:
            row = self._buffered_row
            self._buffered_row = None
            return row
        return self._cursor.fetchone()

    def fetchall(self):
        rows = []

        if self._buffered_row is not None:
            rows.append(self._buffered_row)
            self._buffered_row = None

        rows.extend(self._cursor.fetchall())
        return rows

    def __iter__(self):
        if self._buffered_row is not None:
            yield self._buffered_row
            self._buffered_row = None

        yield from self._cursor


class ConnectionCompat:
    def __init__(self, connection: psycopg.Connection):
        self._connection = connection

    def execute(self, sql: str, params: Any = None) -> CursorCompat:
        translated, ignore = _translate_sql(sql)
        insert = _INSERT_RE.match(translated)

        add_returning = bool(
            insert
            and not ignore
            and not re.search(r"\bRETURNING\b", translated, re.I)
        )

        if add_returning:
            translated = translated.rstrip().rstrip(";") + " RETURNING id"

        try:
            cur = self._connection.cursor()
            cur.execute(translated, params or ())

            generated = None
            buffered = None

            if add_returning:
                buffered = cur.fetchone()
                generated = buffered["id"] if buffered else None

            return CursorCompat(cur, generated, buffered)

        except psycopg.IntegrityError as exc:
            raise sqlite3.IntegrityError(str(exc)) from exc

    def cursor(self):
        return CursorCompat(self._connection.cursor())

    def executemany(self, sql: str, seq_of_params: Any):
        translated, _ = _translate_sql(sql)

        try:
            cur = self._connection.cursor()
            cur.executemany(translated, seq_of_params)
            return CursorCompat(cur)

        except psycopg.IntegrityError as exc:
            raise sqlite3.IntegrityError(str(exc)) from exc

    def commit(self):
        self._connection.commit()

    def rollback(self):
        self._connection.rollback()

    def close(self):
        self._connection.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type:
            self.rollback()
        else:
            self.commit()

        self.close()


def connect(database_url: str) -> ConnectionCompat:
    return ConnectionCompat(
        psycopg.connect(
            database_url,
            row_factory=dict_row,
            connect_timeout=15,
        )
    )