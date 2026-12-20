"""Foundation Zero module registry and project stub."""

from fastapi import FastAPI, Header, HTTPException

app = FastAPI(title="mock-fz")

DEV_TENANT_ID = "00000000-0000-4000-8000-000000000001"
BIDBOARD_MODULE = {
    "slug": "bidboard",
    "name": "FZ Bid Board",
    "tab_label": "Bid Board",
    "base_path": "/fz-bidboard",
    "icon": "gavel",
}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/modules/mine")
def list_my_modules(x_tenant_id: str = Header(alias="X-Tenant-ID")) -> dict:
    """Mirror platform registry: bidboard only when tenant has feature_flags.bidboard (BB-004)."""
    if x_tenant_id == DEV_TENANT_ID or x_tenant_id == "enabled-tenant":
        return {"modules": [BIDBOARD_MODULE]}
    return {"modules": []}


@app.post("/{path:path}")
def forbid_write() -> None:
    raise HTTPException(status_code=405, detail="write_forbidden")