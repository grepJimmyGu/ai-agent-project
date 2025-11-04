# Qdrant Vector Store Persistence Guide

## Problem: In-Memory Storage is Ephemeral

By default, `build_knowledge_base.py` uses `:memory:` for Qdrant, which means:
- ❌ Data is **lost** when the script exits
- ❌ Cannot access vector store in other scripts/sessions
- ❌ Must rebuild embeddings every time

## Solution: Three Storage Options

### Option 1: Local File Storage (Recommended for Development)

**Persist embeddings to a local directory that survives script restarts.**

#### Building with Local Storage:
```bash
python3 build_knowledge_base.py --tickers MSFT AAPL --qdrant-path qdrant_storage
```

#### Loading from Local Storage:
```bash
python3 load_retrieve.py --qdrant-path qdrant_storage --query "What is Microsoft's revenue?"
```

**Python Code:**
```python
from qdrant_client import QdrantClient

# Load from local storage
client = QdrantClient(path="qdrant_storage")
collection_info = client.get_collection("financial.db")
print(f"Collection has {collection_info.points_count} points")
```

**Pros:**
- ✅ Data persists across sessions
- ✅ No server needed
- ✅ Fast local access
- ✅ Can be version controlled (gitignore the data files)

**Cons:**
- ❌ Only accessible on the same machine
- ❌ Not suitable for production multi-user scenarios

---

### Option 2: Qdrant Server (Recommended for Production)

**Run a Qdrant server and persist embeddings there.**

#### Setup Qdrant Server:

**Docker (Easiest):**
```bash
docker run -p 6333:6333 -p 6334:6334 \
    -v $(pwd)/qdrant_storage:/qdrant/storage \
    qdrant/qdrant
```

**Or Install Locally:**
```bash
# Follow instructions at https://qdrant.tech/documentation/guides/installation/
```

#### Building with Server:
```bash
python3 build_knowledge_base.py --tickers MSFT AAPL --qdrant-url http://localhost:6333
```

#### Loading from Server:
```bash
python3 load_retrieve.py --qdrant-url http://localhost:6333 --query "What is Microsoft's revenue?"
```

**Python Code:**
```python
from qdrant_client import QdrantClient

# Connect to server
client = QdrantClient(url="http://localhost:6333")
collection_info = client.get_collection("financial_docs_v4")
print(f"Collection has {collection_info.points_count} points")
```

**Pros:**
- ✅ Multi-user access
- ✅ Production-ready
- ✅ Can scale horizontally
- ✅ HTTP API available

**Cons:**
- ❌ Requires server setup
- ❌ Network latency (if remote)

---

### Option 3: In-Memory (Testing Only)

**Use only for quick testing - data is lost when script exits.**

#### Building with In-Memory:
```bash
python3 build_knowledge_base.py --tickers MSFT AAPL --qdrant-path :memory:
```

**Pros:**
- ✅ Fastest setup
- ✅ No disk I/O

**Cons:**
- ❌ **Data lost on exit**
- ❌ Cannot access from other scripts
- ❌ Not suitable for any real use case

---

## Migration Guide

### From In-Memory to Local Storage:

1. **Rebuild with local storage:**
   ```bash
   python3 build_knowledge_base.py --tickers MSFT AAPL --qdrant-path qdrant_storage
   ```

2. **Verify it worked:**
   ```bash
   ls -lh qdrant_storage/
   python3 load_retrieve.py --query "test query"
   ```

### From Local Storage to Server:

1. **Start Qdrant server** (see Option 2 above)

2. **Rebuild with server URL:**
   ```bash
   python3 build_knowledge_base.py --tickers MSFT AAPL --qdrant-url http://localhost:6333
   ```

---

## Complete Example: Building and Loading

```bash
# 1. Build knowledge base with persistence
python3 build_knowledge_base.py \
    --tickers MSFT AAPL \
    --qdrant-path qdrant_storage \
    --collection-name financial_docs_v4

# 2. Load and query (in a different session/script)
python3 load_retrieve.py \
    --qdrant-path qdrant_storage \
    --collection-name financial_docs_v4 \
    --query "What is Microsoft's revenue trend?" \
    --top-k 5
```

---

## Troubleshooting

### Error: "Qdrant storage not found"
**Solution:** Run `build_knowledge_base.py` first with `--qdrant-path` (not `:memory:`)

### Error: "Collection not found"
**Solution:** Check collection name matches:
- Use `--collection-name financial_docs_v4` in both build and load commands

### Error: "Connection refused" (Server)
**Solution:** 
- Ensure Qdrant server is running: `docker ps` or check `http://localhost:6333/dashboard`
- Verify URL is correct

### Data seems outdated
**Solution:** Rebuild the knowledge base:
```bash
# Delete old storage
rm -rf qdrant_storage/

# Rebuild
python3 build_knowledge_base.py --tickers MSFT AAPL --qdrant-path qdrant_storage
```

---

## Summary

| Option | Persistence | Multi-User | Best For |
|--------|-------------|------------|----------|
| **Local File** | ✅ Yes | ❌ No | Development, Single User |
| **Qdrant Server** | ✅ Yes | ✅ Yes | Production, Teams |
| **In-Memory** | ❌ No | ❌ No | Quick Testing Only |

**Recommendation:** Use `--qdrant-path qdrant_storage` for development, and `--qdrant-url http://localhost:6333` for production.
