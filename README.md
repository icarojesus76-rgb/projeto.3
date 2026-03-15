# 🛢️ OG Research Agent

Production-ready Oil & Gas Research AI Agent using LangGraph, LangChain, ChromaDB, PostgreSQL, and Streamlit.

## Features

- **Multi-source queries**: Production data (SQL), technical documents (RAG), and web search
- **Intelligent routing**: Automatically classifies queries to use the right data source
- **Production data**: PostgreSQL database with synthetic well production data
- **Technical knowledge base**: ChromaDB vector store for technical documents
- **Interactive UI**: Streamlit interface with chat, charts, and execution traces
- **REST API**: FastAPI wrapper with SSE streaming

## Quick Start

### Prerequisites

- Python 3.10+
- PostgreSQL 16
- Docker (optional, for containerized deployment)

### Setup

1. Clone and install dependencies:

```bash
cd og-research-agent
cp .env.example .env
# Edit .env with your API keys
pip install -r requirements.txt
```

2. Start PostgreSQL and seed database:

```bash
docker-compose up postgres -d
python database/seed.py
```

3. Start the Streamlit UI:

```bash
streamlit run ui/app.py
```

## Example Queries

### SQL Queries (Production Data)

- "What is the average daily oil production of Marlim field in the last 3 months?"
- "Which wells have water cut above 80%?"
- "Show me the production history of well 1-MLS-001 for the last 6 months"

### RAG Queries (Technical Documents)

- "What is the recommended perforation strategy for pre-salt reservoirs?"
- "Explain the difference between PBU and DST pressure tests"
- "What are the main causes of GOR increase in mature fields?"

### Hybrid Queries

- "Why is the GOR increasing in Marlim wells and what can be done about it?"
- "Compare Tupi and Marlim fields performance and explain the differences"

### Web Queries

- "What are the latest ANP regulations for pre-salt production?"
- "Current Brent crude oil price and market outlook"

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      User Interface                          │
│                   (Streamlit / FastAPI)                     │
└─────────────────────────┬───────────────────────────────────┘
                          │
┌─────────────────────────▼───────────────────────────────────┐
│                    LangGraph Agent                           │
│  ┌─────────┐    ┌─────────────┐    ┌─────────────────────┐ │
│  │ Router  │───▶│   RAG Node  │    │    SQL Node         │ │
│  │ (LLM)   │    │  (ChromaDB) │    │  (PostgreSQL)       │ │
│  └─────────┘    └─────────────┘    └─────────────────────┘ │
│       │                  │                      │            │
│       └──────────────────┼──────────────────────┘            │
│                          ▼                                   │
│                  ┌─────────────┐                            │
│                  │ Synthesizer │                            │
│                  │   (LLM)     │                            │
│                  └─────────────┘                            │
└─────────────────────────────────────────────────────────────┘
```

## Project Structure

```
og-research-agent/
├── agent/              # LangGraph agent components
│   ├── graph.py       # StateGraph assembly
│   ├── state.py       # ResearchState TypedDict
│   ├── nodes.py       # Graph nodes
│   └── router.py      # Query classifier
├── tools/             # Agent tools
│   ├── sql_tool.py    # NL-to-SQL
│   ├── rag_tool.py   # ChromaDB search
│   └── web_tool.py   # Web search
├── ingestion/         # Document ingestion
│   ├── pipeline.py    # Ingestion pipeline
│   ├── loaders.py     # PDF/LAS/DOCX loaders
│   └── cli.py         # CLI
├── database/          # Database
│   ├── schema.sql     # PostgreSQL schema
│   └── seed.py        # Synthetic data
├── ui/                # Streamlit UI
│   ├── app.py         # Main app
│   └── components/    # UI components
├── api/               # FastAPI
│   └── main.py        # API endpoints
└── docker-compose.yml # Services
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/query` | POST | Query with SSE streaming |
| `/kb/stats` | GET | Knowledge base stats |
| `/ingest` | POST | Upload document |
| `/health` | GET | Health check |

## Deployment

### Docker Compose

```bash
docker-compose up -d
```

### Manual

```bash
# Start services
docker-compose up postgres chromadb -d

# Install and run
pip install -r requirements.txt
python database/seed.py
streamlit run ui/app.py
```

## Environment Variables

```env
OPENAI_API_KEY=sk-...
TAVILY_API_KEY=tvly-...
LANGCHAIN_API_KEY=ls-...
DATABASE_URL=postgresql://oguser:ogpass@localhost:5432/og_production
CHROMA_PATH=./vectorstore
LLM_MODEL=gpt-4o
ROUTER_MODEL=gpt-4o-mini
```

## License

MIT
