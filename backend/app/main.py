from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware

from app.api.routers import bookmakers, data_status, matches, price_errors, price_import, register
from app.config import settings

app = FastAPI(
    title="Porvabet",
    description="Motore quantitativo di analisi pre-match per scommesse sportive",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allow_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)

app.include_router(matches.router)
app.include_router(data_status.router)
app.include_router(bookmakers.router)
app.include_router(register.router)
app.include_router(price_import.router)
app.include_router(price_errors.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
