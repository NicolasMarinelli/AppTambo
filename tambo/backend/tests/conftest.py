import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.models.enums import SequenceName
from app.models.sequence_counter import SequenceCounter

# SQLite in-memory for fast, isolated unit tests of the sequence/business logic.
# The FOR UPDATE lock is a no-op on SQLite but the increment logic itself is
# what's under test here (Postgres row-locking is exercised via manual/integration testing).
engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture()
def db_session():
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        for name in SequenceName:
            session.add(SequenceCounter(nombre=name, ultimo_valor=0))
        session.commit()
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


# --- Tests de API (TestClient) -------------------------------------------
# StaticPool: SQLite en memoria crea una base por conexión; TestClient corre
# los endpoints en otro hilo, así que hace falta compartir una única conexión.
@pytest.fixture()
def api_session_factory():
    from sqlalchemy.pool import StaticPool

    api_engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=api_engine)
    factory = sessionmaker(autocommit=False, autoflush=False, bind=api_engine)
    with factory() as session:
        for name in SequenceName:
            session.add(SequenceCounter(nombre=name, ultimo_valor=0))
        session.commit()
    yield factory
    Base.metadata.drop_all(bind=api_engine)


@pytest.fixture()
def client(api_session_factory):
    from fastapi.testclient import TestClient

    from app.api.deps import get_current_user
    from app.core.database import get_db
    from app.main import app
    from app.models.enums import UserRole
    from app.models.user import User

    def override_get_db():
        db = api_session_factory()
        try:
            yield db
        finally:
            db.close()

    fake_admin = User(id=1, username="test-admin", password_hash="x", role=UserRole.admin, is_active=True)
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: fake_admin
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
