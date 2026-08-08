from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, audit, auth, client_portal, ingestion, integration, shipments
from app.config import get_settings

settings = get_settings()

app = FastAPI(
    title="Customs Compliance Translation Platform",
    description=(
        "Broker-facing suggestion and workflow tooling for licensed customs "
        "brokerages. Every classification, PGA flag, and AD/CVD flag produced "
        "here is a suggestion pending a licensed broker's review and approval — "
        "this system does not autonomously determine or file classifications, "
        "and has no path to CBP's ABI/ACE system. See README.md."
    ),
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(shipments.router)
app.include_router(integration.router)
app.include_router(ingestion.router)
app.include_router(admin.router)
app.include_router(audit.router)
app.include_router(client_portal.router)


@app.get("/health")
def health():
    return {"status": "ok"}
