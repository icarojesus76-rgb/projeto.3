"""
FastAPI Wrapper for OG Research Agent
REST API endpoints
"""

from fastapi.middleware.cors import CORSMiddleware
import os
import json
from typing import Dict, Any, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import create_engine, text
from pydantic import BaseModel
import pandas as pd
from dotenv import load_dotenv

from agent.graph import get_graph, run_agent_sync
from ingestion.pipeline import ingest_document, get_collection_stats
from tools.rag_tool import technical_rag_tool


load_dotenv()

# Database URL
DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://oguser:ogpass@localhost:5432/og_production")


# Pydantic models
class QueryRequest(BaseModel):
    """Request model for /query endpoint"""
    query: str
    thread_id: Optional[str] = "default"
    filters: Optional[Dict[str, Any]] = None


class KBStatsResponse(BaseModel):
    """Response model for /kb/stats endpoint"""
    total_chunks: int
    by_doc_type: Dict[str, int]
    collection_name: str


class IngestResponse(BaseModel):
    """Response model for /ingest endpoint"""
    ingested: int
    skipped: int
    filename: str


class HealthResponse(BaseModel):
    """Response model for /health endpoint"""
    chromadb: str
    postgresql: str
    gemini: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    print("Starting OG Research Agent API...")
    yield
    # Shutdown
    print("Shutting down OG Research Agent API...")


# Create FastAPI app
app = FastAPI(
    title="OG Research Agent API",
    description="Oil & Gas Research Agent with LangGraph, ChromaDB, and PostgreSQL",
    version="1.0.0",
    lifespan=lifespan
)


# Add CORS middleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# SSE helper
def sse_event(event_type: str, data: Any) -> str:
    """Create SSE event string"""
    return f"event: {event_type}\ndata: {json.dumps(data)}\n\n"


@app.post("/query")
async def query(request: QueryRequest):
    """
    Query endpoint with Server-Sent Events streaming.

    Args:
        request: QueryRequest with query, optional thread_id and filters

    Returns:
        StreamingResponse with SSE events
    """
    query_text = request.query
    thread_id = request.thread_id or "default"
    filters = request.filters or {}

    async def generate():
        # Send start event
        yield sse_event("start", {"query": query_text})

        try:
            # Run the agent
            graph = get_graph()

            # Initial state
            initial_state = {
                "query": query_text,
                "next_step": "",
                "context": [],
                "sources": [],
                "sql_query": "",
                "dataframe": None,
                "final_answer": "",
                "confidence": 0.0,
                "followup_questions": []
            }

            # Run router
            from agent.router import router_node
            router_result = router_node(initial_state)

            yield sse_event("node", {"node": "router", "result": router_result})

            next_step = router_result.get("next_step", "rag")

            # Execute appropriate route
            if next_step == "rag":
                from agent.nodes import rag_retriever_node, synthesizer_node

                rag_result = rag_retriever_node(initial_state, filters)
                yield sse_event("node", {"node": "rag_retriever", "result": rag_result})

                final_state = {**initial_state, **rag_result}
                synth_result = synthesizer_node(final_state)
                result = {**final_state, **synth_result}

            elif next_step == "sql":
                from agent.nodes import sql_querier_node, synthesizer_node

                sql_result = sql_querier_node(initial_state)
                yield sse_event("node", {"node": "sql_querier", "result": sql_result})

                final_state = {**initial_state, **sql_result}
                synth_result = synthesizer_node(final_state)
                result = {**final_state, **synth_result}

            elif next_step == "hybrid":
                from agent.nodes import rag_retriever_node, sql_querier_node, synthesizer_node

                rag_result = rag_retriever_node(initial_state, filters)
                yield sse_event("node", {"node": "rag_retriever", "result": rag_result})

                sql_result = sql_querier_node(initial_state)
                yield sse_event("node", {"node": "sql_querier", "result": sql_result})

                combined_context = rag_result.get(
                    "context", []) + sql_result.get("context", [])
                combined_sources = rag_result.get(
                    "sources", []) + sql_result.get("sources", [])

                final_state = {
                    **initial_state,
                    "context": combined_context,
                    "sources": combined_sources,
                    "sql_query": sql_result.get("sql_query", ""),
                    "dataframe": sql_result.get("dataframe")
                }

                synth_result = synthesizer_node(final_state)
                result = {**final_state, **synth_result}

            else:  # web
                from agent.nodes import web_searcher_node, synthesizer_node

                web_result = web_searcher_node(initial_state)
                yield sse_event("node", {"node": "web_searcher", "result": web_result})

                final_state = {**initial_state, **web_result}
                synth_result = synthesizer_node(final_state)
                result = {**final_state, **synth_result}

            yield sse_event("node", {"node": "synthesizer", "result": synth_result})

            # Stream the final answer
            final_answer = result.get("final_answer", "")
            for i in range(0, len(final_answer), 50):
                chunk = final_answer[i:i+50]
                yield sse_event("token", {"token": chunk})

            # Send final result
            yield sse_event("final", {
                "answer": final_answer,
                "sources": result.get("sources", []),
                "confidence": result.get("confidence", 0.0),
                "followup_questions": result.get("followup_questions", []),
                "sql_query": result.get("sql_query", "")
            })

        except Exception as e:
            yield sse_event("error", {"error": str(e)})

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        }
    )


