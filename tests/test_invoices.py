from datetime import date
from decimal import Decimal

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_invoice(client: AsyncClient, tenant_id: str):
    """Test creating an invoice."""
    response = await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={
            "amount": "100.50",
            "currency": "USD",
            "invoice_number": "INV-001",
            "description": "Test invoice",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["amount"] == "100.50"
    assert data["currency"] == "USD"
    assert data["invoice_number"] == "INV-001"
    assert data["status"] == "open"
    assert data["tenant_id"] == tenant_id


@pytest.mark.asyncio
async def test_create_invoice_with_date(client: AsyncClient, tenant_id: str):
    """Test creating an invoice with a date."""
    response = await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={
            "amount": "250.00",
            "invoice_date": "2024-01-15",
            "description": "Dated invoice",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["invoice_date"] == "2024-01-15"


@pytest.mark.asyncio
async def test_list_invoices(client: AsyncClient, tenant_id: str):
    """Test listing invoices."""
    # Create a few invoices
    for i in range(3):
        await client.post(
            f"/tenants/{tenant_id}/invoices",
            json={"amount": str(100 + i * 50)},
        )

    response = await client.get(f"/tenants/{tenant_id}/invoices")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 3
    assert len(data["items"]) == 3


@pytest.mark.asyncio
async def test_list_invoices_filter_by_status(client: AsyncClient, tenant_id: str):
    """Test listing invoices with status filter."""
    # Create invoices
    await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "100.00"},
    )

    # Filter by open status
    response = await client.get(
        f"/tenants/{tenant_id}/invoices",
        params={"status": "open"},
    )
    assert response.status_code == 200
    data = response.json()
    assert all(inv["status"] == "open" for inv in data["items"])

    # Filter by non-existent status
    response = await client.get(
        f"/tenants/{tenant_id}/invoices",
        params={"status": "matched"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 0


@pytest.mark.asyncio
async def test_list_invoices_filter_by_amount_range(client: AsyncClient, tenant_id: str):
    """Test listing invoices with amount range filter."""
    # Create invoices with different amounts
    amounts = ["50.00", "100.00", "150.00", "200.00"]
    for amount in amounts:
        await client.post(
            f"/tenants/{tenant_id}/invoices",
            json={"amount": amount},
        )

    # Filter by amount range
    response = await client.get(
        f"/tenants/{tenant_id}/invoices",
        params={"amount_min": "75", "amount_max": "175"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    amounts_returned = [Decimal(inv["amount"]) for inv in data["items"]]
    assert all(Decimal("75") <= amt <= Decimal("175") for amt in amounts_returned)


@pytest.mark.asyncio
async def test_get_invoice(client: AsyncClient, tenant_id: str):
    """Test getting a specific invoice."""
    # Create an invoice
    create_response = await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "100.00", "description": "Test invoice"},
    )
    invoice_id = create_response.json()["id"]

    # Get the invoice
    response = await client.get(f"/tenants/{tenant_id}/invoices/{invoice_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == invoice_id
    assert data["description"] == "Test invoice"


@pytest.mark.asyncio
async def test_get_invoice_not_found(client: AsyncClient, tenant_id: str):
    """Test getting a non-existent invoice."""
    fake_id = "00000000-0000-0000-0000-000000000000"
    response = await client.get(f"/tenants/{tenant_id}/invoices/{fake_id}")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_delete_invoice(client: AsyncClient, tenant_id: str):
    """Test deleting an invoice."""
    # Create an invoice
    create_response = await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "100.00"},
    )
    invoice_id = create_response.json()["id"]

    # Delete the invoice
    response = await client.delete(f"/tenants/{tenant_id}/invoices/{invoice_id}")
    assert response.status_code == 204

    # Verify it's deleted
    get_response = await client.get(f"/tenants/{tenant_id}/invoices/{invoice_id}")
    assert get_response.status_code == 404


@pytest.mark.asyncio
async def test_delete_invoice_not_found(client: AsyncClient, tenant_id: str):
    """Test deleting a non-existent invoice."""
    fake_id = "00000000-0000-0000-0000-000000000000"
    response = await client.delete(f"/tenants/{tenant_id}/invoices/{fake_id}")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_invoice_tenant_isolation(client: AsyncClient):
    """Test that invoices are isolated between tenants."""
    # Create two tenants
    tenant1_response = await client.post("/tenants", json={"name": "Tenant 1"})
    tenant2_response = await client.post("/tenants", json={"name": "Tenant 2"})
    tenant1_id = tenant1_response.json()["id"]
    tenant2_id = tenant2_response.json()["id"]

    # Create invoice for tenant 1
    invoice_response = await client.post(
        f"/tenants/{tenant1_id}/invoices",
        json={"amount": "100.00"},
    )
    invoice_id = invoice_response.json()["id"]

    # Try to access invoice from tenant 2 (should fail)
    response = await client.get(f"/tenants/{tenant2_id}/invoices/{invoice_id}")
    assert response.status_code == 404

    # Verify tenant 2 has no invoices
    list_response = await client.get(f"/tenants/{tenant2_id}/invoices")
    assert list_response.json()["total"] == 0
