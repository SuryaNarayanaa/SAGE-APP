#!/bin/bash

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "=========================================="
echo "Starting SAGE Services"
echo "=========================================="
echo ""

echo "Starting Neo4j (Docker)..."
docker-compose up -d neo4j

echo "Waiting for Neo4j to be healthy..."
max_attempts=60
attempt=0
while [ $attempt -lt $max_attempts ]; do
    neo4j_status=$(docker inspect -f '{{.State.Health.Status}}' sage-neo4j 2>/dev/null || echo "starting")
    if [ "$neo4j_status" = "healthy" ]; then
        echo "✓ Neo4j is ready"
        break
    fi
    attempt=$((attempt + 1))
    echo "Waiting for Neo4j... ($attempt/$max_attempts)"
    sleep 2
done

if [ "$neo4j_status" != "healthy" ]; then
    echo "⚠ Neo4j may not be fully ready yet"
fi

echo ""
echo "Starting Ollama..."
if ! curl -s http://localhost:11434 > /dev/null 2>&1; then
    if command -v ollama &> /dev/null; then
        ollama serve &
        echo "✓ Ollama started locally"
    else
        echo "Starting Ollama (Docker)..."
        docker-compose up -d ollama || true
    fi
else
    echo "✓ Ollama already running"
fi

echo ""
echo "Starting AI Service..."
if ! curl -s http://localhost:8000/health > /dev/null 2>&1; then
    cd ai_service
    if [ -d ".venv" ]; then
        source .venv/bin/activate
    fi
    uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000 &
    echo "✓ AI Service started locally"
else
    echo "✓ AI Service already running"
fi

echo ""
echo "=========================================="
echo "SAGE Services Started Successfully!"
echo "=========================================="
echo ""
echo "Services:"
echo "  - Neo4j:     http://localhost:7474 (user: neo4j, pass: password123)"
echo "  - Ollama:    http://localhost:11434"
echo "  - AI API:    http://localhost:8000"
echo "  - API Docs:  http://localhost:8000/docs"
echo ""
echo "To view logs: docker-compose logs -f"
echo "To stop:      docker-compose down"
echo ""
