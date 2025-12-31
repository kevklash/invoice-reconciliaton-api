from datetime import date, datetime
from decimal import Decimal

import pytest
from httpx import AsyncClient


@pytest.fixture
async def setup_test_data(client: AsyncClient, tenant_id: str):
    """Set up test invoices and bank transactions."""
    # Create invoices
    invoices = [
        {"amount": "100.00", "invoice_date": "2024-01-15", "description": "Invoice A"},
        {"amount": "250.00", "invoice_date": "2024-01-20", "description": "Invoice B"},
        {"amount": "500.00", "invoice_date": "2024-01-25", "description": "Invoice C"},
    ]
    invoice_ids = []
    for inv in invoices:
        response = await client.post(f"/tenants/{tenant_id}/invoices", json=inv)
        invoice_ids.append(response.json()["id"])

    # Create matching bank transactions
    transactions = [
        {
            "posted_at": "2024-01-16T10:00:00",
            "amount": "100.00",
            "description": "Payment for Invoice A",
            "external_id": "TXN-R001",
        },
        {
            "posted_at": "2024-01-21T14:00:00",
            "amount": "250.00",
            "description": "Wire transfer",
            "external_id": "TXN-R002",
        },
        {
            "posted_at": "2024-01-30T09:00:00",
            "amount": "499.50",
            "description": "Partial payment",
            "external_id": "TXN-R003",
        },
    ]

    await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={"transactions": transactions},
        headers={"Idempotency-Key": "recon-test-001"},
    )

    return {"invoice_ids": invoice_ids, "tenant_id": tenant_id}


@pytest.mark.asyncio
async def test_run_reconciliation(client: AsyncClient, setup_test_data):
    """Test running reconciliation produces match candidates."""
    tenant_id = setup_test_data["tenant_id"]

    response = await client.post(
        f"/tenants/{tenant_id}/reconcile",
        json={"score_threshold": 0.3},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total_candidates"] > 0
    assert len(data["matches"]) > 0

    # Verify matches are sorted by score (descending)
    scores = [m["score"] for m in data["matches"]]
    assert scores == sorted(scores, reverse=True)


@pytest.mark.asyncio
async def test_reconciliation_exact_amount_match_scores_high(
    client: AsyncClient, tenant_id: str
):
    """Test that exact amount matches get high scores."""
    # Create invoice
    invoice_response = await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "123.45", "invoice_date": "2024-01-15"},
    )
    invoice_id = invoice_response.json()["id"]

    # Create exact matching transaction
    await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={
            "transactions": [
                {
                    "posted_at": "2024-01-16T10:00:00",
                    "amount": "123.45",  # Exact match
                    "external_id": "TXN-EXACT",
                }
            ]
        },
        headers={"Idempotency-Key": "exact-match-test"},
    )

    # Run reconciliation
    response = await client.post(
        f"/tenants/{tenant_id}/reconcile",
        json={"score_threshold": 0.1},
    )
    data = response.json()
    assert data["total_candidates"] > 0

    # Find the match for our invoice
    match = next(
        (m for m in data["matches"] if m["invoice_id"] == invoice_id), None
    )
    assert match is not None
    assert match["score"] >= 0.6  # Should be high due to exact amount match


@pytest.mark.asyncio
async def test_reconciliation_score_threshold(client: AsyncClient, tenant_id: str):
    """Test that score threshold filters out low-scoring matches."""
    # Create invoice and non-matching transaction
    await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "100.00", "invoice_date": "2024-01-15"},
    )
    await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={
            "transactions": [
                {
                    "posted_at": "2024-06-15T10:00:00",  # Far from invoice date
                    "amount": "50.00",  # Different amount
                    "external_id": "TXN-LOWSCORE",
                }
            ]
        },
        headers={"Idempotency-Key": "low-score-test"},
    )

    # Run with high threshold
    response = await client.post(
        f"/tenants/{tenant_id}/reconcile",
        json={"score_threshold": 0.9},
    )
    high_threshold_count = response.json()["total_candidates"]

    # Run with low threshold
    response = await client.post(
        f"/tenants/{tenant_id}/reconcile",
        json={"score_threshold": 0.1},
    )
    low_threshold_count = response.json()["total_candidates"]

    assert low_threshold_count >= high_threshold_count


