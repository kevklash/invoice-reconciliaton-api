class DomainException(Exception):
    """Base exception for domain errors."""

    pass


class TenantNotFoundError(DomainException):
    """Raised when a tenant is not found."""

    def __init__(self, tenant_id: str):
        self.tenant_id = tenant_id
        super().__init__(f"Tenant not found: {tenant_id}")


class InvoiceNotFoundError(DomainException):
    """Raised when an invoice is not found."""

    def __init__(self, invoice_id: str):
        self.invoice_id = invoice_id
        super().__init__(f"Invoice not found: {invoice_id}")


class BankTransactionNotFoundError(DomainException):
    """Raised when a bank transaction is not found."""

    def __init__(self, transaction_id: str):
        self.transaction_id = transaction_id
        super().__init__(f"Bank transaction not found: {transaction_id}")


class MatchNotFoundError(DomainException):
    """Raised when a match is not found."""

    def __init__(self, match_id: str):
        self.match_id = match_id
        super().__init__(f"Match not found: {match_id}")


class IdempotencyConflictError(DomainException):
    """Raised when idempotency key is reused with different payload."""

    def __init__(self, idempotency_key: str):
        self.idempotency_key = idempotency_key
        super().__init__(
            f"Idempotency conflict: key '{idempotency_key}' was used with a different payload"
        )


class InvalidMatchStateError(DomainException):
    """Raised when a match operation is invalid for current state."""

    def __init__(self, match_id: str, current_status: str, attempted_action: str):
        self.match_id = match_id
        self.current_status = current_status
        self.attempted_action = attempted_action
        super().__init__(
            f"Cannot {attempted_action} match {match_id}: current status is {current_status}"
        )


class VendorNotFoundError(DomainException):
    """Raised when a vendor is not found."""

    def __init__(self, vendor_id: str):
        self.vendor_id = vendor_id
        super().__init__(f"Vendor not found: {vendor_id}")
