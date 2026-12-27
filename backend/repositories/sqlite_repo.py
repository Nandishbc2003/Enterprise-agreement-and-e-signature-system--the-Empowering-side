"""SQLite repository used for local development and Streamlit standalone mode.

The same service layer also runs on the SQLAlchemy repository for PostgreSQL.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from pathlib import Path

from backend.domain import now_iso
from backend.schema import INDEXES, TABLES

SQL_TYPES = {"str": "TEXT", "text": "TEXT", "int": "INTEGER", "float": "REAL", "bool": "INTEGER", "dt": "TEXT", "json": "TEXT"}


class SQLiteRepository:
    def __init__(self, path: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.execute("PRAGMA journal_mode = WAL")
        self.lock = threading.RLock()
        self._tx_depth = 0

    @contextmanager
    def transaction(self):
        with self.lock:
            if self._tx_depth == 0:
                self.conn.execute("BEGIN")
            self._tx_depth += 1
            try:
                yield self
                self._tx_depth -= 1
                if self._tx_depth == 0:
                    self.conn.commit()
            except Exception:
                self._tx_depth -= 1
                if self._tx_depth == 0:
                    self.conn.rollback()
                raise

    def create_tables(self) -> None:
        with self.lock:
            for table, columns in TABLES.items():
                definitions = ["id TEXT PRIMARY KEY"]
                foreign_keys = []
                for name, typ, fk, unique in columns:
                    definitions.append(f'"{name}" {SQL_TYPES[typ]}' + (" UNIQUE" if unique else ""))
                    if fk:
                        ref_table, ref_col = fk.split(".")
                        foreign_keys.append(f'FOREIGN KEY ("{name}") REFERENCES "{ref_table}"("{ref_col}") ON DELETE RESTRICT')
                sql = f'CREATE TABLE IF NOT EXISTS "{table}" ({", ".join(definitions + foreign_keys)})'
                self.conn.execute(sql)
            for table, cols in INDEXES:
                index_name = "idx_" + table + "_" + "_".join(cols)
                self.conn.execute(f'CREATE INDEX IF NOT EXISTS "{index_name}" ON "{table}" ({", ".join(chr(34)+c+chr(34) for c in cols)})')
            self.conn.commit()

    def _encode(self, table: str, record: dict) -> dict:
        types = {name: typ for name, typ, fk, unique in TABLES[table]}
        out = {}
        for key, value in record.items():
            if key != "id" and key not in types:
                continue
            if types.get(key) == "json" and value is not None and not isinstance(value, str):
                value = json.dumps(value)
            elif types.get(key) == "bool" and value is not None:
                value = 1 if value else 0
            out[key] = value
        return out

    def _decode(self, table: str, row) -> dict:
        if row is None:
            return None
        types = {name: typ for name, typ, fk, unique in TABLES[table]}
        out = dict(row)
        for key, typ in types.items():
            value = out.get(key)
            if typ == "json" and isinstance(value, str) and value:
                try:
                    out[key] = json.loads(value)
                except Exception:
                    out[key] = value
            elif typ == "bool" and value is not None:
                out[key] = bool(value)
        return out

    def insert(self, table: str, record: dict) -> dict:
        data = dict(record)
        data.setdefault("id", str(uuid.uuid4()))
        data.setdefault("created_at", now_iso())
        data.setdefault("updated_at", data["created_at"])
        if any(name == "row_version" for name, *_ in TABLES[table]):
            data.setdefault("row_version", 1)
        encoded = self._encode(table, data)
        cols = list(encoded.keys())
        sql = f'INSERT INTO "{table}" ({", ".join(chr(34)+c+chr(34) for c in cols)}) VALUES ({", ".join("?" for _ in cols)})'
        with self.lock:
            self.conn.execute(sql, [encoded[c] for c in cols])
            if self._tx_depth == 0:
                self.conn.commit()
        return self.get(table, data["id"], include_deleted=True)

    def get(self, table: str, record_id: str, include_deleted: bool = False):
        if not record_id:
            return None
        with self.lock:
            row = self.conn.execute(f'SELECT * FROM "{table}" WHERE id = ?', (record_id,)).fetchone()
        result = self._decode(table, row)
        if result and not include_deleted and result.get("deleted_at"):
            return None
        return result

    def list(self, table: str, include_deleted: bool = False, order_by: str = "created_at", descending: bool = True, limit=None, offset: int = 0, **where) -> list:
        clauses = []
        params = []
        for key, value in where.items():
            if value is None:
                clauses.append(f'"{key}" IS NULL')
            elif isinstance(value, (list, tuple, set)):
                values = list(value)
                if not values:
                    return []
                clauses.append(f'"{key}" IN ({", ".join("?" for _ in values)})')
                params.extend(values)
            else:
                encoded = self._encode(table, {key: value})[key]
                clauses.append(f'"{key}" = ?')
                params.append(encoded)
        if not include_deleted:
            clauses.append('"deleted_at" IS NULL')
        sql = f'SELECT * FROM "{table}"'
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        if order_by:
            direction = "DESC" if descending else "ASC"
            sql += f' ORDER BY "{order_by}" {direction}'
        if limit is not None:
            sql += " LIMIT ? OFFSET ?"
            params.extend([int(limit), int(offset)])
        with self.lock:
            rows = self.conn.execute(sql, params).fetchall()
        return [self._decode(table, row) for row in rows]

    def first(self, table: str, **where):
        rows = self.list(table, limit=1, **where)
        return rows[0] if rows else None

    def update(self, table: str, record_id: str, changes: dict) -> dict:
        current = self.get(table, record_id, include_deleted=True)
        if not current:
            raise KeyError(f"{table} record not found")
        data = dict(changes)
        data["updated_at"] = now_iso()
        if "row_version" in current and "row_version" not in data:
            data["row_version"] = int(current.get("row_version") or 1) + 1
        encoded = self._encode(table, data)
        assignments = ", ".join(f'"{key}" = ?' for key in encoded)
        with self.lock:
            self.conn.execute(f'UPDATE "{table}" SET {assignments} WHERE id = ?', [*encoded.values(), record_id])
            if self._tx_depth == 0:
                self.conn.commit()
        return self.get(table, record_id, include_deleted=True)

    def count(self, table: str, **where) -> int:
        return len(self.list(table, **where))
