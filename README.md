# Invoice Reconciliation API

A Multi-Tenant Invoice Reconciliation API built with Python 3.13, FastAPI, Strawberry GraphQL, and SQLAlchemy 2.0.

## Features

- **Multi-tenant architecture** with strict data isolation
- **REST and GraphQL APIs** sharing the same service layer
- **AI-powered match explanations** with deterministic fallback
- **Strategy pattern reconciliation engine** for flexible scoring
- **Idempotent bank transaction imports** with conflict detection

## Quick Start

### Prerequisites

- Python 3.13+
- [uv](https://github.com/astral-sh/uv) package manager

### Installation

```bash
# Clone and navigate to the project
cd invoice-reconciliation-api

# Install dependencies
uv sync --all-extras

# Copy environment file and configure
cp .env.example .env
# Edit .env to add your OPENAI_API_KEY (optional)
```

### Running the Server

```bash
uv run uvicorn app.main:app --reload
```

The API will be available at:
- REST API: http://localhost:8000
- GraphQL Playground: http://localhost:8000/graphql
- OpenAPI docs: http://localhost:8000/docs

### Running Tests

```bash
uv run pytest tests/ -v
```

### Generate Mock Data

To quickly populate the database with sample data for testing:

```bash
uv run python scripts/generate_mock_data.py
```

This script will:
1. Create a tenant ("Acme Corporation")
2. Create 8 invoices with various amounts and dates
3. Import 9 bank transactions (some matching, some not)
4. Run reconciliation and display match candidates
5. Test the AI explanation endpoint
6. Confirm the top match

The script outputs the tenant ID for exploring in the Swagger UI.

## Architecture

### Project Structure

```
app/
├── api/
│   ├── dependencies.py        # FastAPI dependency injection
│   ├── rest/routers/          # REST API endpoints
│   └── graphql/               # GraphQL schema and resolvers
├── domain/
│   ├── enums.py               # Status enumerations
│   └── exceptions.py          # Domain-specific exceptions
├── services/                  # Business logic layer
├── repositories/              # Data access layer
├── infrastructure/
│   ├── database/              # SQLAlchemy models & session
│   └── ai/                    # AI client implementations
└── reconciliation/
    ├── engine.py              # Reconciliation orchestrator
    └── strategies/            # Scoring strategy implementations
```

### Design Patterns

1. **Repository Pattern**: Abstracts data access, enabling easy testing and potential database swapping.

2. **Service Layer**: Business logic is centralized in services, shared by both REST and GraphQL APIs.

3. **Strategy Pattern**: Reconciliation scoring uses interchangeable strategies that can be weighted and combined.

4. **Dependency Injection**: FastAPI's `Depends()` system wires repositories into services into routes.

## Reconciliation Scoring

The reconciliation engine combines multiple strategies to score invoice-transaction pairs:

| Strategy | Weight | Description |
|----------|--------|-------------|
| **Exact Amount** | 40% | Full score (1.0) if amounts match exactly |
| **Amount Tolerance** | 20% | Partial score based on amount difference (1% default tolerance) |
| **Date Proximity** | 20% | Full score if within 3 days, linear decay up to 30 days |
| **Text Similarity** | 20% | Jaccard similarity on tokenized descriptions |

**Final Score** = Weighted sum of all strategies (0.0 - 1.0 range)

### Scoring Details

- **Exact Amount**: Binary - 1.0 for exact match, 0.0 otherwise
- **Amount Tolerance**: `1.0 - (diff / tolerance)` with exponential decay beyond tolerance
- **Date Proximity**: Full score within `ideal_days` (3), linear decay to `max_days` (30)
- **Text Similarity**: Jaccard index on description tokens, plus substring containment bonus

Candidates below the threshold (default 0.3) are filtered out.

## Idempotency Implementation

The `POST /tenants/{tenant_id}/bank-transactions/import` endpoint requires an `Idempotency-Key` header:

1. **First Request**: Payload is hashed (SHA256), import is processed, result is stored
2. **Same Key + Same Payload**: Returns cached response (200 OK)
3. **Same Key + Different Payload**: Returns 409 Conflict

Implementation:
- `IdempotencyRecordModel` stores: tenant_id, idempotency_key, request_hash, response_data
- Unique constraint on (tenant_id, idempotency_key)
- Hash computed from sorted, serialized transaction data

## API Endpoints

### REST API

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/tenants` | Create tenant |
| GET | `/tenants` | List tenants |
| POST | `/tenants/{tenant_id}/invoices` | Create invoice |
| GET | `/tenants/{tenant_id}/invoices` | List invoices (filters: status, vendor_id, date_from, date_to, amount_min, amount_max) |
| DELETE | `/tenants/{tenant_id}/invoices/{id}` | Delete invoice |
| POST | `/tenants/{tenant_id}/bank-transactions/import` | Bulk import (idempotent) |
| GET | `/tenants/{tenant_id}/bank-transactions` | List transactions |
| POST | `/tenants/{tenant_id}/reconcile` | Run reconciliation |
| GET | `/tenants/{tenant_id}/matches` | List match candidates |
| POST | `/tenants/{tenant_id}/matches/{match_id}/confirm` | Confirm match |
| GET | `/tenants/{tenant_id}/reconcile/explain` | Get AI explanation |

### GraphQL API

**Queries:**
- `tenants` - List all tenants
- `invoices(tenantId, filters, pagination)` - List invoices
- `bankTransactions(tenantId, filters, pagination)` - List transactions
- `matchCandidates(tenantId, status, pagination)` - List matches
- `explainReconciliation(tenantId, invoiceId, transactionId)` - Get explanation

**Mutations:**
- `createTenant(input)` - Create tenant
- `createInvoice(tenantId, input)` - Create invoice
- `deleteInvoice(tenantId, invoiceId)` - Delete invoice
- `importBankTransactions(tenantId, transactions, idempotencyKey)` - Import transactions
- `reconcile(tenantId, input)` - Run reconciliation
- `confirmMatch(tenantId, matchId)` - Confirm match

## AI Integration

The explanation service attempts to use OpenAI GPT-4o-mini for natural language explanations. If unavailable (no API key, timeout, error), it falls back to a deterministic template-based explanation.

### Configuration

```env
OPENAI_API_KEY=your-key-here
OPENAI_MODEL=gpt-4o-mini
OPENAI_TIMEOUT=30
```

### Fallback Explanation

When AI is unavailable, the system generates explanations based on:
- Overall match score (strong/moderate/weak)
- Amount comparison (exact/close/different)
- Date proximity assessment
- Description similarity analysis

## Multi-Tenancy

Every database table (except `tenants`) includes a `tenant_id` foreign key:
- All queries are filtered by tenant_id
- Repositories enforce tenant scoping
- Cross-tenant data access is prevented at the repository level

## Key Design Decisions

1. **SQLite for Development**: Using SQLite with aiosqlite for async support. Easy to swap for PostgreSQL in production by changing `DATABASE_URL`.

2. **Shared Service Layer**: REST and GraphQL APIs use the same services, ensuring consistent business logic.

3. **Strategy Pattern for Scoring**: New scoring algorithms can be added without modifying the engine. Strategies are weighted and combined.

4. **Repository Abstraction**: While simple for this project, the repository pattern enables future enhancements like caching or read replicas.

5. **Graceful AI Degradation**: The system remains functional without AI, providing deterministic explanations.

## Testing

The test suite covers:
- Invoice CRUD operations with filtering
- Bank transaction import with idempotency
- Reconciliation scoring behavior
- Match confirmation state transitions
- AI explanation with mocked client and fallback

```bash
# Run all tests
uv run pytest tests/ -v

# Run specific test file
uv run pytest tests/test_reconciliation.py -v

# Run with coverage
uv run pytest tests/ --cov=app
```

## License