@app.get("/kb/stats", response_model=KBStatsResponse)
async def kb_stats():
    """
    Get knowledge base statistics.

    Returns:
        KBStatsResponse with collection stats
    """
    try:
        stats = get_collection_stats()

        return KBStatsResponse(
            total_chunks=stats.get("total_chunks", 0),
            by_doc_type=stats.get("by_doc_type", {}),
            collection_name=stats.get("collection_name", "")
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/ingest", response_model=IngestResponse)
async def ingest(
    file: UploadFile = File(...),
    doc_type: str = Form(...),
    field_name: str = Form(""),
    well_name: str = Form(""),
    year: int = Form(2024),
    source: str = Form("")
):
    """
    Ingest a document into the knowledge base.

    Args:
        file: Uploaded file (PDF, LAS, or DOCX)
        doc_type: Document type
        field_name: Field name
        well_name: Well name (optional)
        year: Publication year
        source: Source reference

    Returns:
        IngestResponse with ingestion results
    """
    # Save uploaded file
    temp_path = f"/tmp/{file.filename}"

    try:
        with open(temp_path, "wb") as f:
            content = await file.read()
            f.write(content)

        # Prepare metadata
        metadata = {
            "doc_type": doc_type,
            "field_name": field_name,
            "well_name": well_name,
            "year": year,
            "source": source or file.filename,
            "filename": file.filename
        }

        # Ingest document
        result = ingest_document(temp_path, metadata)

        return IngestResponse(
            ingested=result.get("ingested", 0),
            skipped=result.get("skipped_duplicates", 0),
            filename=result.get("filename", file.filename)
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    finally:
        # Clean up temp file
        if os.path.exists(temp_path):
            os.remove(temp_path)


@app.get("/health", response_model=HealthResponse)
async def health():
    """
    Health check endpoint.

    Returns:
        HealthResponse with status of each service
    """
    status = {
        "chromadb": "unknown",
        "postgresql": "unknown",
        "gemini": "unknown"
    }

    # Check ChromaDB
    try:
        stats = get_collection_stats()
        if "error" not in stats:
            status["chromadb"] = "healthy"
        else:
            status["chromadb"] = "unhealthy"
    except Exception:
        status["chromadb"] = "unhealthy"

    # Check PostgreSQL
    try:
        engine = create_engine(DATABASE_URL)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        status["postgresql"] = "healthy"
        engine.dispose()
    except Exception:
        status["postgresql"] = "unhealthy"

    # Check Google Gemini
    try:
        import google.generativeai as genai
        genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
        # Try to list models
        list(genai.list_models())
        status["gemini"] = "healthy"
    except Exception:
        status["gemini"] = "unhealthy"

    return HealthResponse(**status)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
