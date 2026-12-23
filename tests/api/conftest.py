import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from devdocs_assistant.api.deps import get_session
from devdocs_assistant.api.main import app
from devdocs_assistant.config import settings
from devdocs_assistant.models import Base

engine = create_engine(settings.test_database_url)
TestingSession = sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture
def session():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestingSession() as db_session:
        yield db_session


@pytest.fixture
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()
