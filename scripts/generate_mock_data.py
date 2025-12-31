#!/usr/bin/env python3
"""Generate mock data for testing bank transactions and reconciliation."""

import asyncio
import httpx

BASE_URL = "http://localhost:8000"


async def main():
    async with httpx.AsyncClient(base_url=BASE_URL) as client:
        # 1. Create a tenant
        print("Creating tenant...")
        response = await client.post("/tenants", json={"name": "Acme Corporation"})
        response.raise_for_status()
        tenant = response.json()
        tenant_id = tenant["id"]
        print(f"  Created tenant: {tenant['name']} ({tenant_id})")

        # 2. Create invoices with various amounts and dates
        print("\nCreating invoices...")
        invoices_data = [
            {"amount": "1000.00", "invoice_date": "2024-01-15", "description": "Consulting services January", "invoice_number": "INV-2024-001"},
            {"amount": "2500.00", "invoice_date": "2024-01-20", "description": "Software license Q1", "invoice_number": "INV-2024-002"},
            {"amount": "750.50", "invoice_date": "2024-01-25", "description": "Office supplies", "invoice_number": "INV-2024-003"},
            {"amount": "3200.00", "invoice_date": "2024-02-01", "description": "Marketing campaign", "invoice_number": "INV-2024-004"},
            {"amount": "500.00", "invoice_date": "2024-02-10", "description": "Travel expenses", "invoice_number": "INV-2024-005"},
            {"amount": "1500.00", "invoice_date": "2024-02-15", "description": "Equipment rental", "invoice_number": "INV-2024-006"},
            {"amount": "890.00", "invoice_date": "2024-02-20", "description": "Maintenance services", "invoice_number": "INV-2024-007"},
            {"amount": "4500.00", "invoice_date": "2024-02-28", "description": "Contractor payment", "invoice_number": "INV-2024-008"},
        ]

        invoices = []
        for inv_data in invoices_data:
            response = await client.post(f"/tenants/{tenant_id}/invoices", json=inv_data)
            response.raise_for_status()
            invoice = response.json()
            invoices.append(invoice)
            print(f"  Created invoice: {inv_data['invoice_number']} - ${inv_data['amount']} - {inv_data['description']}")

        # 3. Import bank transactions (some matching, some not)
        print("\nImporting bank transactions...")
        transactions_data = [
            # Exact matches
            {"posted_at": "2024-01-16T10:30:00", "amount": "1000.00", "description": "Payment - Consulting services", "external_id": "TXN-001"},
            {"posted_at": "2024-01-22T14:00:00", "amount": "2500.00", "description": "Wire transfer - Software", "external_id": "TXN-002"},

            # Close amount match (within tolerance)
            {"posted_at": "2024-01-26T09:15:00", "amount": "750.00", "description": "Office supplies payment", "external_id": "TXN-003"},

            # Date close but amount different
            {"posted_at": "2024-02-02T11:00:00", "amount": "3000.00", "description": "Marketing payment", "external_id": "TXN-004"},

            # Exact match
            {"posted_at": "2024-02-12T16:45:00", "amount": "500.00", "description": "Travel reimbursement", "external_id": "TXN-005"},

            # Partial text match
            {"posted_at": "2024-02-18T08:30:00", "amount": "1500.00", "description": "Equipment rental Feb", "external_id": "TXN-006"},

            # No good match (orphan transaction)
            {"posted_at": "2024-02-25T13:00:00", "amount": "999.99", "description": "Miscellaneous payment", "external_id": "TXN-007"},

            # Close to contractor payment
            {"posted_at": "2024-03-01T10:00:00", "amount": "4500.00", "description": "Contractor services", "external_id": "TXN-008"},

            # Another orphan
            {"posted_at": "2024-03-05T15:30:00", "amount": "275.00", "description": "Subscription renewal", "external_id": "TXN-009"},
        ]

        response = await client.post(
            f"/tenants/{tenant_id}/bank-transactions/import",
            json={"transactions": transactions_data},
            headers={"Idempotency-Key": "mock-data-import-001"},
        )
        response.raise_for_status()
        import_result = response.json()
        print(f"  Imported {import_result['created']} transactions, skipped {import_result['skipped']}")

        for txn in transactions_data:
            print(f"    {txn['external_id']}: ${txn['amount']} - {txn['description']}")

        # 4. Run reconciliation
        print("\nRunning reconciliation...")
        response = await client.post(
            f"/tenants/{tenant_id}/reconcile",
            json={"score_threshold": 0.3},
        )
        response.raise_for_status()
        recon_result = response.json()
        print(f"  Found {recon_result['total_candidates']} match candidates")

        print("\nMatch candidates (sorted by score):")
        print("-" * 80)

        # Get invoice and transaction details for display
        invoices_response = await client.get(f"/tenants/{tenant_id}/invoices")
        invoices_map = {inv["id"]: inv for inv in invoices_response.json()["items"]}

        txns_response = await client.get(f"/tenants/{tenant_id}/bank-transactions")
        txns_map = {txn["id"]: txn for txn in txns_response.json()}

        for match in recon_result["matches"]:
            inv = invoices_map.get(match["invoice_id"], {})
            txn = txns_map.get(match["bank_transaction_id"], {})
            print(f"  Score: {match['score']:.2%}")
            print(f"    Invoice: {inv.get('invoice_number', 'N/A')} - ${inv.get('amount', 'N/A')} - {inv.get('description', 'N/A')}")
            print(f"    Transaction: {txn.get('external_id', 'N/A')} - ${txn.get('amount', 'N/A')} - {txn.get('description', 'N/A')}")
            print()

        # 5. Test explanation endpoint
        if recon_result["matches"]:
            print("\nTesting AI explanation for top match...")
            top_match = recon_result["matches"][0]
            response = await client.get(
                f"/tenants/{tenant_id}/reconcile/explain",
                params={
                    "invoice_id": top_match["invoice_id"],
                    "transaction_id": top_match["bank_transaction_id"],
                },
            )
            response.raise_for_status()
            explanation = response.json()
            print(f"  Source: {explanation['source']}")
            print(f"  Confidence: {explanation['confidence']}")
            print(f"  Explanation: {explanation['text']}")

        # 6. Confirm top match
        if recon_result["matches"]:
            print("\nConfirming top match...")
            top_match = recon_result["matches"][0]
            response = await client.post(
                f"/tenants/{tenant_id}/matches/{top_match['id']}/confirm"
            )
            response.raise_for_status()
            confirmed = response.json()
            print(f"  Match {confirmed['id']} confirmed!")
            print(f"  Status: {confirmed['status']}")

        print("\n" + "=" * 80)
        print("Mock data generation complete!")
        print(f"Tenant ID: {tenant_id}")
        print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())
