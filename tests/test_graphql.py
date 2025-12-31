"""Tests for GraphQL API endpoints."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_graphql_create_tenant(client: AsyncClient):
    """Test creating a tenant via GraphQL."""
    query = """
        mutation CreateTenant($input: TenantInput!) {
            createTenant(input: $input) {
                id
                name
                createdAt
            }
        }
    """
    response = await client.post(
        "/graphql",
        json={
            "query": query,
            "variables": {"input": {"name": "GraphQL Tenant"}},
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "errors" not in data
    assert data["data"]["createTenant"]["name"] == "GraphQL Tenant"
    assert data["data"]["createTenant"]["id"] is not None


@pytest.mark.asyncio
async def test_graphql_list_tenants(client: AsyncClient):
    """Test listing tenants via GraphQL."""
    # Create a tenant first
    await client.post("/tenants", json={"name": "Test Tenant"})

    query = """
        query {
            tenants {
                id
                name
            }
        }
    """
    response = await client.post("/graphql", json={"query": query})
    assert response.status_code == 200
    data = response.json()
    assert "errors" not in data
    assert len(data["data"]["tenants"]) >= 1


@pytest.mark.asyncio
async def test_graphql_create_invoice(client: AsyncClient, tenant_id: str):
    """Test creating an invoice via GraphQL."""
    query = """
        mutation CreateInvoice($tenantId: UUID!, $input: InvoiceInput!) {
            createInvoice(tenantId: $tenantId, input: $input) {
                id
                amount
                currency
                status
                description
            }
        }
    """
    response = await client.post(
        "/graphql",
        json={
            "query": query,
            "variables": {
                "tenantId": tenant_id,
                "input": {
                    "amount": "250.00",
                    "currency": "USD",
                    "description": "GraphQL invoice",
                },
            },
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "errors" not in data
    invoice = data["data"]["createInvoice"]
    assert float(invoice["amount"]) == 250.0
    assert invoice["currency"] == "USD"
    assert invoice["status"] == "open"


@pytest.mark.asyncio
async def test_graphql_list_invoices(client: AsyncClient, tenant_id: str):
    """Test listing invoices via GraphQL with filters."""
    # Create invoices
    await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "100.00", "description": "Invoice 1"},
    )
    await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "200.00", "description": "Invoice 2"},
    )

    query = """
        query Invoices($tenantId: UUID!, $pagination: PaginationInput) {
            invoices(tenantId: $tenantId, pagination: $pagination) {
                items {
                    id
                    amount
                    description
                }
                total
            }
        }
    """
    response = await client.post(
        "/graphql",
        json={
            "query": query,
            "variables": {
                "tenantId": tenant_id,
                "pagination": {"limit": 10},
            },
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "errors" not in data
    assert data["data"]["invoices"]["total"] == 2
    assert len(data["data"]["invoices"]["items"]) == 2


@pytest.mark.asyncio
async def test_graphql_delete_invoice(client: AsyncClient, tenant_id: str):
    """Test deleting an invoice via GraphQL."""
    # Create an invoice
    create_response = await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "100.00"},
    )
    invoice_id = create_response.json()["id"]

    query = """
        mutation DeleteInvoice($tenantId: UUID!, $invoiceId: UUID!) {
            deleteInvoice(tenantId: $tenantId, invoiceId: $invoiceId)
        }
    """
    response = await client.post(
        "/graphql",
        json={
            "query": query,
            "variables": {
                "tenantId": tenant_id,
                "invoiceId": invoice_id,
            },
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "errors" not in data
    assert data["data"]["deleteInvoice"] is True

    # Verify deletion
    get_response = await client.get(f"/tenants/{tenant_id}/invoices/{invoice_id}")
    assert get_response.status_code == 404


@pytest.mark.asyncio
async def test_graphql_import_bank_transactions(client: AsyncClient, tenant_id: str):
    """Test importing bank transactions via GraphQL."""
    query = """
        mutation ImportTransactions(
            $tenantId: UUID!,
            $transactions: [BankTransactionInput!]!,
            $idempotencyKey: String!
        ) {
            importBankTransactions(
                tenantId: $tenantId,
                transactions: $transactions,
                idempotencyKey: $idempotencyKey
            ) {
                created
                skipped
                transactions {
                    id
                    amount
                    description
                }
            }
        }
    """
    response = await client.post(
        "/graphql",
        json={
            "query": query,
            "variables": {
                "tenantId": tenant_id,
                "transactions": [
                    {
                        "postedAt": "2024-01-15T10:00:00",
                        "amount": "500.00",
                        "description": "GraphQL transaction",
                        "externalId": "GQL-TXN-001",
                    },
                ],
                "idempotencyKey": "graphql-import-001",
            },
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "errors" not in data
    result = data["data"]["importBankTransactions"]
    assert result["created"] == 1
    assert result["skipped"] == 0


@pytest.mark.asyncio
async def test_graphql_reconcile(client: AsyncClient, tenant_id: str):
    """Test running reconciliation via GraphQL."""
    # Create invoice and transaction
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
                    "external_id": "GQL-RECON-001",
                }
            ]
        },
        headers={"Idempotency-Key": "graphql-recon-test"},
    )

    query = """
        mutation Reconcile($tenantId: UUID!, $input: ReconcileInput) {
            reconcile(tenantId: $tenantId, input: $input) {
                matches {
                    id
                    score
                    status
                    invoiceId
                    bankTransactionId
                }
                totalCandidates
            }
        }
    """
    response = await client.post(
        "/graphql",
        json={
            "query": query,
            "variables": {
                "tenantId": tenant_id,
                "input": {"scoreThreshold": 0.3},
            },
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "errors" not in data
    result = data["data"]["reconcile"]
    assert result["totalCandidates"] >= 1
    assert result["matches"][0]["status"] == "proposed"


@pytest.mark.asyncio
async def test_graphql_confirm_match(client: AsyncClient, tenant_id: str):
    """Test confirming a match via GraphQL."""
    # Create and reconcile
    await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "200.00"},
    )
    await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={
            "transactions": [
                {
                    "posted_at": "2024-01-15T10:00:00",
                    "amount": "200.00",
                    "external_id": "GQL-CONFIRM-001",
                }
            ]
        },
        headers={"Idempotency-Key": "graphql-confirm-test"},
    )
    recon_response = await client.post(
        f"/tenants/{tenant_id}/reconcile",
        json={"score_threshold": 0.3},
    )
    match_id = recon_response.json()["matches"][0]["id"]

    query = """
        mutation ConfirmMatch($tenantId: UUID!, $matchId: UUID!) {
            confirmMatch(tenantId: $tenantId, matchId: $matchId) {
                id
                status
                score
            }
        }
    """
    response = await client.post(
        "/graphql",
        json={
            "query": query,
            "variables": {
                "tenantId": tenant_id,
                "matchId": match_id,
            },
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "errors" not in data
    assert data["data"]["confirmMatch"]["status"] == "confirmed"


@pytest.mark.asyncio
async def test_graphql_explain_reconciliation(client: AsyncClient, tenant_id: str):
    """Test getting AI explanation via GraphQL."""
    # Create invoice and transaction
    invoice_response = await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "300.00", "description": "Test invoice"},
    )
    invoice_id = invoice_response.json()["id"]

    await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={
            "transactions": [
                {
                    "posted_at": "2024-01-15T10:00:00",
                    "amount": "300.00",
                    "description": "Test payment",
                    "external_id": "GQL-EXPLAIN-001",
                }
            ]
        },
        headers={"Idempotency-Key": "graphql-explain-test"},
    )
    txns = (await client.get(f"/tenants/{tenant_id}/bank-transactions")).json()
    transaction_id = txns[0]["id"]

    query = """
        query ExplainReconciliation(
            $tenantId: UUID!,
            $invoiceId: UUID!,
            $transactionId: UUID!
        ) {
            explainReconciliation(
                tenantId: $tenantId,
                invoiceId: $invoiceId,
                transactionId: $transactionId
            ) {
                text
                confidence
                source
                score
            }
        }
    """
    response = await client.post(
        "/graphql",
        json={
            "query": query,
            "variables": {
                "tenantId": tenant_id,
                "invoiceId": invoice_id,
                "transactionId": transaction_id,
            },
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "errors" not in data
    explanation = data["data"]["explainReconciliation"]
    assert explanation["source"] == "fallback"
    assert explanation["text"] is not None
    assert 0 <= explanation["score"] <= 1


@pytest.mark.asyncio
async def test_graphql_list_match_candidates(client: AsyncClient, tenant_id: str):
    """Test listing match candidates via GraphQL."""
    # Create and reconcile
    await client.post(
        f"/tenants/{tenant_id}/invoices",
        json={"amount": "400.00"},
    )
    await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={
            "transactions": [
                {
                    "posted_at": "2024-01-15T10:00:00",
                    "amount": "400.00",
                    "external_id": "GQL-LIST-001",
                }
            ]
        },
        headers={"Idempotency-Key": "graphql-list-test"},
    )
    await client.post(
        f"/tenants/{tenant_id}/reconcile",
        json={"score_threshold": 0.3},
    )

    query = """
        query MatchCandidates($tenantId: UUID!, $status: String) {
            matchCandidates(tenantId: $tenantId, status: $status) {
                id
                score
                status
            }
        }
    """
    response = await client.post(
        "/graphql",
        json={
            "query": query,
            "variables": {
                "tenantId": tenant_id,
                "status": "proposed",
            },
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "errors" not in data
    assert len(data["data"]["matchCandidates"]) >= 1


@pytest.mark.asyncio
async def test_graphql_list_bank_transactions(client: AsyncClient, tenant_id: str):
    """Test listing bank transactions via GraphQL."""
    await client.post(
        f"/tenants/{tenant_id}/bank-transactions/import",
        json={
            "transactions": [
                {
                    "posted_at": "2024-01-15T10:00:00",
                    "amount": "150.00",
                    "external_id": "GQL-BANK-001",
                },
                {
                    "posted_at": "2024-01-16T10:00:00",
                    "amount": "250.00",
                    "external_id": "GQL-BANK-002",
                },
            ]
        },
        headers={"Idempotency-Key": "graphql-bank-list-test"},
    )

    query = """
        query BankTransactions($tenantId: UUID!) {
            bankTransactions(tenantId: $tenantId) {
                items {
                    id
                    amount
                    externalId
                }
                total
            }
        }
    """
    response = await client.post(
        "/graphql",
        json={
            "query": query,
            "variables": {"tenantId": tenant_id},
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "errors" not in data
    assert data["data"]["bankTransactions"]["total"] == 2
