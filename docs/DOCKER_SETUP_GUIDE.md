# SAGE Docker Setup Guide

Complete guide for running the SAGE application (Frontend, Backend, and Services) using Docker.

---

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Project Architecture](#project-architecture)
3. [Quick Start](#quick-start)
4. [Environment Configuration](#environment-configuration)
5. [Development Setup](#development-setup)
6. [Production Setup](#production-setup)
7. [Service Details](#service-details)
8. [Common Commands](#common-commands)
9. [Troubleshooting](#troubleshooting)
10. [Health Checks & Monitoring](#health-checks--monitoring)

---

## Prerequisites

Before starting, ensure you have the following installed:

| Tool | Minimum Version | Installation |
|------|-----------------|--------------|
| Docker | 24.0+ | [Install Docker](https://docs.docker.com/get-docker/) |
| Docker Compose | 2.20+ | Included with Docker Desktop |
| Git | 2.40+ | [Install Git](https://git-scm.com/downloads) |

### Verify Installation

```bash
# Check Docker version
docker --version

# Check Docker Compose version
docker compose version

# Ensure Docker daemon is running
docker info
```

---

## Project Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         SAGE Application                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                   │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────────┐   │
│  │   Frontend   │    │  AI Service  │    │     Neo4j        │   │
│  │  (Vite/React)│───▶│  (FastAPI)   │───▶│  (Graph DB)      │   │
│  │   Port 5173  │    │   Port 8000  │    │  Ports 7474/7687 │   │
│  └──────────────┘    └──────────────┘    └──────────────────┘   │
│                              │                                    │
│                              ▼                                    │
│                      ┌──────────────┐                            │
│                      │    Ollama    │                            │
│                      │  (LLM/AI)    │                            │
│                      │  Port 11434  │                            │
│                      └──────────────┘                            │
│                                                                   │
└─────────────────────────────────────────────────────────────────┘
```

### Services Overview

| Service | Description | Port |
|---------|-------------|------|
| `ai-service` | FastAPI Python backend for AI/RAG processing | 8000 |
| `neo4j` | Graph database for knowledge storage | 7474 (HTTP), 7687 (Bolt) |
| `ollama` | Local LLM service for AI inference | 11434 |
| `frontend` | React/Vite frontend (run separately) | 5173 |

---

## Quick Start

### Step 1: Clone the Repository

```bash
git clone <repository-url>
cd SAGE
```

### Step 2: Create Environment File

```bash
# Copy the example environment file
cp .env.example .env

# Or create a new .env file with required variables
cat > .env << 'EOF'
# Neo4j Configuration
NEO4J_URI=bolt://neo4j:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=password123

# Ollama Configuration
OLLAMA_HOST=http://ollama:11434

# API Keys (add your own)
OPENAI_API_KEY=your-openai-key
GOOGLE_API_KEY=your-google-key
TAVILY_API_KEY=your-tavily-key

# Convex (if using)
CONVEX_URL=your-convex-url

# Environment
ENVIRONMENT=development
LOG_LEVEL=INFO
EOF
```

### Step 3: Start All Services

```bash
# Start all services in detached mode
docker compose up -d

# View logs
docker compose logs -f
```

### Step 4: Verify Services Are Running

```bash
# Check container status
docker compose ps

# Expected output:
# NAME               STATUS          PORTS
# sage-ai-service    running         0.0.0.0:8000->8000/tcp
# sage-neo4j         running (healthy) 0.0.0.0:7474->7474/tcp, 0.0.0.0:7687->7687/tcp
# sage-ollama        running         0.0.0.0:11434->11434/tcp
```

### Step 5: Start Frontend (Separate Terminal)

```bash
cd frontend

# Install dependencies
npm install
# OR using bun
bun install

# Start development server
npm run dev
# OR
bun dev
```

### Step 6: Access the Application

| Service | URL |
|---------|-----|
| Frontend | http://localhost:5173 |
| AI Service API | http://localhost:8000 |
| API Documentation | http://localhost:8000/docs |
| Neo4j Browser | http://localhost:7474 |

---

## Environment Configuration

### Required Environment Variables

Create a `.env` file in the project root:

```env
# ============================================
# NEO4J CONFIGURATION
# ============================================
NEO4J_URI=bolt://neo4j:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=password123

# ============================================
# OLLAMA CONFIGURATION
# ============================================
OLLAMA_HOST=http://ollama:11434
# Default model to use
OLLAMA_MODEL=llama3.2

# ============================================
# API KEYS (Required for full functionality)
# ============================================
# OpenAI - for embeddings and GPT models
OPENAI_API_KEY=sk-your-openai-key

# Google AI - for Gemini models
GOOGLE_API_KEY=your-google-api-key

# Tavily - for web search capabilities
TAVILY_API_KEY=tvly-your-tavily-key

# ============================================
# CONVEX BACKEND (if using)
# ============================================
CONVEX_URL=https://your-project.convex.cloud
CONVEX_DEPLOY_KEY=your-deploy-key

# ============================================
# APPLICATION SETTINGS
# ============================================
ENVIRONMENT=development
LOG_LEVEL=INFO
DEBUG=true

# ============================================
# SECURITY (Production)
# ============================================
SECRET_KEY=your-secret-key-min-32-chars
ALLOWED_HOSTS=localhost,127.0.0.1
CORS_ORIGINS=http://localhost:5173,http://localhost:3000
```

### Frontend Environment Variables

Create `frontend/.env.local`:

```env
VITE_API_URL=http://localhost:8000
VITE_CONVEX_URL=https://your-project.convex.cloud
```

---

## Development Setup

### Full Development Stack

```bash
# 1. Start backend services
docker compose up -d

# 2. Wait for Neo4j to be healthy (important!)
docker compose logs neo4j -f
# Wait until you see "Started."

# 3. Pull an Ollama model (first time only)
docker exec -it sage-ollama ollama pull llama3.2

# 4. Verify AI service is running
curl http://localhost:8000/health

# 5. Start frontend in separate terminal
cd frontend
npm install
npm run dev
```

### Development with Hot Reload

The `docker-compose.yml` is configured for hot reload:

```yaml
volumes:
  - ./ai_service:/app  # Code changes reflect immediately
```

Changes to Python files in `ai_service/` will automatically reload the server.

### Rebuild After Dependency Changes

```bash
# If you modify pyproject.toml, rebuild the service
docker compose build ai-service
docker compose up -d ai-service
```

---

## Production Setup

### Using Production Compose File

```bash
# Build and start production stack
docker compose -f docker-compose.prod.yml up -d --build

# Scale AI service for load balancing
docker compose -f docker-compose.prod.yml up -d --scale ai-service=3
```

### Production Environment Variables

```env
ENVIRONMENT=production
DEBUG=false
LOG_LEVEL=WARNING

# Use strong passwords
NEO4J_PASSWORD=your-strong-production-password
SECRET_KEY=your-cryptographically-secure-key

# Restrict CORS
CORS_ORIGINS=https://yourdomain.com
```

### Building Frontend for Production

```bash
cd frontend

# Build production bundle
npm run build

# Preview production build locally
npm run preview
```

The build output will be in `frontend/dist/` - serve with Nginx or similar.

---

## Service Details

### AI Service (FastAPI)

**Container**: `sage-ai-service`  
**Port**: 8000  
**Health Check**: `GET /health`

```bash
# View logs
docker compose logs ai-service -f

# Restart service
docker compose restart ai-service

# Access container shell
docker exec -it sage-ai-service bash

# Run tests inside container
docker exec -it sage-ai-service pytest
```

**API Endpoints**:
- `GET /health` - Health check
- `GET /docs` - Swagger UI documentation
- `GET /redoc` - ReDoc documentation

### Neo4j Database

**Container**: `sage-neo4j`  
**Ports**: 7474 (HTTP), 7687 (Bolt)  
**Default Credentials**: `neo4j` / `password123`

```bash
# Access Neo4j browser
open http://localhost:7474

# View logs
docker compose logs neo4j -f

# Access Cypher shell
docker exec -it sage-neo4j cypher-shell -u neo4j -p password123
```

**Initial Setup** (run after first start):

```bash
# Execute setup script
docker exec -it sage-neo4j cypher-shell -u neo4j -p password123 < scripts/setup_neo4j.cypher
```

### Ollama LLM Service

**Container**: `sage-ollama`  
**Port**: 11434

```bash
# Pull a model
docker exec -it sage-ollama ollama pull llama3.2
docker exec -it sage-ollama ollama pull nomic-embed-text

# List available models
docker exec -it sage-ollama ollama list

# Test model
docker exec -it sage-ollama ollama run llama3.2 "Hello, how are you?"

# View GPU usage (if enabled)
docker exec -it sage-ollama nvidia-smi
```

**Enable GPU Support** (edit `docker-compose.yml`):

```yaml
ollama:
  deploy:
    resources:
      reservations:
        devices:
          - driver: nvidia
            count: all
            capabilities: [gpu]
```

---

## Common Commands

### Starting Services

```bash
# Start all services
docker compose up -d

# Start specific service
docker compose up -d ai-service

# Start with build
docker compose up -d --build

# Start and follow logs
docker compose up
```

### Stopping Services

```bash
# Stop all services (containers remain)
docker compose stop

# Stop and remove containers
docker compose down

# Stop and remove everything (including volumes)
docker compose down -v

# Stop specific service
docker compose stop ai-service
```

### Viewing Logs

```bash
# All services
docker compose logs -f

# Specific service
docker compose logs ai-service -f

# Last 100 lines
docker compose logs --tail=100 ai-service

# Since timestamp
docker compose logs --since="2024-01-01T00:00:00" ai-service
```

### Managing Containers

```bash
# List running containers
docker compose ps

# Restart a service
docker compose restart ai-service

# Rebuild and restart
docker compose up -d --build ai-service

# Execute command in container
docker exec -it sage-ai-service bash
docker exec -it sage-ai-service python -c "print('Hello')"
```

### Database Management

```bash
# Backup Neo4j
docker exec sage-neo4j neo4j-admin database dump neo4j --to-path=/backups

# Clear Neo4j data (careful!)
docker compose down
docker volume rm sage_neo4j_data
docker compose up -d neo4j
```

### Cleanup

```bash
# Remove unused containers
docker container prune

# Remove unused images
docker image prune

# Remove unused volumes
docker volume prune

# Full cleanup (careful!)
docker system prune -a --volumes
```

---

## Troubleshooting

### Common Issues

#### 1. Port Already in Use

```bash
# Find process using port
sudo lsof -i :8000
sudo lsof -i :7474

# Kill process
sudo kill -9 <PID>

# Or change port in docker-compose.yml
ports:
  - "8001:8000"  # Use different host port
```

#### 2. Neo4j Not Starting

```bash
# Check logs
docker compose logs neo4j

# Common fix: permissions
sudo chown -R 7474:7474 ./neo4j_data

# Or remove and recreate volume
docker compose down
docker volume rm sage_neo4j_data
docker compose up -d neo4j
```

#### 3. AI Service Can't Connect to Neo4j

```bash
# Ensure Neo4j is healthy first
docker compose ps
# Wait for (healthy) status

# Check network connectivity
docker exec sage-ai-service ping neo4j

# Verify credentials match
docker compose config | grep NEO4J
```

#### 4. Ollama Out of Memory

```bash
# Use smaller model
docker exec -it sage-ollama ollama pull phi3

# Or increase Docker memory limit
# Docker Desktop -> Settings -> Resources -> Memory
```

#### 5. Container Keeps Restarting

```bash
# Check exit code
docker compose ps -a

# View detailed logs
docker compose logs ai-service --tail=200

# Check container events
docker events --filter container=sage-ai-service
```

#### 6. Hot Reload Not Working

```bash
# Ensure volume mount is correct
docker compose config | grep volumes

# Restart with fresh build
docker compose down
docker compose up -d --build
```

### Debug Mode

```bash
# Run AI service in foreground with verbose output
docker compose run --rm -p 8000:8000 ai-service \
  uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload --log-level debug
```

---

## Health Checks & Monitoring

### Check All Services

```bash
# Quick status
docker compose ps

# Detailed health
docker inspect sage-neo4j --format='{{.State.Health.Status}}'
```

### API Health Endpoints

```bash
# AI Service health
curl http://localhost:8000/health

# Neo4j health (via browser API)
curl http://localhost:7474

# Ollama health
curl http://localhost:11434/api/tags
```

### Resource Monitoring

```bash
# Container resource usage
docker stats

# Specific container
docker stats sage-ai-service sage-neo4j sage-ollama
```

### Log Aggregation

```bash
# Export logs to file
docker compose logs > logs/docker-$(date +%Y%m%d).log

# Follow all logs with timestamps
docker compose logs -f -t
```

---

## Complete Startup Checklist

```bash
# 1. Navigate to project root
cd /path/to/SAGE

# 2. Verify .env exists
ls -la .env

# 3. Start services
docker compose up -d

# 4. Wait for healthy status (30-60 seconds)
watch docker compose ps

# 5. Pull Ollama model (first time)
docker exec -it sage-ollama ollama pull llama3.2

# 6. Verify API is accessible
curl http://localhost:8000/health

# 7. Open Neo4j browser and verify
open http://localhost:7474

# 8. Start frontend (new terminal)
cd frontend && npm install && npm run dev

# 9. Open application
open http://localhost:5173

# ✅ All services should now be running!
```

---

## Quick Reference Card

| Action | Command |
|--------|---------|
| Start all | `docker compose up -d` |
| Stop all | `docker compose down` |
| View logs | `docker compose logs -f` |
| Rebuild | `docker compose up -d --build` |
| Status | `docker compose ps` |
| Shell access | `docker exec -it sage-ai-service bash` |
| Restart service | `docker compose restart ai-service` |
| Clean restart | `docker compose down -v && docker compose up -d` |

---

## Support

For issues not covered in this guide:

1. Check the logs: `docker compose logs -f`
2. Review the [README.md](../README.md)
3. Check [AGENTS.md](../AGENTS.md) for development guidelines
4. Open an issue on the repository

---

*Last updated: January 2026*
