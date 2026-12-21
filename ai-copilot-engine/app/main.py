import hashlib
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from app.auth import AskReq, get_current_user, require_tenant_membership, router as auth_router
from app.config import settings
from app.db import init_auth_db
from app.security import write_audit
from app.sql_agent import ask_erp_sql

app = FastAPI(title="JouleLite Copilot API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.frontend_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return resp

@app.on_event("startup")
def on_startup():
    init_auth_db()

app.include_router(auth_router)

@app.get("/health")
def health():
    return {"status": "ok", "model": settings.llm_model}

@app.post("/ask")
def ask(req: AskReq, request: Request, user: dict = Depends(get_current_user)):
    require_tenant_membership(user["sub"], req.tenant_code)
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    try:
        result = ask_erp_sql(req.question, req.tenant_code)
        rag_context, rag_hits = format_rag_context(req.tenant_code, req.question, limit=4)
        if isinstance(result, dict):
            result["rag_context"] = rag_context
            result["rag_citations"] = rag_hits
        sql_hash = hashlib.sha256(result["sql"].encode("utf-8")).hexdigest()[:16]
        write_audit(
            "copilot.ask",
            "ok",
            user_id=user["sub"],
            tenant_code=req.tenant_code,
            ip=ip,
            user_agent=ua,
            meta={"sql_hash": sql_hash, "row_count": len(result["rows"])},
        )
        return result
    except Exception as exc:
        write_audit("copilot.ask", "error", user_id=user["sub"], tenant_code=req.tenant_code, ip=ip, user_agent=ua)
        raise HTTPException(status_code=400, detail=str(exc))

from app.auth_reset import router as auth_reset_router
app.include_router(auth_reset_router)

from app.rag_routes import router as rag_router
from app.rag_store import format_rag_context
app.include_router(rag_router)
