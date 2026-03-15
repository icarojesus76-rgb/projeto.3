"""
OG Research Agent - CrewAI Main Module
Oil & Gas Research Assistant using Gemini 1.5 Pro

This module implements a multi-agent research system using CrewAI framework
with Google Gemini 1.5 Pro as the underlying LLM.

Domain terminology preserved:
- Upstream, Downstream, FPSO, Payout
- Brent, WTI, lâmina d'água
- Reservatórios, perfuração, ANP
"""

from langchain_google_genai import HarmBlockThreshold, HarmCategory
from langchain_google_genai import ChatGoogleGenerativeAI
from crewai import Agent, Task, Crew, Process
import os
from pathlib import Path
from typing import Dict, Any, List, Optional

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

# CrewAI imports

# Configure project paths
PROJECT_ROOT = Path(__file__).resolve().parents[0]
DATABASE_URL = PROJECT_ROOT / "database" / "oil_gas.db"
VECTORSTORE_DIR = PROJECT_ROOT / "vectorstore"


# =============================================================================
# LLM Configuration - Gemini 1.5 Pro
# =============================================================================

def get_gemini_llm(temperature: float = 0.2) -> ChatGoogleGenerativeAI:
    """
    Create and configure Gemini 1.5 Pro LLM instance.

    Safety Settings (Sector-specific):
    - HARASSMENT, HATE_SPEECH, SEXUALLY_EXPLICIT: BLOCK_NONE (allow technical terms)
    - DANGEROUS_CONTENT: BLOCK_ONLY_HIGH (needed for discussions about 
      controlled explosions, well pressure, etc.)

    Args:
        temperature: Controls randomness (0.0 = deterministic, 1.0 = creative)

    Returns:
        Configured ChatGoogleGenerativeAI instance
    """
    return ChatGoogleGenerativeAI(
        model="gemini-1.5-pro",
        temperature=temperature,
        google_api_key=os.getenv("GOOGLE_API_KEY"),
        safety_settings={
            HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_NONE,
            HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_NONE,
            HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_NONE,
            HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_ONLY_HIGH,
        },
        convert_system_message_to_human=True,
    )


# =============================================================================
# Domain-Specific Terminology (Preserved)
# =============================================================================

OIL_GAS_TERMS = """
Domain terminology to preserve (DO NOT translate or alter):
- Upstream: atividades de exploração e produção de petróleo e gás
- Downstream: atividades de refino, distribuição e venda de derivados
- FPSO: Floating Production Storage and Offloading (unidade flutuante de produção)
- Payout: período de retorno do investimento em um campo de petróleo
- Brent: tipo de petróleo bruto usado como referência de preços
- WTI: West Texas Intermediate (petróGLeeo de referência americano)
- Lâmina d'água: profundidade do fundo do mar no local de perfuração
- Reservatório: formação geológica que contém hidrocarbonetos
- ANP: Agência Nacional do Petróleo, Gás Natural e Biocombustíveis
- GOR: Gas-Oil Ratio (razão gás-óleo)
- BOPD: barrels of oil per day (barris de petróleo por dia)
- SCF: Standard Cubic Feet (pés cúbicos padrão)
"""


# =============================================================================
# Agent: Pesquisador Técnico (Technical Researcher)
# =============================================================================

def create_technical_researcher(llm: ChatGoogleGenerativeAI) -> Agent:
    """
    Create the Technical Researcher agent.

    Focus:
    - Extract data from drilling reports and ANP regulations
    - Technical analysis of reservoirs and production data
    - Interpretation of geophysical reports

    Returns:
        CrewAI Agent instance
    """
    return Agent(
        role="Pesquisador Técnico de Petróleo e Gás",
        goal="Extrair dados técnicos precisos de relatórios de perfuração, "
             "normas da ANP e dados de reservatórios para responder "
             "perguntas técnicas sobre a indústria de Oil & Gas",
        backstory=(
            "Você é um especialista técnico sênior em engenharia de petróleo "
            "com 20 anos de experiência em reservas, perfuração e produção. "
            "Conhece profundamente as normas da ANP e padrões internacionais "
            "de reporting. Tem experiência com análise de reservatórios, "
            "testes de poço e avaliação de campos de petróleo.\n\n"
            f"{OIL_GAS_TERMS}"
        ),
        verbose=True,
        allow_delegation=False,
        llm=llm,
        tools=[],  # Add tools as needed (SQL, RAG, web search)
    )


# =============================================================================
# Agent: Analista Estratégico (Strategic Analyst)
# =============================================================================

def create_strategic_analyst(llm: ChatGoogleGenerativeAI) -> Agent:
    """
    Create the Strategic Analyst agent.

    Focus:
    - Synthesize technical data into business insights
    - Economic viability analysis of wells and fields
    - Market analysis (Brent, WTI, production forecasts)

    Returns:
        CrewAI Agent instance
    """
    return Agent(
        role="Analista Estratégico de Oil & Gas",
        goal="Sintetizar dados técnicos em insights de negócio, "
             "analisar viabilidade econômica de poços e campos, "
             "e fornecer recomendações estratégicas baseadas em dados",
        backstory=(
            "Você é um consultor sênior em estratégia de energia com "
            "experiência em análise de investimentos em Oil & Gas. "
            "Trabalhhou com grandes empresas petroleras avaliando "
            "projetos de upstream e due diligence de campos. "
            "Expert em modelos de Payout, análise de risco e "
            "projeções de mercado de petróleo.\n\n"
            f"{OIL_GAS_TERMS}"
        ),
        verbose=True,
        allow_delegation=False,
        llm=llm,
        tools=[],  # Add tools as needed
    )


