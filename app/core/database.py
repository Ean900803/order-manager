"""資料庫連線、共用查詢工具。交易的 commit 一律由發起流程的 controller 執行。"""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Path, Query
from sqlalchemy import Select, create_engine, event, inspect, update
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import DATABASE_URL

TAIPEI = timezone(timedelta(hours=8))
PAGE_SIZE = 25

is_sqlite = DATABASE_URL.startswith("sqlite")
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if is_sqlite else {},
)
SessionLocal = sessionmaker(engine)

if is_sqlite:

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record) -> None:
        connection.execute("PRAGMA foreign_keys=ON")


class Base(DeclarativeBase):
    pass


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]

# 限制在資料庫 INT 範圍內，超出的網址直接視為格式錯誤
RecordId = Annotated[int, Path(ge=1, le=2**31 - 1)]
PageNumber = Annotated[int, Query(alias="page", ge=1, le=100_000)]


def local_now() -> datetime:
    """台北時間（不帶時區），與原專案 TIME_ZONE = Asia/Taipei 的顯示一致。"""
    return datetime.now(TAIPEI).replace(tzinfo=None, microsecond=0)


def get_or_404[T](session: Session, model: type[T], record_id: int) -> T:
    record = session.get(model, record_id)
    if record is None:
        raise HTTPException(404, "找不到資料")
    return record


def lock_or_404[T](session: Session, model: type[T], record_id: int) -> T:
    """鎖定一筆資料並重新讀取，直到交易結束才釋放。

    用「不改變內容的 UPDATE」取得鎖，SQLite（鎖整個資料庫）與 Postgres（鎖該列）都有效；
    SELECT ... FOR UPDATE 在 SQLite 會被忽略，無法防止同時完成同一張訂單。
    """
    primary_key = inspect(model).primary_key[0]
    session.execute(
        update(model).where(primary_key == record_id).values({primary_key: primary_key}),
        execution_options={"synchronize_session": False},
    )
    record = session.get(model, record_id, populate_existing=True)
    if record is None:
        raise HTTPException(404, "找不到資料")
    return record


@dataclass
class Page:
    items: Sequence[Any]
    number: int
    has_next: bool


def paginate(session: Session, statement: Select, number: int) -> Page:
    """沿用原專案的輕量分頁：多查一筆判斷有無下一頁，不做 COUNT(*)。"""
    offset = (number - 1) * PAGE_SIZE
    rows = session.scalars(statement.offset(offset).limit(PAGE_SIZE + 1)).all()
    return Page(items=rows[:PAGE_SIZE], number=number, has_next=len(rows) > PAGE_SIZE)
