from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.graphql.schema import graphql_router
from app.api.rest.routers import bank_transactions, invoices, reconciliation, tenants
from app.domain.exceptions import DomainException
from app.infrastructure.database.session import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize database on startup
    await init_db()
    yield


app = FastAPI(
    title="Invoice Reconciliation API",
    description="Multi-Tenant Invoice Reconciliation API with AI-powered explanations",
    version="1.0.0",
    lifespan=lifespan,
)


# Exception handlers
@app.exception_handler(DomainException)
async def domain_exception_handler(request: Request, exc: DomainException):
    return JSONResponse(
        status_code=400,
        content={"detail": str(exc)},
    )


# Include REST routers
app.include_router(tenants.router)
app.include_router(invoices.router)
app.include_router(bank_transactions.router)
app.include_router(reconciliation.router)

# Include GraphQL router
app.include_router(graphql_router, prefix="/graphql")


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
