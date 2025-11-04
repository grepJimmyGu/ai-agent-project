#!/usr/bin/env python3
"""
Knowledge Base Builder - Smart Embeddings & Relational Database

This script replicates Step 1.4 from agentic-rag code.ipynb:
1. Creates smart embeddings for enriched chunks (summary + keywords + content)
2. Populates Qdrant vector store for semantic search
3. Creates SQLite database from stock data for structured queries

Usage:
    python3 build_knowledge_base.py --enriched-dir enriched_chunks --stock-dir stock_data_may_oct
    python3 build_knowledge_base.py --tickers MSFT AAPL --embedding-batch-size 32
"""

import os
import sys
import json
import argparse
import sqlite3
from pathlib import Path
from typing import List, Dict, Any, Optional
import pandas as pd
from tqdm import tqdm
from langchain_community.utilities import SQLDatabase

# Try to import required packages
try:
    from fastembed import TextEmbedding
    from qdrant_client import QdrantClient
    from qdrant_client.http import models
    EMBEDDING_AVAILABLE = True
except ImportError:
    print("❌ Error: Required packages not found!")
    print("Please install them with: pip install fastembed qdrant-client pandas")
    EMBEDDING_AVAILABLE = False
    sys.exit(1)

def load_enriched_chunks(ticker: str, enriched_dir: str) -> List[Dict[str, Any]]:
    """Load enriched chunks for a given ticker."""
    ticker = ticker.upper()
    enriched_file = Path(enriched_dir) / f"{ticker.lower()}_enriched_chunks.json"
    
    if not enriched_file.exists():
        print(f"⚠️  No enriched chunks found for {ticker}")
        return []
    
    try:
        with open(enriched_file, 'r', encoding='utf-8') as f:
            chunks = json.load(f)
        print(f"✅ Loaded {len(chunks)} enriched chunks for {ticker}")
        return chunks
    except Exception as e:
        print(f"❌ Error loading enriched chunks for {ticker}: {e}")
        return []

def create_embedding_text(chunk: Dict[str, Any]) -> str:
    """
    Creates a combined text for embedding from an enriched chunk.
    This injects the LLM's understanding (summary + keywords) into the vector representation.
    """
    summary = chunk.get('summary', '')
    keywords = chunk.get('keywords', [])
    content = chunk.get('content', '')
    
    # For table chunks, prefer table_summary if available
    if chunk.get('is_table', False) and chunk.get('table_summary'):
        summary = chunk.get('table_summary', summary)
    
    keywords_str = ', '.join(keywords) if isinstance(keywords, list) else str(keywords)
    
    # Create embedding text with summary, keywords, and truncated content
    embedding_text = f"""
    Summary: {summary}
    Keywords: {keywords_str}
    Content: {content[:1000]}
    """
    
    return embedding_text.strip()

def setup_qdrant_collection(client: QdrantClient, collection_name: str, embedding_dim: int) -> None:
    """Setup or recreate Qdrant collection for vector storage."""
    try:
        # Check if collection exists and delete it
        try:
            client.delete_collection(collection_name=collection_name)
            print(f"  - Deleted existing collection '{collection_name}'")
        except Exception:
            pass
        
        # Create new collection
        client.create_collection(
            collection_name=collection_name,
            vectors_config=models.VectorParams(
                size=embedding_dim,
                distance=models.Distance.COSINE
            )
        )
        print(f"  - Created collection '{collection_name}' with dimension {embedding_dim}")
    except Exception as e:
        print(f"❌ Error setting up Qdrant collection: {e}")
        raise

def populate_vector_store(chunks: List[Dict[str, Any]], collection_name: str, 
                         embedding_model: TextEmbedding, client: QdrantClient, 
                         embedding_batch_size: int = 32, upsert_batch_size: int = 128) -> int:
    """Populate Qdrant vector store with smart embeddings."""
    if not chunks:
        print("⚠️  No chunks to process")
        return 0
    
    print(f"\n📊 Preparing {len(chunks)} chunks for vector embedding...")
    
    # Prepare embedding texts and payloads (construct points after embeddings are ready)
    texts_to_embed = []
    payloads: List[Dict[str, Any]] = []
    
    for i, chunk in enumerate(tqdm(chunks, desc="Preparing chunks")):
        # Create smart embedding text
        embedding_text = create_embedding_text(chunk)
        texts_to_embed.append(embedding_text)
        payloads.append(chunk)
    
    print(f"✅ Prepared {len(payloads)} payloads for upsert")
    
    # Generate embeddings in batches
    print(f"\n🔄 Generating embeddings (batch size: {embedding_batch_size})...")
    embeddings = list(embedding_model.embed(texts_to_embed, batch_size=embedding_batch_size))
    print(f"✅ Generated {len(embeddings)} embeddings")
    
    # Build points with vectors
    print(f"\n📤 Building points with vectors...")
    points_to_upsert: List[models.PointStruct] = []
    for i, embedding in enumerate(tqdm(embeddings, desc="Building points")):
        points_to_upsert.append(
            models.PointStruct(
                id=i,
                vector=embedding.tolist(),
                payload=payloads[i]
            )
        )
    
    # Upsert to Qdrant in batches (client.upsert doesn't take batch_size kwarg)
    print(f"\n💾 Upserting to Qdrant (batch size: {upsert_batch_size})...")
    for start in tqdm(range(0, len(points_to_upsert), upsert_batch_size), desc="Upserting batches"):
        batch = points_to_upsert[start:start + upsert_batch_size]
        client.upsert(
            collection_name=collection_name,
            points=batch,
            wait=True,
        )
    
    # Verify collection
    collection_info = client.get_collection(collection_name=collection_name)
    print(f"✅ Upsert complete! Collection contains {collection_info.points_count} points")
    
    return collection_info.points_count

