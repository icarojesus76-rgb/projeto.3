"""
RAG Tool for Technical Document Search
ChromaDB semantic search with OpenAI embeddings
"""

import os
from typing import Dict, Any, List, Optional

import chromadb
from chromadb.config import Settings
from langchain_google_genai import GoogleGenerativeAIEmbeddings, ChatGoogleGenerativeAI
from dotenv import load_dotenv


load_dotenv()

# Configuration
CHROMA_PATH = os.getenv("CHROMA_PATH", "./vectorstore")
CHROMA_COLLECTION = os.getenv("CHROMA_COLLECTION", "og_technical_docs")
# Map: text-embedding-3-small -> gemini-embedding-001
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
# Map: gpt-4o -> gemini-1.0-pro (free tier compatible)
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-1.0-pro")

# Retrieval configuration
N_RESULTS = 3  # Reduced for free tier quota
DISTANCE_THRESHOLD = 0.45
MIN_CHUNKS_THRESHOLD = 2
MAX_CHUNKS_RETURN = 3  # Reduced for free tier quota


# RAG synthesis prompt
RAG_SYNTHESIS_PROMPT = """You are a petroleum engineering research assistant. 
Answer the user's question using ONLY the provided context from technical documents.

Requirements:
1. Answer only from the provided context
2. Use correct petroleum engineering terminology and units (bbl, Mcf, psi, API°, scf/bbl)
3. Cite sources inline as [Source: filename, p.X]
4. If the information is not available in the context, state "Information not available in knowledge base"
5. Suggest related documents or topics if the answer is partial

Context from knowledge base:
{context}

User question: {question}

Provide a comprehensive answer:"""


def get_chroma_client() -> chromadb.PersistentClient:
    """Get ChromaDB persistent client"""
    return chromadb.PersistentClient(
        path=CHROMA_PATH,
        settings=Settings(anonymized_telemetry=False)
    )


def get_collection() -> chromadb.Collection:
    """Get ChromaDB collection"""
    client = get_chroma_client()
    return client.get_or_create_collection(
        name=CHROMA_COLLECTION,
        metadata={"description": "Oil & Gas Technical Documents"}
    )


def format_chunk(doc: str, metadata: dict) -> str:
    """Format a retrieved chunk for display"""
    source = metadata.get("source", "Unknown")
    doc_type = metadata.get("doc_type", "other")
    field_name = metadata.get("field_name", "N/A")
    page = metadata.get("page", 0)

    return f"[Source: {source} | Type: {doc_type} | Field: {field_name} | p.{page}]\n{doc}"


def retrieve_documents(
    query: str,
    filters: Optional[Dict[str, Any]] = None,
    n_results: int = N_RESULTS
) -> tuple[List[Dict[str, Any]], int]:
    """
    Retrieve relevant documents from ChromaDB.

    Args:
        query: Search query
        filters: Optional metadata filters (field_name, doc_type, year_min)
        n_results: Number of results to retrieve

    Returns:
        Tuple of (list of filtered chunks, total retrieved before filter)
    """
    try:
        collection = get_collection()
    except Exception as e:
        return [], 0

    # Prepare where filter
    where_filter = {}
    if filters:
        if filters.get("field_name"):
            where_filter["field_name"] = filters["field_name"]
        if filters.get("doc_type"):
            doc_types = filters["doc_type"]
            if isinstance(doc_types, str):
                doc_types = [doc_types]
            # ChromaDB doesn't support IN directly, so we'll filter after
        if filters.get("year_min"):
            where_filter["year"] = {"$gte": filters["year_min"]}

    # Get embeddings (Google Gemini)
    embeddings = GoogleGenerativeAIEmbeddings(
        model=EMBEDDING_MODEL, google_api_key=os.getenv("GOOGLE_API_KEY"))
    query_embedding = embeddings.embed_query(query)

    # Query collection
    try:
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            where=where_filter if where_filter else None,
            include=["documents", "metadatas", "distances"]
        )
    except Exception as e:
        print(f"Error querying collection: {e}")
        return [], 0

    if not results or not results.get("documents"):
        return [], 0

    # Extract results
    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    # Filter by distance threshold and post-filter doc_type
    filtered_chunks = []
    for i, (doc, metadata, distance) in enumerate(zip(documents, metadatas, distances)):
        # Apply distance filter
        if distance >= DISTANCE_THRESHOLD:
            continue

        # Apply doc_type filter if specified
        if filters and filters.get("doc_type"):
            doc_types = filters["doc_type"]
            if isinstance(doc_types, str):
                doc_types = [doc_types]
            if metadata.get("doc_type") not in doc_types:
                continue

        filtered_chunks.append({
            "content": doc,
            "metadata": metadata,
            "distance": distance
        })

    # Sort by distance and return top results
    filtered_chunks.sort(key=lambda x: x["distance"])
    return filtered_chunks[:MAX_CHUNKS_RETURN], len(filtered_chunks)