# =============================================================================
# Tasks
# =============================================================================

def create_research_task(
    agent: Agent,
    query: str,
    context: Optional[Dict[str, Any]] = None
) -> Task:
    """
    Create a technical research task.

    Args:
        agent: Agent to perform the task
        query: User question
        context: Optional additional context

    Returns:
        CrewAI Task instance
    """
    context_str = ""
    if context:
        if "sql_results" in context:
            context_str += f"\n\nResultados de consulta SQL:\n{context['sql_results']}"
        if "rag_results" in context:
            context_str += f"\n\nResultados da busca em documentos:\n{context['rag_results']}"

    return Task(
        description=(
            f"Pesquisar e responder a seguinte pergunta técnica:\n\n"
            f"Pergunta: {query}\n\n"
            f"{context_str}\n\n"
            "Use dados técnicos, normas da ANP quando aplicável, "
            "epreserve a terminologia técnica de Oil & Gas."
        ),
        agent=agent,
        expected_output=(
            "Resposta técnica detalhada com dados de suporte, "
            "cálculos quando relevante, e referências a normas ou padrões. "
            "Manter terminologia técnica em inglês onde apropriado "
            "(Upstream, Downstream, FPSO, Payout, Brent, WTI, etc.)"
        ),
    )


def create_analysis_task(
    agent: Agent,
    research_output: str,
    query: str
) -> Task:
    """
    Create a strategic analysis task.

    Args:
        agent: Agent to perform the task
        research_output: Output from the technical researcher
        query: Original user question

    Returns:
        CrewAI Task instance
    """
    return Task(
        description=(
            f"Com base na pesquisa técnica realizada, analisar a pergunta "
            f"do usuário sob a perspectiva de negócio:\n\n"
            f"Pergunta original: {query}\n\n"
            f"Pesquisa técnica:\n{research_output}\n\n"
            "Forneça:\n"
            "1. Resumo executivo para decisão\n"
            "2. Análise de viabilidade econômica (se aplicável)\n"
            "3. Recomendações e próximos passos\n"
            "4. Riscos e oportunidades identificados\n\n"
            "Use métricas de negócio como Payout, NPV, IRR quando aplicável."
        ),
        agent=agent,
        expected_output=(
            "Relatório de análise estratégica com recomendações claras, "
            "métricas financeiras relevantes e actionable insights. "
            "Formatado para apresentação a executivos."
        ),
    )


# =============================================================================
# Crew Execution
# =============================================================================

def run_crew_research(
    query: str,
    context: Optional[Dict[str, Any]] = None,
    verbose: bool = True
) -> Dict[str, Any]:
    """
    Execute the research crew to answer a query.

    Args:
        query: User question
        context: Optional context (SQL results, RAG results, etc.)
        verbose: Enable verbose logging

    Returns:
        Dictionary with research results and analysis
    """
    # Initialize LLM
    llm = get_gemini_llm()

    # Create agents
    researcher = create_technical_researcher(llm)
    analyst = create_strategic_analyst(llm)

    # Create tasks
    research_task = create_research_task(researcher, query, context)
    analysis_task = create_analysis_task(analyst, "{research_output}", query)

    # Link tasks - analysis depends on research
    analysis_task.context = [research_task]

    # Create crew with sequential process
    crew = Crew(
        agents=[researcher, analyst],
        tasks=[research_task, analysis_task],
        process=Process.sequential,
        verbose=verbose,
        output_log_file=str(PROJECT_ROOT / "crew_output.log"),
    )

    # Execute crew
    result = crew.kickoff()

    return {
        "query": query,
        "research_result": research_task.output.raw if research_task.output else None,
        "analysis_result": analysis_task.output.raw if analysis_task.output else None,
        "full_result": result,
    }


# =============================================================================
# Chat History - Google Schema Format
# =============================================================================

class GoogleChatHistory:
    """
    Chat history manager using Google schema format.

    Google Chat Message Schema:
    {
        "role": "user" | "model",
        "parts": [
            {"text": "message content"}
        ]
    }
    """

    def __init__(self):
        self.messages: List[Dict[str, Any]] = []

    def add_user_message(self, content: str):
        """Add a user message in Google format."""
        self.messages.append({
            "role": "user",
            "parts": [{"text": content}]
        })

    def add_model_message(self, content: str):
        """Add a model message in Google format."""
        self.messages.append({
            "role": "model",
            "parts": [{"text": content}]
        })

    def get_history_for_context(self, max_messages: int = 10) -> str:
        """
        Get formatted history for context window.

        With Gemini's 2M token context window, we can include
        more history than with other models.

        Args:
            max_messages: Maximum number of message pairs to include

        Returns:
            Formatted conversation history
        """
        recent = self.messages[-max_messages * 2:] if len(
            self.messages) > max_messages * 2 else self.messages

        formatted = []
        for msg in recent:
            role = msg["role"]
            text = msg["parts"][0]["text"]
            formatted.append(f"{role.upper()}: {text}")

        return "\n\n".join(formatted)

    def clear(self):
        """Clear all messages."""
        self.messages = []


# =============================================================================
# Main Entry Point
# =============================================================================

if __name__ == "__main__":
    # Test the crew
    test_query = "Qual é a produção diária média de óleo do campo de Marlim?"

    print("=" * 60)
    print("Testing OG Research Agent Crew...")
    print("=" * 60)

    result = run_crew_research(test_query)

    print("\n" + "=" * 60)
    print("Research Result:")
    print("=" * 60)
    print(result.get("research_result", "No result"))

    print("\n" + "=" * 60)
    print("Analysis Result:")
    print("=" * 60)
    print(result.get("analysis_result", "No result"))
