"""SQLAlchemy repository with the same interface as the SQLite repository."""
from __future__ import annotations

import uuid
from contextlib import contextmanager
from datetime import datetime

from backend.domain import now_iso, parse_dt
from backend.schema import TABLES


class SQLAlchemyRepository:
    def __init__(self, session_factory):
        self.session_factory = session_factory
        self.session = session_factory()
        self._tx_depth = 0
        from backend.database import Base
        from backend.models import core  # noqa: F401
        self.tables = Base.metadata.tables

    @contextmanager
    def transaction(self):
        self._tx_depth += 1
        try:
            yield self
            self._tx_depth -= 1
            if self._tx_depth == 0:
                self.session.commit()
        except Exception:
            self._tx_depth -= 1
            if self._tx_depth == 0:
                self.session.rollback()
            raise

    def create_tables(self) -> None:
        from backend.database import Base
        Base.metadata.create_all(self.session.get_bind())

    def _encode(self, table: str, record: dict) -> dict:
        types = {name: typ for name, typ, fk, unique in TABLES[table]}
        out = {}
        for key, value in record.items():
            if key != "id" and key not in types:
                continue
            if types.get(key) == "dt" and isinstance(value, str) and value:
                value = parse_dt(value)
            out[key] = value
        return out

    def _decode(self, table: str, row) -> dict:
        if row is None:
            return None
        data = dict(row._mapping) if hasattr(row, "_mapping") else dict(row)
        for key, value in list(data.items()):
            if isinstance(value, datetime):
                data[key] = value.isoformat()
        return data

    def insert(self, table: str, record: dict) -> dict:
        from sqlalchemy import insert as sa_insert
        data = dict(record)
        data.setdefault("id", str(uuid.uuid4()))
        data.setdefault("created_at", now_iso())
        data.setdefault("updated_at", data["created_at"])
        if any(name == "row_version" for name, *_ in TABLES[table]):
            data.setdefault("row_version", 1)
        self.session.execute(sa_insert(self.tables[table]).values(**self._encode(table, data)))
        if self._tx_depth == 0:
            self.session.commit()
        return self.get(table, data["id"], include_deleted=True)

    def get(self, table: str, record_id: str, include_deleted: bool = False):
        from sqlalchemy import select
        if not record_id:
            return None
        tbl = self.tables[table]
        row = self.session.execute(select(tbl).where(tbl.c.id == record_id)).first()
        result = self._decode(table, row)
        if result and not include_deleted and result.get("deleted_at"):
            return None
        return result

    def list(self, table: str, include_deleted: bool = False, order_by: str = "created_at", descending: bool = True, limit=None, offset: int = 0, **where) -> list:
        from sqlalchemy import select
        tbl = self.tables[table]
        stmt = select(tbl)
        encoded = self._encode(table, where)
        for key, value in encoded.items():
            column = tbl.c[key]
            if value is None:
                stmt = stmt.where(column.is_(None))
            elif isinstance(value, (list, tuple, set)):
                stmt = stmt.where(column.in_(list(value)))
            else:
                stmt = stmt.where(column == value)
        if not include_deleted:
            stmt = stmt.where(tbl.c.deleted_at.is_(None))
        if order_by and order_by in tbl.c:
            stmt = stmt.order_by(tbl.c[order_by].desc() if descending else tbl.c[order_by].asc())
        if limit is not None:
            stmt = stmt.limit(int(limit)).offset(int(offset))
        rows = self.session.execute(stmt).all()
        return [self._decode(table, row) for row in rows]

    def first(self, table: str, **where):
        rows = self.list(table, limit=1, **where)
        return rows[0] if rows else None

    def update(self, table: str, record_id: str, changes: dict) -> dict:
        from sqlalchemy import update as sa_update
        current = self.get(table, record_id, include_deleted=True)
        if not current:
            raise KeyError(f"{table} record not found")
        data = dict(changes)
        data["updated_at"] = now_iso()
        if "row_version" in current and "row_version" not in data:
            data["row_version"] = int(current.get("row_version") or 1) + 1
        tbl = self.tables[table]
        self.session.execute(sa_update(tbl).where(tbl.c.id == record_id).values(**self._encode(table, data)))
        if self._tx_depth == 0:
            self.session.commit()
        return self.get(table, record_id, include_deleted=True)

    def count(self, table: str, **where) -> int:
        return len(self.list(table, **where))