def load_stock_data(ticker: str, stock_dir: str) -> Optional[Dict[str, Any]]:
    """Load stock data JSON file for a given ticker."""
    ticker = ticker.upper()
    stock_file = Path(stock_dir) / f"{ticker.lower()}_comprehensive_metrics_*.json"
    
    # Find matching file
    matching_files = list(Path(stock_dir).glob(f"{ticker.lower()}_comprehensive_metrics_*.json"))
    
    if not matching_files:
        print(f"⚠️  No stock data found for {ticker}")
        return None
    
    stock_file = matching_files[0]
    
    try:
        with open(stock_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        print(f"✅ Loaded stock data for {ticker}")
        return data
    except Exception as e:
        print(f"❌ Error loading stock data for {ticker}: {e}")
        return None

def create_stock_dataframe(stock_data: Dict[str, Any]) -> pd.DataFrame:
    """Convert stock data JSON to pandas DataFrame for SQLite."""
    ticker = stock_data['metadata']['symbol']
    
    # Extract OHLCV data
    ohlcv_data = stock_data.get('data', {}).get('ohlcv', {})
    
    # Convert to list of records
    records = []
    for date, values in ohlcv_data.items():
        record = {
            'date': date,
            'symbol': ticker,
            'open': values.get('open'),
            'high': values.get('high'),
            'low': values.get('low'),
            'close': values.get('close'),
            'volume': values.get('volume')
        }
        
        # Add technical indicators if available
        data_section = stock_data.get('data', {})
        
        # RSI
        if 'rsi' in data_section and date in data_section['rsi']:
            record['rsi'] = data_section['rsi'][date].get('rsi')
        
        # MACD
        if 'macd' in data_section and date in data_section['macd']:
            macd_data = data_section['macd'][date]
            record['macd'] = macd_data.get('macd')
            record['macd_signal'] = macd_data.get('macd_signal')
            record['macd_histogram'] = macd_data.get('macd_histogram')
        
        # EMA (20, 50, 200)
        for period in [20, 50, 200]:
            ema_key = f'ema_{period}'
            if ema_key in data_section and date in data_section[ema_key]:
                record[f'ema_{period}'] = data_section[ema_key][date].get(f'ema_{period}')
        
        # ATR
        if 'atr' in data_section and date in data_section['atr']:
            record['atr'] = data_section['atr'][date].get('atr')
        
        # OBV
        if 'obv' in data_section and date in data_section['obv']:
            record['obv'] = data_section['obv'][date].get('obv')
        
        # AROON
        if 'aroon' in data_section and date in data_section['aroon']:
            aroon_data = data_section['aroon'][date]
            record['aroon_up'] = aroon_data.get('aroon_up')
            record['aroon_down'] = aroon_data.get('aroon_down')
        
        records.append(record)
    
    # Create DataFrame
    df = pd.DataFrame(records)
    
    # Convert date to datetime
    if not df.empty and 'date' in df.columns:
        df['date'] = pd.to_datetime(df['date'])
        df = df.sort_values('date')
    
    return df

def create_stock_database(tickers: List[str], stock_dir: str, db_path: str = "financials.db") -> None:
    """Create SQLite database from stock data JSON files."""
    print(f"\n📊 Creating SQLite database from stock data...")
    
    # Connect to SQLite
    conn = sqlite3.connect(db_path)
    
    all_dataframes = []
    
    for ticker in tickers:
        stock_data = load_stock_data(ticker, stock_dir)
        if stock_data:
            df = create_stock_dataframe(stock_data)
            if not df.empty:
                all_dataframes.append(df)
    
    if not all_dataframes:
        print("❌ No stock data to process")
        conn.close()
        return
    
    # Combine all dataframes
    combined_df = pd.concat(all_dataframes, ignore_index=True)
    
    # Create table
    table_name = "stock_metrics"
    combined_df.to_sql(table_name, conn, if_exists="replace", index=False)
    
    conn.close()
    
    print(f"✅ Created SQLite database '{db_path}'")
    print(f"   📋 Table: {table_name}")
    print(f"   📊 Total rows: {len(combined_df)}")
    print(f"   📈 Symbols: {', '.join(combined_df['symbol'].unique())}")
    print(f"   📅 Date range: {combined_df['date'].min()} to {combined_df['date'].max()}")
    
    # Verify schema
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute(f"SELECT sql FROM sqlite_master WHERE type='table' AND name='{table_name}'")
    schema = cursor.fetchone()
    if schema:
        print(f"\n📋 Table Schema:")
        print(schema[0])
    
    # Show sample rows
    sample = pd.read_sql_query(f"SELECT * FROM {table_name} LIMIT 5", conn)
    print(f"\n📊 Sample Data (first 5 rows):")
    print(sample.to_string(index=False))
    
    conn.close()


def create_langchain_sqldb(db_path: str, output_dir: Path) -> str:
    """Creates a LangChain SQLDatabase wrapper and saves it for agent integration."""
    print(f"\n🔗 Creating LangChain SQLDatabase wrapper...")
    
    # Create SQLDatabase instance
    db = SQLDatabase.from_uri(f"sqlite:///{db_path}")
    
    # Test the database connection
    try:
        # Get table info
        table_info = db.get_table_info()
        print(f"✅ LangChain SQLDatabase created successfully")
        print(f"   📋 Available tables: {db.get_usable_table_names()}")
        
        # Test a simple query
        sample_query = "SELECT symbol, COUNT(*) as count FROM stock_metrics GROUP BY symbol"
        result = db.run(sample_query)
        print(f"   📊 Sample query result: {result}")
        
    except Exception as e:
        print(f"⚠️  Warning: Database connection test failed: {e}")
    
    # Save database wrapper info for agent integration
    db_info = {
        "db_path": db_path,
        "connection_string": f"sqlite:///{db_path}",
        "tables": db.get_usable_table_names(),
        "table_info": db.get_table_info(),
        "sample_queries": [
            "SELECT symbol, COUNT(*) as count FROM stock_metrics GROUP BY symbol",
            "SELECT symbol, date, close, volume FROM stock_metrics ORDER BY date DESC LIMIT 10",
            "SELECT symbol, AVG(close) as avg_price, MAX(close) as max_price, MIN(close) as min_price FROM stock_metrics GROUP BY symbol",
            "SELECT symbol, date, rsi, macd FROM stock_metrics WHERE rsi > 70 OR rsi < 30 ORDER BY date DESC LIMIT 20"
        ]
    }
    
    # Save to JSON for easy loading by agents
    db_info_path = output_dir / "langchain_sqldb_info.json"
    with open(db_info_path, 'w') as f:
        json.dump(db_info, f, indent=2, default=str)
    
    print(f"✅ Saved LangChain SQLDatabase info to: {db_info_path}")
    
    return str(db_info_path)


def main():
    """Main function to orchestrate the knowledge base building process."""
    parser = argparse.ArgumentParser(
        description="Build knowledge base with smart embeddings and relational database",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 build_knowledge_base.py --tickers MSFT AAPL
  python3 build_knowledge_base.py --tickers MSFT --qdrant-url http://localhost:6333
  python3 build_knowledge_base.py --tickers MSFT AAPL --embedding-batch-size 64
        """
    )
    
    parser.add_argument(
        '--tickers',
        nargs='+',
        default=['MSFT', 'AAPL'],
        help='Company tickers to process (default: MSFT AAPL)'
    )
    
    parser.add_argument(
        '--enriched-dir',
        default='enriched_chunks',
        help='Directory containing enriched chunks JSON files (default: enriched_chunks)'
    )
    
    parser.add_argument(
        '--stock-dir',
        default='stock_data_may_oct',
        help='Directory containing stock data JSON files (default: stock_data_may_oct)'
    )
    
    parser.add_argument(
        '--qdrant-url',
        default=None,
        help='Qdrant server URL (e.g., http://localhost:6333). If not set, uses --qdrant-path'
    )
    
    parser.add_argument(
        '--qdrant-path',
        default='qdrant_storage',
        help='Local directory path for Qdrant persistence (default: qdrant_storage). Use ":memory:" for in-memory only.'
    )
    
    parser.add_argument(
        '--collection-name',
        default='financial_docs_v4',
        help='Qdrant collection name (default: financial_docs_v4)'
    )
    
    parser.add_argument(
        '--embedding-model',
        default='BAAI/bge-small-en-v1.5',
        help='Embedding model name (default: BAAI/bge-small-en-v1.5)'
    )
    
    parser.add_argument(
        '--embedding-batch-size',
        type=int,
        default=32,
        help='Batch size for embedding generation (default: 32)'
    )
    
    parser.add_argument(
        '--upsert-batch-size',
        type=int,
        default=128,
        help='Batch size for Qdrant upsert (default: 128)'
    )
    
    parser.add_argument(
        '--db-path',
        default='financials.db',
        help='SQLite database file path (default: financials.db)'
    )
    
    args = parser.parse_args()
    
    # Check if required packages are available
    if not EMBEDDING_AVAILABLE:
        print("❌ Error: Required packages not found!")
        print("Please install them with: pip install fastembed qdrant-client pandas")
        sys.exit(1)
    
    # Initialize embedding model
    print(f"🔧 Initializing embedding model ({args.embedding_model})...")
    try:
        embedding_model = TextEmbedding(model_name=args.embedding_model)
        # Determine embedding dimension dynamically for broader compatibility
        sample_vec = list(embedding_model.embed(["dimension probe"], batch_size=1))[0]
        embedding_dim = len(sample_vec)
        print(f"✅ Embedding model ready (dimension: {embedding_dim})")
    except Exception as e:
        print(f"❌ Error initializing embedding model: {e}")
        sys.exit(1)
    
    # Setup Qdrant client
    if args.qdrant_url:
        # Use remote Qdrant server
        qdrant_location = args.qdrant_url
        print(f"\n🔧 Setting up Qdrant client (server: {args.qdrant_url})...")
        try:
            client = QdrantClient(url=args.qdrant_url)
        except Exception as e:
            print(f"❌ Error connecting to Qdrant server: {e}")
            sys.exit(1)
    elif args.qdrant_path == ':memory:':
        # In-memory only (ephemeral)
        qdrant_location = ':memory:'
        print(f"\n🔧 Setting up Qdrant client (in-memory, not persisted)...")
        client = QdrantClient(":memory:")
    else:
        # Local file persistence
        qdrant_location = args.qdrant_path
        qdrant_path = Path(args.qdrant_path)
        qdrant_path.mkdir(parents=True, exist_ok=True)
        print(f"\n🔧 Setting up Qdrant client (local storage: {qdrant_path.absolute()})...")
        try:
            client = QdrantClient(path=str(qdrant_path))
        except Exception as e:
            print(f"❌ Error setting up local Qdrant storage: {e}")
            sys.exit(1)
    
    try:
        setup_qdrant_collection(client, args.collection_name, embedding_dim)
    except Exception as e:
        print(f"❌ Error setting up Qdrant collection: {e}")
        sys.exit(1)
    
    # Process each ticker's enriched chunks
    all_chunks = []
    for ticker in args.tickers:
        chunks = load_enriched_chunks(ticker, args.enriched_dir)
        # Add ticker to each chunk for tracking
        for chunk in chunks:
            chunk['ticker'] = ticker
        all_chunks.extend(chunks)
    
    # Populate vector store
    if all_chunks:
        total_points = populate_vector_store(
            all_chunks,
            args.collection_name,
            embedding_model,
            client,
            args.embedding_batch_size,
            args.upsert_batch_size
        )
    else:
        print("⚠️  No enriched chunks found to process")
        total_points = 0
    
    # Create SQLite database from stock data
    create_stock_database(args.tickers, args.stock_dir, args.db_path)
    
    # Create LangChain SQLDatabase wrapper for agent integration
    output_dir = Path(args.enriched_dir).parent
    langchain_db_info = create_langchain_sqldb(args.db_path, output_dir)
    
    # Final summary
    print(f"\n{'='*60}")
    print(f"✅ Knowledge Base Building Complete!")
    print(f"{'='*60}")
    print(f"📊 Vector Store (Qdrant):")
    print(f"   - Collection: {args.collection_name}")
    print(f"   - Total Points: {total_points}")
    print(f"   - Location: {qdrant_location}")
    if qdrant_location != ':memory:':
        if args.qdrant_url:
            print(f"   - To access: QdrantClient(url='{args.qdrant_url}')")
        else:
            print(f"   - To access: QdrantClient(path='{args.qdrant_path}')")
    print(f"\n📋 Relational Database (SQLite):")
    print(f"   - Database: {args.db_path}")
    print(f"   - Tickers: {', '.join(args.tickers)}")
    print(f"\n🔗 LangChain Integration:")
    print(f"   - SQLDatabase info: {langchain_db_info}")
    print(f"{'='*60}")

if __name__ == "__main__":
    main()

