"""Tests for edge cases and error handling."""

import pytest
from httpx import AsyncClient


# --- Health Endpoint ---

@pytest.mark.asyncio
async def test_health_endpoint(client: AsyncClient):
    """Test the health check endpoint."""
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


# --- Empty/No Data Cases ---

@pytest.mark.asyncio
async def test_import_empty_transactions(client: AsyncClient, tenant_id: str):
    """Test importing an empty list of transactions."""
    response = await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={"transactions": []},
        headers={"Idempotency-Key": "empty-import-001"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["created"] == 0
    assert data["skipped"] == 0
    assert data["transactions"] == []


@pytest.mark.asyncio
async def test_reconciliation_with_no_invoices(client: AsyncClient, tenant_id: str):
    """Test reconciliation when there are no invoices."""
    # Import some transactions but no invoices
    await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={
            "transactions": [
                {
                    "posted_at": "2024-01-15T10:00:00",
                    "amount": "100.00",
                    "external_id": "TXN-NO-INV-001",
                }
            ]
        },
        headers={"Idempotency-Key": "no-invoices-test"},
    )

    response = await client.post(
        f"/tenants/{tenant_id}/reconcile",
        json={"score_threshold": 0.1},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total_candidates"] == 0
    assert data["matches"] == []


@pytest.mark.asyncio
async def test_reconciliation_with_no_transactions(client: AsyncClient, tenant_id: str):
    """Test reconciliation when there are no bank transactions."""
    # Create invoices but no transactions
    await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "100.00"},
    )

    response = await client.post(
        f"/tenants/{tenant_id}/reconcile",
        json={"score_threshold": 0.1},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total_candidates"] == 0
    assert data["matches"] == []


@pytest.mark.asyncio
async def test_reconciliation_with_no_data(client: AsyncClient, tenant_id: str):
    """Test reconciliation when there are no invoices or transactions."""
    response = await client.post(
        f"/tenants/{tenant_id}/reconcile",
        json={"score_threshold": 0.1},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total_candidates"] == 0
    assert data["matches"] == []


@pytest.mark.asyncio
async def test_list_invoices_empty(client: AsyncClient, tenant_id: str):
    """Test listing invoices when there are none."""
    response = await client.get(f"/tenants/{tenant_id}/invoices")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 0
    assert data["items"] == []


@pytest.mark.asyncio
async def test_list_transactions_empty(client: AsyncClient, tenant_id: str):
    """Test listing transactions when there are none."""
    response = await client.get(f"/tenants/{tenant_id}/bank-transactions")
    assert response.status_code == 200
    data = response.json()
    assert data == []


@pytest.mark.asyncio
async def test_list_matches_empty(client: AsyncClient, tenant_id: str):
    """Test listing matches when there are none."""
    response = await client.get(f"/tenants/{tenant_id}/matches")
    assert response.status_code == 200
    data = response.json()
    assert data == []


# --- Currency Mismatch ---

@pytest.mark.asyncio
async def test_reconciliation_currency_mismatch(client: AsyncClient, tenant_id: str):
    """Test that different currencies don't match."""
    # Create USD invoice
    await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "100.00", "currency": "USD", "invoice_date": "2024-01-15"},
    )

    # Import EUR transaction with same amount
    await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={
            "transactions": [
                {
                    "posted_at": "2024-01-15T10:00:00",
                    "amount": "100.00",
                    "currency": "EUR",
                    "external_id": "TXN-EUR-001",
                }
            ]
        },
        headers={"Idempotency-Key": "currency-mismatch-test"},
    )

    response = await client.post(
        f"/tenants/{tenant_id}/reconcile",
        json={"score_threshold": 0.1},
    )
    assert response.status_code == 200
    data = response.json()
    # Should not match due to currency difference
    assert data["total_candidates"] == 0


@pytest.mark.asyncio
async def test_reconciliation_same_currency_matches(client: AsyncClient, tenant_id: str):
    """Test that same currencies do match."""
    # Create EUR invoice
    await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "100.00", "currency": "EUR", "invoice_date": "2024-01-15"},
    )

    # Import EUR transaction with same amount
    await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={
            "transactions": [
                {
                    "posted_at": "2024-01-15T10:00:00",
                    "amount": "100.00",
                    "currency": "EUR",
                    "external_id": "TXN-EUR-002",
                }
            ]
        },
        headers={"Idempotency-Key": "same-currency-test"},
    )

    response = await client.post(
        f"/tenants/{tenant_id}/reconcile",
        json={"score_threshold": 0.1},
    )
    assert response.status_code == 200
    data = response.json()
    # Should match since currencies are the same
    assert data["total_candidates"] >= 1


# --- Invalid Input Handling ---

@pytest.mark.asyncio
async def test_invalid_tenant_id_format(client: AsyncClient):
    """Test that invalid tenant ID format returns 400."""
    response = await client.get("/tenants/not-a-uuid/invoices")
    assert response.status_code == 400
    assert "Invalid tenant_id format" in response.json()["detail"]


