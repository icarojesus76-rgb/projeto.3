"""OG Research Agent - Ingestion package"""

from ingestion.pipeline import ingest_document, get_collection_stats
from ingestion.loaders import get_loader

__all__ = ["ingest_document", "get_collection_stats", "get_loader"]