def synthesize_answer(
    question: str,
    chunks: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Synthesize an answer from retrieved chunks using LLM.

    Args:
        question: User question
        chunks: Retrieved document chunks

    Returns:
        Dictionary with synthesized answer, sources, and confidence
    """
    if not chunks:
        return {
            "text": "No relevant documents found in knowledge base.",
            "sources": [],
            "confidence": 0.0,
            "chunks_retrieved": 0
        }

    # Format context from chunks
    context_parts = []
    sources = []

    for chunk in chunks:
        content = chunk["content"]
        metadata = chunk["metadata"]

        context_parts.append(format_chunk(content, metadata))

        # Collect unique sources
        source = metadata.get("source", "Unknown")
        if source not in sources:
            sources.append(source)

    context = "\n\n---\n\n".join(context_parts)

    # Generate answer using LLM (Google Gemini - free tier)
    llm = ChatGoogleGenerativeAI(
        model=LLM_MODEL,
        temperature=0,
        max_output_tokens=512,
        google_api_key=os.getenv("GOOGLE_API_KEY")
    )

    prompt = RAG_SYNTHESIS_PROMPT.format(context=context, question=question)
    response = llm.invoke(prompt)

    # Calculate confidence based on chunks retrieved
    chunks_retrieved = len(chunks)
    if chunks_retrieved >= 5:
        confidence = 0.9
    elif chunks_retrieved >= 3:
        confidence = 0.7
    elif chunks_retrieved >= 1:
        confidence = 0.5
    else:
        confidence = 0.2

    return {
        "text": response.content,
        "sources": sources,
        "confidence": confidence,
        "chunks_retrieved": chunks_retrieved
    }


def technical_rag_tool(
    question: str,
    filters: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Search technical documents in the knowledge base and synthesize an answer.

    This tool searches ChromaDB for relevant technical documents about oil and gas,
    including SPE papers, ANP reports, reservoir reports, completion reports,
    LAS logs, and other technical documentation.

    Args:
        question: Natural language question about petroleum engineering topics.
                  Examples:
                  - "What is the recommended perforation strategy for pre-salt reservoirs?"
                  - "Explain the difference between PBU and DST pressure tests"
                  - "What are the main causes of GOR increase in mature fields?"
        filters: Optional filters including:
                 - field_name: Filter by field name
                 - doc_type: Filter by document type (spe_paper, anp_report, etc.)
                 - year_min: Minimum publication year

    Returns:
        Dictionary containing:
        - text: Synthesized answer from the knowledge base
        - sources: List of source citations
        - confidence: Confidence score (0.0 to 1.0)
        - chunks_retrieved: Number of relevant chunks found
    """
    # Retrieve documents
    chunks, total_retrieved = retrieve_documents(question, filters)

    # Flag low confidence if fewer than threshold
    if len(chunks) < MIN_CHUNKS_THRESHOLD:
        low_confidence_flag = True
    else:
        low_confidence_flag = False

    # Synthesize answer
    result = synthesize_answer(question, chunks)

    # Adjust confidence if low retrieval
    if low_confidence_flag and result["confidence"] > 0.3:
        result["confidence"] = 0.3

    return result


# For direct testing
if __name__ == "__main__":
    test_questions = [
        "What is the recommended perforation strategy for pre-salt reservoirs?",
        "Explain the difference between PBU and DST pressure tests"
    ]

    for q in test_questions:
        print(f"\n{'='*60}")
        print(f"Question: {q}")
        print('='*60)
        result = technical_rag_tool(q)
        print(f"Answer:\n{result['text']}")
        print(f"\nSources: {result['sources']}")
        print(f"Confidence: {result['confidence']}")
        print(f"Chunks retrieved: {result['chunks_retrieved']}")