@pytest.mark.asyncio
async def test_invalid_invoice_id_format(client: AsyncClient, tenant_id: str):
    """Test that invalid invoice ID format returns 400."""
    response = await client.get(f"/tenants/{tenant_id}/invoices/not-a-uuid")
    assert response.status_code == 400
    assert "Invalid invoice_id format" in response.json()["detail"]


@pytest.mark.asyncio
async def test_nonexistent_tenant(client: AsyncClient):
    """Test operations on non-existent tenant."""
    fake_tenant_id = "00000000-0000-0000-0000-000000000000"

    # Try to create invoice for non-existent tenant
    response = await client.post(
        f"/tenants/{fake_tenant_id}/invoices",
        json={"amount": "100.00"},
    )
    assert response.status_code == 404
    assert "Tenant not found" in response.json()["detail"]


@pytest.mark.asyncio
async def test_create_invoice_negative_amount(client: AsyncClient, tenant_id: str):
    """Test that negative amounts are rejected."""
    response = await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "-100.00"},
    )
    assert response.status_code == 422  # Validation error


@pytest.mark.asyncio
async def test_create_invoice_zero_amount(client: AsyncClient, tenant_id: str):
    """Test that zero amounts are rejected."""
    response = await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "0"},
    )
    assert response.status_code == 422  # Validation error


@pytest.mark.asyncio
async def test_invalid_currency_code(client: AsyncClient, tenant_id: str):
    """Test that invalid currency codes are rejected."""
    response = await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "100.00", "currency": "INVALID"},
    )
    assert response.status_code == 422  # Validation error


# --- Reconciliation Edge Cases ---

@pytest.mark.asyncio
async def test_reconciliation_very_high_threshold(client: AsyncClient, tenant_id: str):
    """Test reconciliation with threshold of 1.0 (only perfect matches)."""
    # Create matching invoice and transaction
    await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "100.00", "invoice_date": "2024-01-15"},
    )
    await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={
            "transactions": [
                {
                    "posted_at": "2024-01-16T10:00:00",
                    "amount": "100.00",
                    "external_id": "TXN-HIGH-001",
                }
            ]
        },
        headers={"Idempotency-Key": "high-threshold-test"},
    )

    response = await client.post(
        f"/tenants/{tenant_id}/reconcile",
        json={"score_threshold": 1.0},
    )
    assert response.status_code == 200
    data = response.json()
    # Even exact matches won't score 100% due to missing text similarity
    assert data["total_candidates"] == 0


@pytest.mark.asyncio
async def test_reconciliation_zero_threshold(client: AsyncClient, tenant_id: str):
    """Test reconciliation with threshold of 0 (all matches)."""
    # Create non-matching invoice and transaction
    await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "100.00", "invoice_date": "2024-01-01"},
    )
    await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={
            "transactions": [
                {
                    "posted_at": "2024-12-31T10:00:00",
                    "amount": "999.00",
                    "external_id": "TXN-ZERO-001",
                }
            ]
        },
        headers={"Idempotency-Key": "zero-threshold-test"},
    )

    response = await client.post(
        f"/tenants/{tenant_id}/reconcile",
        json={"score_threshold": 0.0},
    )
    assert response.status_code == 200
    data = response.json()
    # Should still get a match even if score is low
    assert data["total_candidates"] >= 1


# --- Already Matched Items ---

@pytest.mark.asyncio
async def test_matched_invoice_excluded_from_reconciliation(
    client: AsyncClient, tenant_id: str
):
    """Test that already matched invoices are excluded from new reconciliation."""
    # Create invoice and transaction, then confirm match
    await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "500.00"},
    )
    await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={
            "transactions": [
                {
                    "posted_at": "2024-01-15T10:00:00",
                    "amount": "500.00",
                    "external_id": "TXN-MATCHED-001",
                }
            ]
        },
        headers={"Idempotency-Key": "matched-exclusion-test"},
    )

    # Run reconciliation and confirm
    recon_response = await client.post(
        f"/tenants/{tenant_id}/reconcile",
        json={"score_threshold": 0.1},
    )
    match_id = recon_response.json()["matches"][0]["id"]
    await client.post(f"/tenants/{tenant_id}/matches/{match_id}/confirm")

    # Create another transaction
    await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={
            "transactions": [
                {
                    "posted_at": "2024-01-16T10:00:00",
                    "amount": "500.00",
                    "external_id": "TXN-MATCHED-002",
                }
            ]
        },
        headers={"Idempotency-Key": "matched-exclusion-test-2"},
    )

    # Run reconciliation again - matched invoice should be excluded
    response = await client.post(
        f"/tenants/{tenant_id}/reconcile",
        json={"score_threshold": 0.1},
    )
    data = response.json()
    # The matched invoice should not appear in new candidates
    assert data["total_candidates"] == 0
