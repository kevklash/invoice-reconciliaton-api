import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.exceptions import (
    BankTransactionNotFoundError,
    IdempotencyConflictError,
    TenantNotFoundError,
)
from app.infrastructure.database.models import BankTransactionModel, IdempotencyRecordModel
from app.repositories.bank_transaction_repository import (
    BankTransactionFilters,
    BankTransactionRepository,
)
from app.repositories.idempotency_repository import IdempotencyRepository
from app.repositories.tenant_repository import TenantRepository


@dataclass
class CreateBankTransactionDTO:
    posted_at: datetime
    amount: Decimal
    external_id: str | None = None
    currency: str = "USD"
    description: str | None = None


@dataclass
class ImportResult:
    created: int
    skipped: int
    transactions: list[BankTransactionModel]


class BankTransactionService:
    def __init__(
        self,
        transaction_repo: BankTransactionRepository,
        tenant_repo: TenantRepository,
        idempotency_repo: IdempotencyRepository,
    ):
        self.transaction_repo = transaction_repo
        self.tenant_repo = tenant_repo
        self.idempotency_repo = idempotency_repo

    async def get_transaction(
        self, session: AsyncSession, tenant_id: UUID, transaction_id: UUID
    ) -> BankTransactionModel:
        transaction = await self.transaction_repo.get_by_id(
            session, transaction_id, tenant_id
        )
        if not transaction:
            raise BankTransactionNotFoundError(str(transaction_id))
        return transaction

    async def list_transactions(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        filters: BankTransactionFilters | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[BankTransactionModel]:
        return await self.transaction_repo.list_by_tenant(
            session, tenant_id, filters, limit, offset
        )

    async def import_transactions(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        transactions_data: list[CreateBankTransactionDTO],
        idempotency_key: str,
    ) -> ImportResult:
        # Verify tenant exists
        tenant = await self.tenant_repo.get_by_id(session, tenant_id)
        if not tenant:
            raise TenantNotFoundError(str(tenant_id))

        # Compute hash of the request payload
        payload_hash = self._compute_payload_hash(transactions_data)

        # Check for existing idempotency record
        existing_record = await self.idempotency_repo.get_by_key(
            session, tenant_id, idempotency_key
        )

        if existing_record:
            # Check if payload matches
            if existing_record.request_hash != payload_hash:
                raise IdempotencyConflictError(idempotency_key)
            # Return cached response
            cached_response = json.loads(existing_record.response_data)
            # Fetch the actual transactions
            transactions = []
            for txn_id in cached_response.get("transaction_ids", []):
                txn = await self.transaction_repo.get_by_id(
                    session, UUID(txn_id), tenant_id
                )
                if txn:
                    transactions.append(txn)
            return ImportResult(
                created=cached_response["created"],
                skipped=cached_response["skipped"],
                transactions=transactions,
            )

        # Process import
        created_transactions = []
        skipped = 0

        for data in transactions_data:
            # Skip duplicates by external_id
            if data.external_id:
                existing = await self.transaction_repo.get_by_external_id(
                    session, tenant_id, data.external_id
                )
                if existing:
                    skipped += 1
                    continue

            transaction = BankTransactionModel(
                tenant_id=tenant_id,
                external_id=data.external_id,
                posted_at=data.posted_at,
                amount=data.amount,
                currency=data.currency,
                description=data.description,
            )
            created_transactions.append(transaction)

        if created_transactions:
            created_transactions = await self.transaction_repo.bulk_create(
                session, created_transactions
            )

        # Store idempotency record
        response_data = {
            "created": len(created_transactions),
            "skipped": skipped,
            "transaction_ids": [str(t.id) for t in created_transactions],
        }

        idempotency_record = IdempotencyRecordModel(
            tenant_id=tenant_id,
            idempotency_key=idempotency_key,
            request_hash=payload_hash,
            response_data=json.dumps(response_data),
        )
        await self.idempotency_repo.create(session, idempotency_record)

        return ImportResult(
            created=len(created_transactions),
            skipped=skipped,
            transactions=created_transactions,
        )

    def _compute_payload_hash(self, transactions: list[CreateBankTransactionDTO]) -> str:
        # Sort by external_id for consistent ordering
        sorted_data = sorted(
            [
                {
                    "external_id": t.external_id,
                    "posted_at": t.posted_at.isoformat() if t.posted_at else None,
                    "amount": str(t.amount),
                    "currency": t.currency,
                    "description": t.description,
                }
                for t in transactions
            ],
            key=lambda x: x.get("external_id") or "",
        )
        payload_str = json.dumps(sorted_data, sort_keys=True)
        return hashlib.sha256(payload_str.encode()).hexdigest()
