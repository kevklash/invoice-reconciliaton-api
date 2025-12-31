import asyncio
from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.dependencies import (
    get_ai_explanation_service,
    get_db_session,
    get_bank_transaction_repository,
    get_invoice_repository,
    get_reconciliation_engine,
)
from app.infrastructure.ai.base import AIClient, AIError, Explanation, MatchContext
from app.infrastructure.database.models import Base
from app.main import app
from app.services.ai_explanation_service import AIExplanationService

# Use in-memory SQLite for tests
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(scope="session")
def event_loop():
    """Create an event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="function")
async def test_engine():
    """Create a test database engine."""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture(scope="function")
async def test_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """Create a test database session."""
    async_session_factory = async_sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with async_session_factory() as session:
        yield session


@pytest.fixture(scope="function")
async def client(test_engine) -> AsyncGenerator[AsyncClient, None]:
    """Create a test client with overridden dependencies."""
    async_session_factory = async_sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )

    async def override_get_db_session() -> AsyncGenerator[AsyncSession, None]:
        async with async_session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db_session] = override_get_db_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client

    app.dependency_overrides.clear()


class MockAIClient(AIClient):
    """Mock AI client for testing."""

    def __init__(self):
        self.call_count = 0
        self.should_fail = False

    async def generate_explanation(self, context: MatchContext) -> Explanation:
        self.call_count += 1
        if self.should_fail:
            raise AIError("Mock AI failure")

        return Explanation(
            text=f"Mock explanation for match with score {context.match_score:.2f}",
            confidence="high" if context.match_score > 0.7 else "medium",
            source="ai",
        )


@pytest.fixture
def mock_ai_client():
    """Create a mock AI client."""
    return MockAIClient()


@pytest.fixture
async def client_with_mock_ai(
    test_engine, mock_ai_client
) -> AsyncGenerator[AsyncClient, None]:
    """Create a test client with mocked AI."""
    async_session_factory = async_sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )

    async def override_get_db_session() -> AsyncGenerator[AsyncSession, None]:
        async with async_session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    def override_get_ai_explanation_service() -> AIExplanationService:
        return AIExplanationService(
            get_invoice_repository(),
            get_bank_transaction_repository(),
            get_reconciliation_engine(),
            mock_ai_client,  # Use the mock client
        )

    app.dependency_overrides[get_db_session] = override_get_db_session
    app.dependency_overrides[get_ai_explanation_service] = override_get_ai_explanation_service

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client

    app.dependency_overrides.clear()


@pytest.fixture
async def tenant_id(client: AsyncClient) -> str:
    """Create a test tenant and return its ID."""
    response = await client.post("/tenants", json={"name": "Test Tenant"})
    assert response.status_code == 201
    return response.json()["id"]