@pytest.mark.asyncio
async def test_confirm_match(client: AsyncClient, setup_test_data):
    """Test confirming a proposed match."""
    tenant_id = setup_test_data["tenant_id"]

    # Run reconciliation to get matches
    response = await client.post(
        f"/tenants/{tenant_id}/reconcile",
        json={"score_threshold": 0.3},
    )
    matches = response.json()["matches"]
    assert len(matches) > 0

    # Get the first proposed match
    match_to_confirm = matches[0]
    match_id = match_to_confirm["id"]
    assert match_to_confirm["status"] == "proposed"

    # Confirm the match
    response = await client.post(f"/tenants/{tenant_id}/matches/{match_id}/confirm")
    assert response.status_code == 200
    confirmed_match = response.json()
    assert confirmed_match["status"] == "confirmed"

    # Verify the invoice status changed
    invoice_id = confirmed_match["invoice_id"]
    invoice_response = await client.get(f"/tenants/{tenant_id}/invoices/{invoice_id}")
    assert invoice_response.json()["status"] == "matched"


@pytest.mark.asyncio
async def test_confirm_match_not_found(client: AsyncClient, tenant_id: str):
    """Test confirming a non-existent match."""
    fake_id = "00000000-0000-0000-0000-000000000000"
    response = await client.post(f"/tenants/{tenant_id}/matches/{fake_id}/confirm")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_confirm_match_already_confirmed(client: AsyncClient, setup_test_data):
    """Test confirming an already confirmed match fails."""
    tenant_id = setup_test_data["tenant_id"]

    # Run reconciliation
    response = await client.post(
        f"/tenants/{tenant_id}/reconcile",
        json={"score_threshold": 0.3},
    )
    matches = response.json()["matches"]
    match_id = matches[0]["id"]

    # Confirm once
    await client.post(f"/tenants/{tenant_id}/matches/{match_id}/confirm")

    # Try to confirm again
    response = await client.post(f"/tenants/{tenant_id}/matches/{match_id}/confirm")
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_list_matches(client: AsyncClient, setup_test_data):
    """Test listing matches."""
    tenant_id = setup_test_data["tenant_id"]

    # Run reconciliation
    await client.post(
        f"/tenants/{tenant_id}/reconcile",
        json={"score_threshold": 0.3},
    )

    # List all matches
    response = await client.get(f"/tenants/{tenant_id}/matches")
    assert response.status_code == 200
    matches = response.json()
    assert len(matches) > 0

    # Filter by status
    response = await client.get(
        f"/tenants/{tenant_id}/matches", params={"status": "proposed"}
    )
    assert response.status_code == 200
    proposed_matches = response.json()
    assert all(m["status"] == "proposed" for m in proposed_matches)


@pytest.mark.asyncio
async def test_reconciliation_clears_previous_proposed(
    client: AsyncClient, tenant_id: str
):
    """Test that running reconciliation clears previous proposed matches."""
    # Create test data
    await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "100.00"},
    )
    await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={
            "transactions": [
                {"posted_at": "2024-01-15T10:00:00", "amount": "100.00", "external_id": "TXN-CLR1"}
            ]
        },
        headers={"Idempotency-Key": "clear-test-1"},
    )

    # First reconciliation
    response1 = await client.post(
        f"/tenants/{tenant_id}/reconcile",
        json={"score_threshold": 0.1},
    )
    first_matches = response1.json()["matches"]
    first_match_ids = {m["id"] for m in first_matches}

    # Second reconciliation
    response2 = await client.post(
        f"/tenants/{tenant_id}/reconcile",
        json={"score_threshold": 0.1},
    )
    second_matches = response2.json()["matches"]
    second_match_ids = {m["id"] for m in second_matches}

    # New match IDs should be different (old proposed were deleted)
    assert first_match_ids != second_match_ids
