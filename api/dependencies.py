from collections.abc import Generator

from db.repository import Repository
from db.session import get_db_session


def repository_dependency() -> Generator[Repository, None, None]:
    for session in get_db_session():
        yield Repository(session)
