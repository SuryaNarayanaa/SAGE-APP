# SAGE Quick Start - 5 Minutes to Running

> **TL;DR - Get SAGE running in 5 minutes**

## Prerequisites Check (1 min)

```bash
# Verify you have everything
node --version        # Should be v18+
python3 --version     # Should be 3.11+
docker --version      # Should be 24+
git --version         # Should be 2.40+
```

If anything is missing, install it first!

---

## Copy-Paste Quick Start (4 min)

### Terminal 1: Start Docker Services

```bash
cd /home/surya/Projects/SAGE
docker-compose up -d

# Wait 30 seconds for services to start
docker-compose ps
```

### Terminal 2: Start AI Service

```bash
cd /home/surya/Projects/SAGE/ai_service

# One-time setup
pip install -e .
cd ai_service && /home/surya/Projects/SAGE/.venv/bin/python -m uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload
# Run
uvicorn src.api.main:app --reload --port 8000
```

Wait for message: `Uvicorn running on http://0.0.0.0:8000`

### Terminal 3: Start Convex Backend

```bash
cd /home/surya/Projects/SAGE/convex

# First time only - authenticate
npx convex dev
```

### Terminal 4: Start Frontend

```bash
cd /home/surya/Projects/SAGE/frontend

# One-time setup
bun install

# Run
bun run dev
```

Wait for message: `➜ Local: http://localhost:5173/`

---

## Verify Everything Works (1 min)

### Open in Browser

```
http://localhost:5173
```

Should see SAGE application loading.

### Test Health Checks

```bash
# In a new terminal
curl http://localhost:8000/health

# Should return:
# {"status":"healthy","services":{"neo4j":"connected",...}}
```

### Check Neo4j

```
http://localhost:7474
```

Login: `neo4j` / `password123`

---

## Done! 🎉

You now have:
- ✅ Frontend at http://localhost:5173
- ✅ Convex Backend running
- ✅ AI Service at http://localhost:8000
- ✅ Neo4j at http://localhost:7474
- ✅ Ollama LLM ready

---

## Next Steps

1. **Upload a PDF**: Click "Upload Document" in the app
2. **Ask Questions**: Once processed, ask questions about the document
3. **View Knowledge Graph**: Go to Neo4j Browser to see the graph
4. **Check Logs**: Watch terminals to see what's happening

---

## Quick Commands Reference

```bash
# Stop everything
docker-compose down

# Start again
docker-compose up -d

# View logs
docker-compose logs -f

# Check Neo4j data
# http://localhost:7474
# Query: MATCH (n) RETURN count(n) as nodes

# Test AI Service
curl http://localhost:8000/health

# Clear all data (⚠️ CAREFUL!)
docker-compose down -v
docker system prune -a
```

---

## Troubleshooting

**"Connection refused on 7687"**
```bash
docker-compose up neo4j -d
```

**"Model not found" from Ollama**
```bash
# Wait 2 minutes for models to download
docker-compose logs ollama
```

**"Can't connect to http://localhost:8000"**
```bash
# Check AI service is running in Terminal 2
# Verify Neo4j is healthy: docker-compose ps
```

**"Frontend blank page"**
```bash
# Check browser console (F12)
# Make sure Convex is authenticated in Terminal 3
```

---

## Architecture at a Glance

```
Browser (5173)
    ↓
Convex Backend ← → AI Service (8000)
                        ↓
                   Neo4j (7687)
                        ↓
                    Ollama (11434)
```

---

## Full Guide

For detailed setup, troubleshooting, and production deployment, see:

📖 **[INTEGRATION_AND_SETUP_GUIDE.md](./INTEGRATION_AND_SETUP_GUIDE.md)**

Good luck! 🚀
