.PHONY: setup ingest dev api studio db all test clean help

help:
	@echo "OG Research Agent - Makefile Commands"
	@echo ""
	@echo "  make setup    - Install dependencies and seed database"
	@echo "  make ingest  - Run ingestion pipeline"
	@echo "  make dev     - Start Streamlit development server"
	@echo "  make api     - Start FastAPI server"
	@echo "  make studio  - Start LangGraph Studio"
	@echo "  make db      - Start PostgreSQL with Docker"
	@echo "  make all     - Start all services with Honcho"
	@echo "  make test    - Run tests"
	@echo "  make clean   - Clean up generated files"

setup:
	@echo "Setting up OG Research Agent..."
	cp .env.example .env
	pip install -r requirements.txt
	python database/seed.py

ingest:
	@echo "Running ingestion pipeline..."
	python -m ingestion.cli ingest --path ./documents

dev:
	@echo "Starting Streamlit development server..."
	streamlit run ui/app.py --server.port 8501

api:
	@echo "Starting FastAPI server..."
	uvicorn api.main:app --reload --port 8080

studio:
	@echo "Starting LangGraph Studio..."
	langgraph dev --port 8123

db:
	@echo "Starting PostgreSQL with Docker..."
	docker-compose up postgres -d

all:
	@echo "Starting all services with Honcho..."
	honcho start

test:
	@echo "Running tests..."
	python -m pytest tests/ -v

clean:
	@echo "Cleaning up..."
	rm -rf checkpoints.db
	rm -rf vectorstore
	rm -rf __pycache__
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
