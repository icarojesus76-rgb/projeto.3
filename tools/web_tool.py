"""
Web Search Tool using Tavily API
For recent news, regulations, and current market data
"""

import os
from typing import Dict, Any, List, Optional
from datetime import datetime

from tavily import TavilyClient
from langchain_core.tools import tool
from dotenv import load_dotenv


load_dotenv()

# Configuration
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")

# Search configuration
MAX_RESULTS = 5
SEARCH_DEPTH = "advanced"

# Include domains for oil and gas
INCLUDE_DOMAINS = [
    "spe.org",
    "onepetro.org",
    "anp.gov.br",
    "rigzone.com",
    "offshore-mag.com",
    "ogj.com",
    "reuters.com",
    "bloomberg.com"
]


def format_search_results(results: List[Dict[str, Any]]) -> str:
    """Format search results as markdown"""
    if not results:
        return "No results found."

    formatted = []

    for i, result in enumerate(results, 1):
        title = result.get("title", "Untitled")
        url = result.get("url", "")
        content = result.get("content", "")
        published_date = result.get("published_date", "")

        formatted.append(f"### {i}. {title}")

        if published_date:
            formatted.append(f"**Date:** {published_date}")

        formatted.append(f"**URL:** {url}")
        formatted.append(f"\n{content}")
        formatted.append("\n" + "-" * 40 + "\n")

    return "\n".join(formatted)


@tool
def web_search_tool(query: str) -> Dict[str, Any]:
    """
    Search the web for recent information about oil and gas topics.

    This tool uses Tavily to search for recent news, regulations, market data,
    and current events in the oil and gas industry. Use this for:
    - Current oil prices and market outlook
    - Recent ANP regulations
    - New discoveries and field developments
    - Industry events after knowledge cutoff
    - Current news about oil companies

    Args:
        query: Search query about oil and gas topics.
               Examples:
               - "What are the latest ANP regulations for pre-salt production?"
               - "Current Brent crude oil price and market outlook"
               - "Recent oil discovery Brazil 2024"

    Returns:
        Dictionary containing:
        - text: Formatted markdown with search results
        - sources: List of source URLs
        - confidence: Confidence score (typically 0.7-0.9 for web search)
        - results_count: Number of results found
    """
    if not TAVILY_API_KEY:
        return {
            "text": "Error: TAVILY_API_KEY not configured. Please set the environment variable.",
            "sources": [],
            "confidence": 0.0,
            "results_count": 0
        }

    try:
        client = TavilyClient(api_key=TAVILY_API_KEY)

        # Execute search
        response = client.search(
            query=query,
            max_results=MAX_RESULTS,
            search_depth=SEARCH_DEPTH,
            include_domains=INCLUDE_DOMAINS
        )

        results = response.get("results", [])

        if not results:
            return {
                "text": f"No results found for query: {query}",
                "sources": [],
                "confidence": 0.3,
                "results_count": 0
            }

        # Format results
        formatted_text = format_search_results(results)

        # Extract sources
        sources = [r.get("url", "") for r in results if r.get("url")]

        # Calculate confidence based on results
        if len(results) >= 5:
            confidence = 0.9
        elif len(results) >= 3:
            confidence = 0.7
        else:
            confidence = 0.5

        return {
            "text": formatted_text,
            "sources": sources,
            "confidence": confidence,
            "results_count": len(results)
        }

    except Exception as e:
        return {
            "text": f"Error performing web search: {str(e)}",
            "sources": [],
            "confidence": 0.0,
            "results_count": 0
        }


# For direct testing
if __name__ == "__main__":
    test_queries = [
        "Current Brent crude oil price 2024",
        "ANP Brazil pre-salt regulations 2024"
    ]

    for q in test_queries:
        print(f"\n{'='*60}")
        print(f"Query: {q}")
        print('='*60)
        result = web_search_tool.invoke(q)
        print(result["text"])
        print(f"\nSources: {result['sources']}")
        print(f"Confidence: {result['confidence']}")
