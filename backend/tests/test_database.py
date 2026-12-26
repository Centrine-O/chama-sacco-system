from pathlib import Path

import pytest
from sqlalchemy import Column, ForeignKey, Integer, MetaData, Table, insert
from sqlalchemy.exc import IntegrityError

from app.core.database import create_sqlite_engine


def test_rejects_a_record_linked_to_a_missing_parent(tmp_path: Path) -> None:
    metadata = MetaData()
    Table("parent", metadata, Column("id", Integer, primary_key=True))
    child = Table(
        "child",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("parent_id", ForeignKey("parent.id"), nullable=False),
    )
    engine = create_sqlite_engine(f"sqlite:///{tmp_path / 'test.db'}")
    metadata.create_all(engine)

    with pytest.raises(IntegrityError, match="FOREIGN KEY"):
        with engine.begin() as connection:
            connection.execute(insert(child).values(id=1, parent_id=999))

    engine.dispose()
