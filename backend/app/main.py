"""Entry point for the Chama and SACCO Management System API."""

from fastapi import FastAPI

app = FastAPI(title="Chama and SACCO Management System", version="0.1.0")


@app.get("/api/health", tags=["system"])
def health() -> dict[str, str]:
    """Report that the API is running."""
    return {"status": "ok"}
