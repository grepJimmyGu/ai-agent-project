#!/usr/bin/env python3
"""
Load and Retrieve from Knowledge Base

This script demonstrates how to access the vector store created by build_knowledge_base.py.
Supports three storage modes:
1. Local file storage (default: qdrant_storage/)
2. Qdrant server (http://localhost:6333)
3. In-memory (not persisted, for testing only)

Usage:
    python3 load_retrieve.py
    python3 load_retrieve.py --qdrant-path qdrant_storage
    python3 load_retrieve.py --qdrant-url http://localhost:6333
"""

import argparse
from pathlib import Path
from qdrant_client import QdrantClient
from langchain_community.vectorstores import Qdrant
from fastembed import TextEmbedding

def load_vector_store(qdrant_path=None, qdrant_url=None, collection_name="financial_docs_v4"):
    """
    Load Qdrant vector store from local path or server URL.
    
    Args:
        qdrant_path: Local directory path (default: qdrant_storage/)
        qdrant_url: Qdrant server URL (e.g., http://localhost:6333)
        collection_name: Name of the collection to access
    
    Returns:
        Qdrant vector store instance
    """
    # Determine which storage method to use
    if qdrant_url:
        print(f"🔗 Connecting to Qdrant server: {qdrant_url}")
        client = QdrantClient(url=qdrant_url)
    elif qdrant_path:
        qdrant_path = Path(qdrant_path)
        if not qdrant_path.exists():
            raise FileNotFoundError(
                f"Qdrant storage not found at {qdrant_path}. "
                f"Run build_knowledge_base.py first to create it."
            )
        print(f"📁 Loading Qdrant from local path: {qdrant_path.absolute()}")
        client = QdrantClient(path=str(qdrant_path))
    else:
        # Default to local storage
        default_path = Path("qdrant_storage")
        if default_path.exists():
            print(f"📁 Loading Qdrant from default path: {default_path.absolute()}")
            client = QdrantClient(path=str(default_path))
        else:
            raise FileNotFoundError(
                f"Qdrant storage not found. Either:\n"
                f"  1. Run: python3 build_knowledge_base.py (creates qdrant_storage/)\n"
                f"  2. Use --qdrant-path to specify custom path\n"
                f"  3. Use --qdrant-url to connect to Qdrant server"
            )
    
    # Initialize embedding model (must match the one used in build_knowledge_base.py)
    print(f"🔧 Initializing embedding model...")
    embedding_model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
    
    # Check if collection exists
    try:
        collection_info = client.get_collection(collection_name)
        print(f"✅ Collection '{collection_name}' found with {collection_info.points_count} points")
    except Exception as e:
        raise ValueError(
            f"Collection '{collection_name}' not found. "
            f"Available collections: {[c.name for c in client.get_collections().collections]}"
        ) from e
    
    # Create LangChain Qdrant wrapper
    # Note: LangChain's Qdrant wrapper needs the embedding function, not the model
    # We'll use a wrapper function
    def embed_query(query: str):
        """Embed a single query using fastembed."""
        return list(embedding_model.embed([query]))[0].tolist()
    
    def embed_documents(texts):
        """Embed documents using fastembed."""
        embeddings = list(embedding_model.embed(texts))
        return [emb.tolist() for emb in embeddings]
    
    # For direct client usage (recommended for fastembed)
    return {
        'client': client,
        'collection_name': collection_name,
        'embedding_model': embedding_model,
        'embed_query': embed_query,
        'embed_documents': embed_documents
    }


def search_vector_store(vector_store_config, query: str, top_k: int = 5):
    """
    Search the vector store for similar chunks.
    
    Args:
        vector_store_config: Configuration dict from load_vector_store()
        query: Search query
        top_k: Number of results to return
    
    Returns:
        List of search results with scores
    """
    client = vector_store_config['client']
    collection_name = vector_store_config['collection_name']
    embed_query = vector_store_config['embed_query']
    
    # Embed the query
    query_vector = embed_query(query)
    
    # Search
    results = client.search(
        collection_name=collection_name,
        query_vector=query_vector,
        limit=top_k,
        with_payload=True,
        with_vectors=False
    )
    
    return results


def main():
    parser = argparse.ArgumentParser(
        description="Load and retrieve from knowledge base vector store",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Use default local storage
  python3 load_retrieve.py
  
  # Specify custom local path
  python3 load_retrieve.py --qdrant-path ./my_qdrant_storage
  
  # Connect to Qdrant server
  python3 load_retrieve.py --qdrant-url http://localhost:6333
  
  # Test query
  python3 load_retrieve.py --query "What is Microsoft's revenue?"
        """
    )
    
    parser.add_argument(
        '--qdrant-path',
        type=str,
        help='Local directory path where Qdrant is stored (default: qdrant_storage/)'
    )
    
    parser.add_argument(
        '--qdrant-url',
        type=str,
        help='Qdrant server URL (e.g., http://localhost:6333)'
    )
    
    parser.add_argument(
        '--collection-name',
        default='financial_docs_v4',
        help='Collection name (default: financial_docs_v4)'
    )
    
    parser.add_argument(
        '--query',
        type=str,
        help='Search query to test the vector store'
    )
    
    parser.add_argument(
        '--top-k',
        type=int,
        default=5,
        help='Number of results to return (default: 5)'
    )
    
    args = parser.parse_args()
    
    # Load vector store
    try:
        vector_store = load_vector_store(
            qdrant_path=args.qdrant_path,
            qdrant_url=args.qdrant_url,
            collection_name=args.collection_name
        )
    except Exception as e:
        print(f"❌ Error loading vector store: {e}")
        return
    
    # Test query if provided
    if args.query:
        print(f"\n🔍 Searching for: '{args.query}'")
        results = search_vector_store(vector_store, args.query, args.top_k)
        
        print(f"\n📊 Found {len(results)} results:\n")
        for i, result in enumerate(results, 1):
            payload = result.payload
            print(f"{'='*60}")
            print(f"Result {i} (Score: {result.score:.4f})")
            print(f"Source: {payload.get('source', 'N/A')}")
            print(f"Ticker: {payload.get('ticker', 'N/A')}")
            print(f"\nSummary: {payload.get('summary', 'N/A')[:200]}...")
            print(f"\nKeywords: {', '.join(payload.get('keywords', [])[:5])}")
            print(f"\nContent preview: {payload.get('content', '')[:300]}...")
            print()
    else:
        print("\n✅ Vector store loaded successfully!")
        print("   Use --query 'your question' to test retrieval")
        print("\nExample:")
        print("   python3 load_retrieve.py --query \"What is Microsoft's revenue?\"")


if __name__ == "__main__":
    main()