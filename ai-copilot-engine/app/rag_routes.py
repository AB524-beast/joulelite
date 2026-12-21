import time
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from app.rag_store import ingest_document, search_chunks

router = APIRouter(prefix="/rag", tags=["rag"])

class RagIngestRequest(BaseModel):
    doc_id: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=256)
    chunks: list[str] = Field(min_length=1)

def _require_tenant(x_tenant_code: str | None) -> str:
    t = (x_tenant_code or "").strip()
    if not t:
        raise HTTPException(status_code=400, detail="Missing X-Tenant-Code header.")
    return t

@router.post("/ingest", status_code=200)
def rag_ingest(req: RagIngestRequest, x_tenant_code: str | None = Header(default=None)):
    tenant = _require_tenant(x_tenant_code)
    ingest_document(req.doc_id, tenant, req.title, req.chunks, int(time.time()))
    return {"status": "ingested", "doc_id": req.doc_id, "tenant_code": tenant, "chunks": len(req.chunks)}

@router.get("/search", status_code=200)
def rag_search(q: str, limit: int = 4, x_tenant_code: str | None = Header(default=None)):
    tenant = _require_tenant(x_tenant_code)
    hits = search_chunks(tenant, q, limit=limit)
    return {"tenant_code": tenant, "query": q, "results": hits}
