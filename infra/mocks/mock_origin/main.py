"""Read-only Origin API stub (writes return 405)."""

from fastapi import FastAPI, HTTPException

app = FastAPI(title="mock-origin")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/v1/rfps/{rfp_id}")
def get_rfp(rfp_id: str) -> dict:
    return {"rfp_id": rfp_id, "title": "Fixture RFP", "source": "mock-origin"}


@app.post("/{path:path}")
@app.put("/{path:path}")
@app.patch("/{path:path}")
@app.delete("/{path:path}")
def forbid_write() -> None:
    raise HTTPException(status_code=405, detail="write_forbidden")