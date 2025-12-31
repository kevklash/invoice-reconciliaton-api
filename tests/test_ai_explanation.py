import pytest
from httpx import AsyncClient

from tests.conftest import MockAIClient


@pytest.fixture
async def setup_explain_data(client: AsyncClient, tenant_id: str):
    """Set up test data for explanation tests."""
    # Create invoice
    invoice_response = await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={
            "amount": "150.00",
            "invoice_date": "2024-01-15",
            "description": "Consulting services",
            "invoice_number": "INV-2024-001",
        },
    )
    invoice_id = invoice_response.json()["id"]

    # Create bank transaction
    await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={
            "transactions": [
                {
                    "posted_at": "2024-01-16T10:00:00",
                    "amount": "150.00",
                    "description": "Payment for consulting",
                    "external_id": "TXN-EXP001",
                }
            ]
        },
        headers={"Idempotency-Key": "explain-test-001"},
    )

    # Get transaction ID
    transactions = (await client.get(f"/tenants/{tenant_id}/bank-transactions")).json()
    transaction_id = transactions[0]["id"]

    return {
        "tenant_id": tenant_id,
        "invoice_id": invoice_id,
        "transaction_id": transaction_id,
    }


@pytest.mark.asyncio
async def test_explain_reconciliation_with_mock_ai(
    client_with_mock_ai: AsyncClient, mock_ai_client: MockAIClient
):
    """Test AI explanation endpoint with mocked AI."""
    # Create tenant
    tenant_response = await client_with_mock_ai.post(
        "/tenants", json={"name": "Test Tenant"}
    )
    tenant_id = tenant_response.json()["id"]

    # Create invoice
    invoice_response = await client_with_mock_ai.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "100.00", "description": "Test invoice"},
    )
    invoice_id = invoice_response.json()["id"]

    # Create transaction
    await client_with_mock_ai.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={
            "transactions": [
                {
                    "posted_at": "2024-01-15T10:00:00",
                    "amount": "100.00",
                    "external_id": "TXN-AI-001",
                }
            ]
        },
        headers={"Idempotency-Key": "ai-test-001"},
    )
    transactions = (
        await client_with_mock_ai.get(f"/tenants/{tenant_id}/bank-transactions")
    ).json()
    transaction_id = transactions[0]["id"]

    # Get explanation
    response = await client_with_mock_ai.get(
        f"/tenants/{tenant_id}/reconcile/explain",
        params={"invoice_id": invoice_id, "transaction_id": transaction_id},
    )
    assert response.status_code == 200
    data = response.json()

    assert "text" in data
    assert data["source"] == "ai"
    assert data["invoice_id"] == invoice_id
    assert data["transaction_id"] == transaction_id
    assert "score" in data
    assert mock_ai_client.call_count == 1


@pytest.mark.asyncio
async def test_explain_reconciliation_fallback(client: AsyncClient, tenant_id: str):
    """Test fallback explanation when AI is not configured."""
    # Create invoice
    invoice_response = await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "200.00", "invoice_date": "2024-01-20"},
    )
    invoice_id = invoice_response.json()["id"]

    # Create transaction
    await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={
            "transactions": [
                {
                    "posted_at": "2024-01-21T10:00:00",
                    "amount": "200.00",
                    "external_id": "TXN-FB-001",
                }
            ]
        },
        headers={"Idempotency-Key": "fallback-test-001"},
    )
    transactions = (
        await client.get(f"/tenants/{tenant_id}/bank-transactions")
    ).json()
    transaction_id = transactions[0]["id"]

    # Get explanation (should use fallback since no AI key)
    response = await client.get(
        f"/tenants/{tenant_id}/reconcile/explain",
        params={"invoice_id": invoice_id, "transaction_id": transaction_id},
    )
    assert response.status_code == 200
    data = response.json()

    assert "text" in data
    assert data["source"] == "fallback"
    assert len(data["text"]) > 0


@pytest.mark.asyncio
async def test_explain_reconciliation_ai_failure_fallback(
    client_with_mock_ai: AsyncClient, mock_ai_client: MockAIClient
):
    """Test that AI failure falls back to deterministic explanation."""
    mock_ai_client.should_fail = True

    # Create tenant
    tenant_response = await client_with_mock_ai.post(
        "/tenants", json={"name": "Test Tenant"}
    )
    tenant_id = tenant_response.json()["id"]

    # Create invoice
    invoice_response = await client_with_mock_ai.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "100.00"},
    )
    invoice_id = invoice_response.json()["id"]

    # Create transaction
    await client_with_mock_ai.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={
            "transactions": [
                {
                    "posted_at": "2024-01-15T10:00:00",
                    "amount": "100.00",
                    "external_id": "TXN-FAIL-001",
                }
            ]
        },
        headers={"Idempotency-Key": "ai-fail-test-001"},
    )
    transactions = (
        await client_with_mock_ai.get(f"/tenants/{tenant_id}/bank-transactions")
    ).json()
    transaction_id = transactions[0]["id"]

    # Get explanation (AI should fail, fallback used)
    response = await client_with_mock_ai.get(
        f"/tenants/{tenant_id}/reconcile/explain",
        params={"invoice_id": invoice_id, "transaction_id": transaction_id},
    )
    assert response.status_code == 200
    data = response.json()

    assert data["source"] == "fallback"
    assert mock_ai_client.call_count == 1  # AI was tried


@pytest.mark.asyncio
async def test_explain_invoice_not_found(client: AsyncClient, tenant_id: str):
    """Test explanation with non-existent invoice."""
    fake_invoice_id = "00000000-0000-0000-0000-000000000000"
    fake_transaction_id = "00000000-0000-0000-0000-000000000001"

    response = await client.get(
        f"/tenants/{tenant_id}/reconcile/explain",
        params={"invoice_id": fake_invoice_id, "transaction_id": fake_transaction_id},
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_explain_transaction_not_found(client: AsyncClient, tenant_id: str):
    """Test explanation with non-existent transaction."""
    # Create invoice
    invoice_response = await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "100.00"},
    )
    invoice_id = invoice_response.json()["id"]

    fake_transaction_id = "00000000-0000-0000-0000-000000000000"

    response = await client.get(
        f"/tenants/{tenant_id}/reconcile/explain",
        params={"invoice_id": invoice_id, "transaction_id": fake_transaction_id},
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_explanation_contains_score_breakdown(client: AsyncClient, tenant_id: str):
    """Test that explanation includes match score."""
    # Create invoice
    invoice_response = await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "500.00", "invoice_date": "2024-01-15"},
    )
    invoice_id = invoice_response.json()["id"]

    # Create transaction
    await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={
            "transactions": [
                {
                    "posted_at": "2024-01-16T10:00:00",
                    "amount": "500.00",
                    "external_id": "TXN-SCORE-001",
                }
            ]
        },
        headers={"Idempotency-Key": "score-test-001"},
    )
    transactions = (
        await client.get(f"/tenants/{tenant_id}/bank-transactions")
    ).json()
    transaction_id = transactions[0]["id"]

    response = await client.get(
        f"/tenants/{tenant_id}/reconcile/explain",
        params={"invoice_id": invoice_id, "transaction_id": transaction_id},
    )
    assert response.status_code == 200
    data = response.json()

    assert "score" in data
    assert 0 <= data["score"] <= 1
    assert data["confidence"] in ["high", "medium", "low"]
