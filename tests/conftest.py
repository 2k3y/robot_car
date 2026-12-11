import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from db.base import Base

# Импортируем модели, чтобы SQLAlchemy зарегистрировала все таблицы.
from models import (
    Component,
    Car,
    Movement,
    CalibrationPoint
)

from repositories.component_repository import ComponentRepository
from services.component_service import ComponentService


@pytest.fixture
def db_engine():

    # Создаём временную SQLite БД в оперативной памяти.
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    # Создаём все таблицы.
    Base.metadata.create_all(bind=engine)

    yield engine

    # После тестов удаляем таблицы и закрываем соединение.
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def db_session(db_engine):

    TestingSessionLocal = sessionmaker(
        bind=db_engine,
        autoflush=False,
        expire_on_commit=False
    )

    with TestingSessionLocal() as session:
        yield session


@pytest.fixture
def component_service(db_session):

    repository = ComponentRepository(db_session)

    service = ComponentService(repository)

    return service