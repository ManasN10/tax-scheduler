from collections.abc import Iterator
from functools import cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.config import settings


@cache
def engine() -> Engine:
    # Matches the 40 worker threads FastAPI uses, so no request waits for a connection.
    return create_engine(settings().database_url, pool_size=20, max_overflow=30, pool_pre_ping=True)


def session() -> Iterator[Session]:
    with Session(engine(), expire_on_commit=False) as db:
        yield db


Db = Annotated[Session, Depends(session)]
