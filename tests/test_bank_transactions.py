from datetime import datetime

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_import_bank_transactions(client: AsyncClient, tenant_id: str):
    """Test importing bank transactions."""
    transactions = [
        {
            "posted_at": "2024-01-15T10:00:00",
            "amount": "100.50",
            "external_id": "TXN-001",
            "description": "Payment received",
        },
        {
            "posted_at": "2024-01-16T14:30:00",
            "amount": "250.00",
            "external_id": "TXN-002",
            "description": "Wire transfer",
        },
    ]

    response = await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={"transactions": transactions},
        headers={"Idempotency-Key": "import-001"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["created"] == 2
    assert data["skipped"] == 0
    assert len(data["transactions"]) == 2


@pytest.mark.asyncio
async def test_import_idempotency_same_payload(client: AsyncClient, tenant_id: str):
    """Test that importing with same idempotency key and payload returns cached response."""
    transactions = [
        {
            "posted_at": "2024-01-15T10:00:00",
            "amount": "100.50",
            "external_id": "TXN-003",
        },
    ]
    idempotency_key = "import-002"

    # First import
    response1 = await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={"transactions": transactions},
        headers={"Idempotency-Key": idempotency_key},
    )
    assert response1.status_code == 201
    data1 = response1.json()
    assert data1["created"] == 1

    # Second import with same key and payload
    response2 = await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={"transactions": transactions},
        headers={"Idempotency-Key": idempotency_key},
    )
    assert response2.status_code == 201
    data2 = response2.json()
    assert data2["created"] == 1  # Returns cached result
    assert data2["skipped"] == 0


@pytest.mark.asyncio
async def test_import_idempotency_different_payload(client: AsyncClient, tenant_id: str):
    """Test that importing with same idempotency key but different payload returns 409."""
    transactions1 = [
        {
            "posted_at": "2024-01-15T10:00:00",
            "amount": "100.50",
            "external_id": "TXN-004",
        },
    ]
    transactions2 = [
        {
            "posted_at": "2024-01-15T10:00:00",
            "amount": "200.00",  # Different amount
            "external_id": "TXN-005",
        },
    ]
    idempotency_key = "import-003"

    # First import
    response1 = await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={"transactions": transactions1},
        headers={"Idempotency-Key": idempotency_key},
    )
    assert response1.status_code == 201

    # Second import with same key but different payload
    response2 = await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={"transactions": transactions2},
        headers={"Idempotency-Key": idempotency_key},
    )
    assert response2.status_code == 409
    assert "conflict" in response2.json()["detail"].lower()


@pytest.mark.asyncio
async def test_import_skips_duplicate_external_id(client: AsyncClient, tenant_id: str):
    """Test that import skips transactions with duplicate external_id."""
    transactions1 = [
        {
            "posted_at": "2024-01-15T10:00:00",
            "amount": "100.50",
            "external_id": "TXN-006",
        },
    ]
    transactions2 = [
        {
            "posted_at": "2024-01-16T10:00:00",
            "amount": "200.00",
            "external_id": "TXN-006",  # Same external_id
        },
        {
            "posted_at": "2024-01-17T10:00:00",
            "amount": "300.00",
            "external_id": "TXN-007",  # New external_id
        },
    ]

    # First import
    response1 = await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={"transactions": transactions1},
        headers={"Idempotency-Key": "import-004"},
    )
    assert response1.status_code == 201
    assert response1.json()["created"] == 1

    # Second import with one duplicate
    response2 = await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={"transactions": transactions2},
        headers={"Idempotency-Key": "import-005"},
    )
    assert response2.status_code == 201
    data = response2.json()
    assert data["created"] == 1  # Only TXN-007 created
    assert data["skipped"] == 1  # TXN-006 skipped


@pytest.mark.asyncio
async def test_import_requires_idempotency_key(client: AsyncClient, tenant_id: str):
    """Test that import requires an idempotency key header."""
    transactions = [
        {
            "posted_at": "2024-01-15T10:00:00",
            "amount": "100.50",
        },
    ]

    response = await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={"transactions": transactions},
        # No idempotency key header
    )
    assert response.status_code == 422  # Validation error


@pytest.mark.asyncio
async def test_list_bank_transactions(client: AsyncClient, tenant_id: str):
    """Test listing bank transactions."""
    transactions = [
        {
            "posted_at": "2024-01-15T10:00:00",
            "amount": "100.50",
            "external_id": "TXN-008",
        },
        {
            "posted_at": "2024-01-16T14:30:00",
            "amount": "250.00",
            "external_id": "TXN-009",
        },
    ]

    await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={"transactions": transactions},
        headers={"Idempotency-Key": "import-006"},
    )

    response = await client.get(f"/tenants/{tenant_id}/bank-transactions")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2


@pytest.mark.asyncio
async def test_list_bank_transactions_with_filters(client: AsyncClient, tenant_id: str):
    """Test listing bank transactions with filters."""
    transactions = [
        {"posted_at": "2024-01-15T10:00:00", "amount": "50.00", "external_id": "TXN-010"},
        {"posted_at": "2024-01-20T10:00:00", "amount": "100.00", "external_id": "TXN-011"},
        {"posted_at": "2024-01-25T10:00:00", "amount": "150.00", "external_id": "TXN-012"},
    ]

    await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={"transactions": transactions},
        headers={"Idempotency-Key": "import-007"},
    )

    # Filter by amount range
    response = await client.get(
        f"/tenants/{tenant_id}/bank-transactions",
        params={"amount_min": "75", "amount_max": "125"},
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["amount"] == "100.00"


@pytest.mark.asyncio
async def test_bank_transaction_tenant_isolation(client: AsyncClient):
    """Test that bank transactions are isolated between tenants."""
    # Create two tenants
    tenant1_response = await client.post("/tenants", json={"name": "Tenant 1"})
    tenant2_response = await client.post("/tenants", json={"name": "Tenant 2"})
    tenant1_id = tenant1_response.json()["id"]
    tenant2_id = tenant2_response.json()["id"]

    # Import transaction for tenant 1
    await client.post(
        f"/tenants/{tenant1_id}/bank-transactions/import",
        json={
            "transactions": [
                {"posted_at": "2024-01-15T10:00:00", "amount": "100.50"},
            ]
        },
        headers={"Idempotency-Key": "import-tenant1"},
    )

    # Verify tenant 2 has no transactions
    response = await client.get(f"/tenants/{tenant2_id}/bank-transactions")
    assert response.status_code == 200
    assert len(response.json()) == 0

    # Verify tenant 1 has one transaction
    response = await client.get(f"/tenants/{tenant1_id}/bank-transactions")
    assert response.status_code == 200
    assert len(response.json()) == 1
