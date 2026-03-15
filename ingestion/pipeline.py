"""
Document Ingestion Pipeline
Chunks documents and stores them in ChromaDB
"""

import os
import hashlib
import uuid
from typing import Dict, Any, Optional, List
from pathlib import Path

import chromadb
from chromadb.config import Settings
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from dotenv import load_dotenv

from ingestion.loaders import get_loader


load_dotenv()

# Configuration
CHROMA_PATH = os.getenv("CHROMA_PATH", "./vectorstore")
CHROMA_COLLECTION = os.getenv("CHROMA_COLLECTION", "og_technical_docs")
# Map: text-embedding-3-small -> gemini-embedding-001
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")

# Chunking configuration
CHUNK_SIZE = 800
CHUNK_OVERLAP = 100
CHUNK_SEPARATORS = ["\n\n", "\n", ".", " "]

# Supported file extensions
SUPPORTED_EXTENSIONS = [".pdf", ".las", ".docx"]


def get_chroma_client() -> chromadb.PersistentClient:
    """Get ChromaDB persistent client"""
    return chromadb.PersistentClient(
        path=CHROMA_PATH,
        settings=Settings(anonymized_telemetry=False)
    )


def get_or_create_collection() -> chromadb.Collection:
    """Get or create ChromaDB collection"""
    client = get_chroma_client()
    return client.get_or_create_collection(
        name=CHROMA_COLLECTION,
        metadata={"description": "Oil & Gas Technical Documents"}
    )


def compute_hash(content: str) -> str:
    """Compute MD5 hash of content"""
    return hashlib.md5(content.encode()).hexdigest()


def chunk_text(text: str) -> List[str]:
    """
    Split text into chunks using RecursiveCharacterTextSplitter.

    Args:
        text: Text to chunk

    Returns:
        List of text chunks
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=CHUNK_SEPARATORS,
        length_function=len
    )

    return splitter.split_text(text)


def is_duplicate(collection: chromadb.Collection, content_hash: str) -> bool:
    """
    Check if content hash already exists in collection.

    Args:
        collection: ChromaDB collection
        content_hash: MD5 hash of content

    Returns:
        True if duplicate, False otherwise
    """
    try:
        results = collection.get(where={"hash": content_hash})
        return len(results["ids"]) > 0
    except Exception:
        return False


def ingest_document(
    path: str,
    metadata: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Ingest a document into ChromaDB.

    Args:
        path: Path to the document file
        metadata: Metadata including:
            - doc_type: spe_paper, anp_report, reservoir_report, 
                       completion_report, norm, las_log, other
            - field_name: Name of the field
            - well_name: Optional well name
            - year: Publication year
            - source: Source reference ID
            - filename: Original filename

    Returns:
        Dictionary with:
        - ingested: Number of chunks ingested
        - skipped_duplicates: Number of duplicate chunks skipped
        - filename: Document filename
    """
    file_path = Path(path)

    # Validate file exists and extension
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    if file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {file_path.suffix}")

    filename = file_path.name

    # Get appropriate loader
    loader = get_loader(str(file_path))

    # Load document
    raw_chunks = loader.load()

    # Get collection and embeddings (Google Gemini)
    collection = get_or_create_collection()
    embeddings = GoogleGenerativeAIEmbeddings(
        model=EMBEDDING_MODEL, google_api_key=os.getenv("GOOGLE_API_KEY"))

    ingested_count = 0
    skipped_count = 0

    # Process each raw chunk
    for raw_chunk in raw_chunks:
        raw_content = raw_chunk["content"]
        raw_metadata = raw_chunk["metadata"]

        # Chunk the text
        text_chunks = chunk_text(raw_content)

        # Process each chunk
        for chunk_index, chunk_content in enumerate(text_chunks):
            # Compute hash for deduplication
            content_hash = compute_hash(chunk_content)

            # Check for duplicate
            if is_duplicate(collection, content_hash):
                skipped_count += 1
                continue

            # Generate unique ID
            chunk_id = str(uuid.uuid4())

            # Prepare metadata
            chunk_metadata = {
                "hash": content_hash,
                "doc_type": metadata.get("doc_type", "other"),
                "field_name": metadata.get("field_name", ""),
                "well_name": metadata.get("well_name", ""),
                "year": metadata.get("year", 0),
                "source": metadata.get("source", filename),
                "filename": filename,
                "page": raw_metadata.get("page", 0),
                "has_tables": raw_metadata.get("has_tables", False),
                "chunk_index": chunk_index,
                "total_chunks": len(text_chunks)
            }

            # Add to collection
            try:
                collection.add(
                    ids=[chunk_id],
                    documents=[chunk_content],
                    metadatas=[chunk_metadata]
                )
                ingested_count += 1
            except Exception as e:
                print(f"Error adding chunk {chunk_index}: {str(e)}")
                continue

    return {
        "ingested": ingested_count,
        "skipped_duplicates": skipped_count,
        "filename": filename
    }


def get_collection_stats() -> Dict[str, Any]:
    """
    Get statistics about the knowledge base.

    Returns:
        Dictionary with collection statistics
    """
    try:
        collection = get_or_create_collection()
        total_chunks = collection.count()

        # Get breakdown by doc_type
        try:
            results = collection.get(include=["metadatas"])
            doc_type_counts = {}

            for meta in results.get("metadatas", []):
                doc_type = meta.get("doc_type", "unknown")
                doc_type_counts[doc_type] = doc_type_counts.get(
                    doc_type, 0) + 1

            return {
                "total_chunks": total_chunks,
                "by_doc_type": doc_type_counts,
                "collection_name": CHROMA_COLLECTION
            }
        except Exception:
            return {
                "total_chunks": total_chunks,
                "by_doc_type": {},
                "collection_name": CHROMA_COLLECTION
            }

    except Exception as e:
        return {
            "error": str(e),
            "total_chunks": 0,
            "by_doc_type": {},
            "collection_name": CHROMA_COLLECTION
        }


def clear_collection() -> int:
    """
    Clear all documents from the collection.

    Returns:
        Number of documents deleted
    """
    try:
        collection = get_or_create_collection()
        count = collection.count()
        collection.delete(where={})
        return count
    except Exception:
        return 0
