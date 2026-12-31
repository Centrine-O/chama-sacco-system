"""Entry point for the Chama and SACCO Management System API."""

from fastapi import FastAPI

from app.modules.auth.router import router as auth_router
from app.modules.contributions.payments_router import router as payments_router
from app.modules.contributions.router import router as contributions_router
from app.modules.groups.next_of_kin import router as next_of_kin_router
from app.modules.groups.router import router as groups_router

app = FastAPI(title="Chama and SACCO Management System", version="0.1.0")
app.include_router(auth_router)
app.include_router(groups_router)
app.include_router(next_of_kin_router)
app.include_router(contributions_router)
app.include_router(payments_router)


@app.get("/api/health", tags=["system"])
def health() -> dict[str, str]:
    """Report that the API is running."""
    return {"status": "ok"}
