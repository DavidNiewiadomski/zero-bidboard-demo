"""Deterministic Bedrock extraction fixture server."""

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="mock-bedrock")


class ExtractRequest(BaseModel):
    document_id: str


@app.post("/v1/extract")
def extract(body: ExtractRequest) -> dict:
    return {
        "document_id": body.document_id,
        "fields": [
            {
                "name": "due_date",
                "value": "2026-01-15",
                "confidence": 0.92,
                "citation": {"page": 1, "line_range": [10, 12]},
            }
        ],
    }