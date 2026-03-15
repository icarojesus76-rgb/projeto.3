"""OG Research Agent - CrewAI Module"""

from crew.main import (
    get_gemini_llm,
    create_technical_researcher,
    create_strategic_analyst,
    run_crew_research,
    GoogleChatHistory,
    OIL_GAS_TERMS,
)

__all__ = [
    "get_gemini_llm",
    "create_technical_researcher",
    "create_strategic_analyst",
    "run_crew_research",
    "GoogleChatHistory",
    "OIL_GAS_TERMS",
]
