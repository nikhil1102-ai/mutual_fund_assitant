import os
import datetime
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request
from pydantic import BaseModel

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

from src.response.formatter import success_response, rejection_response, fallback_response
from src.query.pipeline import process_query
from src.retrieval.retriever import Retriever
from src.generation.prompt_builder import build_prompt, clean_answer
from src.generation.llm_client import get_llm_client, LLMGenerationError
from src.guardrails.pipeline import run_guardrails
from src.config.schemes import SCHEME_REGISTRY
from src.config.settings import get_settings
from src.retrieval.vector_store import VectorStore
from src.ingestion.pipeline import run_pipeline


router = APIRouter()


class QueryRequest(BaseModel):
    query: str


class IngestRequest(BaseModel):
    scheme_id: Optional[str] = None


@router.post("/query")
@limiter.limit("60/minute")
async def query_endpoint(request: Request, query_request: QueryRequest):
    # 2. Query Processing Pipeline
    query_res = process_query(query_request.query)
    if query_res.status == "reject":
        _rejection_messages = {
            "off_topic":              "Sorry, I cannot provide any information for your query as this is not related to supported mutual funds.",
            "investment_advice":      "I'm unable to provide investment advice or recommendations. Please consult a qualified financial advisor.",
            "performance_comparison": "I cannot compare, rank, or predict returns between funds. Please refer to official fund documents for performance data.",
            "pii_detected":           "Your query appears to contain personal information (PAN, Aadhaar, phone, etc.). Please remove any personal details and try again.",
            "out_of_scope":           "Sorry, I cannot provide any information for your query as this is not related to supported mutual funds.",
        }
        reason = query_res.rejection_reason or "unknown"
        message = _rejection_messages.get(reason, "Sorry, I cannot provide any information for your query as this is not related to supported mutual funds.")
        return rejection_response(reason=reason, message=message)

    # 3. Retriever
    retriever = Retriever()
    chunks = retriever.retrieve(
        query=query_request.query,
        scheme_identifier=query_res.scheme_match.scheme_identifier if query_res.scheme_match else None,
        amc_name=query_res.scheme_match.amc_name if query_res.scheme_match else None,
        faq_category=query_res.query_class.name if query_res.query_class else None
    )
    if not chunks:
        return fallback_response()

    # 4. LLM Generate
    try:
        messages = build_prompt(
            user_query=query_request.query,
            chunks=chunks,
            scheme_name=query_res.scheme_match.scheme_name if query_res.scheme_match else "",
            amc_name=query_res.scheme_match.amc_name if query_res.scheme_match else ""
        )
        llm = get_llm_client()
        raw_answer = clean_answer(llm.generate(messages))
    except LLMGenerationError:
        return fallback_response()

    # 5. Guardrail pipeline
    guard_res = run_guardrails(raw_answer, chunks)
    if guard_res.status == "fallback":
        # Return the fallback answer with whatever source info is available
        # so the user can at least see the reference URL to look up the info.
        return {
            "status": "fallback",
            "answer": guard_res.final_answer,
            "source": {
                "url": guard_res.source_url,
                "title": guard_res.source_title,
            },
            "last_updated": guard_res.last_updated,
            "scheme": query_res.scheme_match.scheme_name if query_res.scheme_match else "",
            "amc": query_res.scheme_match.amc_name if query_res.scheme_match else "",
            "message": "The information was not found in the available context. Please refer to the source URL for the latest details.",
        }
    
    if guard_res.status == "replaced":
        reason = "unknown"
        if "advice" in guard_res.validators_triggered:
            reason = "investment_advice"
        elif "performance" in guard_res.validators_triggered:
            reason = "performance_comparison"
        elif "scope" in guard_res.validators_triggered:
            reason = "out_of_scope"
        return rejection_response(reason=reason, message=guard_res.final_answer)

    # 6. Success
    return success_response(
        answer=guard_res.final_answer,
        source_url=guard_res.source_url,
        source_title=guard_res.source_title,
        last_updated=guard_res.last_updated,
        scheme=query_res.scheme_match.scheme_name if query_res.scheme_match else "",
        amc=query_res.scheme_match.amc_name if query_res.scheme_match else ""
    )


@router.get("/schemes")
async def schemes_endpoint():
    schemes = []
    for sid, s in SCHEME_REGISTRY.items():
        schemes.append({
            "id": sid,
            "name": s.canonical_name,
            "amc": s.amc_name,
            "groww_url": s.groww_url
        })
    return {"schemes": schemes}


@router.get("/health")
async def health_endpoint():
    settings = get_settings()
    vs = VectorStore(path=settings.vector_db_path)
    vs_ok = vs.health_check()

    try:
        get_llm_client()
        llm_ok = True
    except Exception:
        llm_ok = False

    status = "ok" if (vs_ok and llm_ok) else "degraded"

    return {
        "status": status,
        "vector_store": "ok" if vs_ok else "error",
        "llm": "ok" if llm_ok else "error",
        "chunk_count": vs.count() if vs_ok else 0,
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()
    }


@router.post("/ingest")
async def ingest_endpoint(
    background_tasks: BackgroundTasks,
    request: Optional[IngestRequest] = None,
    x_admin_key: str = Header(None)
):
    expected_key = os.getenv("ADMIN_API_KEY", "")
    if not expected_key or x_admin_key != expected_key:
        raise HTTPException(status_code=401, detail="Unauthorized")

    scheme_ids = [request.scheme_id] if request and request.scheme_id else None

    # Start ingestion in background.
    # run_pipeline(scheme_ids=..., dry_run=False, force_refresh=True)
    background_tasks.add_task(run_pipeline, scheme_ids, False, True)

    schemes_to_process = scheme_ids if scheme_ids else list(SCHEME_REGISTRY.keys())
    return {
        "status": "started",
        "schemes": schemes_to_process
    }
