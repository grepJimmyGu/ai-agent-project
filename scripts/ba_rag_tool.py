#!/usr/bin/env python3
"""
Business Analyst (BA) RAG Tool - Replicating Steps 2.1, 2.2 & 2.4 from code.ipynb

This script creates three specialized tools:
1. librarian_rag_tool: Advanced RAG for document retrieval with query optimization
2. analyst_sql_tool: SQL agent for structured data queries
3. scout_web_search_tool: Web search for real-time information

The tools can be used:
- Standalone via CLI (original functionality)
- As LangChain agent tools using @tool decorator (for agent integration)

Based on Phase 2, Steps 2.1, 2.2, and 2.4 from the agentic-rag code.ipynb.

Usage:
    # CLI usage:
    python3 ba_rag_tool.py --query "What is Microsoft's revenue?"
    python3 ba_rag_tool.py --query "What was AAPL's closing price on 2025-10-01?" --tool sql
    
    # Agent integration:
    from ba_rag_tool import setup_tools_for_agent, get_agent_tools
    setup_tools_for_agent(vector_config=vc, db=db, api_key="...")
    tools = get_agent_tools()
    # Use tools with your LangChain agent
"""

import os
import sys
import json
import argparse
from pathlib import Path
from typing import List, Dict, Any, Optional, Union

# Load environment variables from .env file if it exists
try:
    from dotenv import load_dotenv
    # Load .env file from project root
    project_root = Path(__file__).parent.parent
    env_path = project_root / '.env'
    if env_path.exists():
        load_dotenv(env_path, override=False)  # Don't override existing env vars
except ImportError:
    # python-dotenv not installed, continue without it
    pass

# Try to import required packages
try:
    from langchain.tools import tool
    from langchain_openai import ChatOpenAI
    from langchain_community.utilities import SQLDatabase
    from langchain_community.agent_toolkits import create_sql_agent
    from langchain_community.tools.tavily_search import TavilySearchResults
    from fastembed import TextEmbedding
    from qdrant_client import QdrantClient
    TOOLS_AVAILABLE = True
except ImportError as e:
    print(f"❌ Error: Required packages not found: {e}")
    print("Please install with: pip install langchain langchain-openai langchain-community fastembed qdrant-client tavily-python python-dotenv")
    TOOLS_AVAILABLE = False
    sys.exit(1)


def load_vector_store_config(qdrant_path: str = None, qdrant_url: str = None, 
                            collection_name: str = "financial_docs_v4"):
    """Load Qdrant vector store configuration."""
    if qdrant_url:
        client = QdrantClient(url=qdrant_url)
        print(f"🔗 Connected to Qdrant server: {qdrant_url}")
    elif qdrant_path:
        qdrant_path = Path(qdrant_path)
        if not qdrant_path.exists():
            raise FileNotFoundError(f"Qdrant storage not found at {qdrant_path}")
        client = QdrantClient(path=str(qdrant_path))
        print(f"📁 Connected to Qdrant at: {qdrant_path.absolute()}")
    else:
        # Default to local storage
        default_path = Path("qdrant_storage")
        if default_path.exists():
            client = QdrantClient(path=str(default_path))
            print(f"📁 Connected to Qdrant at: {default_path.absolute()}")
        else:
            raise FileNotFoundError("Qdrant storage not found. Specify --qdrant-path or --qdrant-url")
    
    # Verify collection exists
    try:
        collection_info = client.get_collection(collection_name)
        print(f"✅ Collection '{collection_name}' found with {collection_info.points_count} points")
    except Exception as e:
        raise ValueError(f"Collection '{collection_name}' not found: {e}")
    
    # Initialize embedding model (must match the one used in build_knowledge_base.py)
    embedding_model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
    
    return {
        'client': client,
        'collection_name': collection_name,
        'embedding_model': embedding_model
    }


def load_sql_database(db_path: str = "financials.db"):
    """Load SQL database using LangChain SQLDatabase wrapper."""
    if not Path(db_path).exists():
        raise FileNotFoundError(f"Database not found at {db_path}")
    
    db = SQLDatabase.from_uri(f"sqlite:///{db_path}")
    print(f"✅ Connected to SQL database: {db_path}")
    print(f"   📋 Tables: {db.get_usable_table_names()}")
    
    return db


# Global state for tools (initialized by initialize_tools or setup_tools_for_agent)
query_optimizer_llm = None
sql_agent_llm = None
sql_agent_executor = None
_global_vector_config = None
_global_db = None
_global_scout_tool = None


def initialize_tools(api_key: Optional[str] = None):
    """Initialize all tool components."""
    global query_optimizer_llm, sql_agent_llm, sql_agent_executor
    
    # Set API key if provided
    if api_key:
        os.environ["OPENAI_API_KEY"] = api_key
    
    if "OPENAI_API_KEY" not in os.environ:
        raise ValueError("OPENAI_API_KEY not set. Set as environment variable or use --api-key")
    
    print("🔧 Initializing tool components...")
    
    # Query optimizer LLM
    query_optimizer_llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    print("   ✅ Query optimizer ready")
    
    # SQL agent LLM and executor (will be initialized when SQL tool is created)
    print("   ✅ Tools initialized")


def librarian_rag_tool(query: str, vector_config: Dict = None) -> List[Dict[str, Any]]:
    """
    Advanced RAG tool for retrieving information from financial documents (10-K, 10-Q, 8-K filings).
    
    This tool uses a 2-step process:
    1. Query Optimization: Uses LLM to rewrite query for better retrieval
    2. Vector Search: Finds relevant chunks using semantic similarity
    
    Use it to answer questions about financial performance, business segments, products, 
    risks, strategies, and executive commentary from SEC filings.
    
    Args:
        query: Natural language question about the financial documents
        vector_config: Dictionary with 'client', 'collection_name', 'embedding_model'
    
    Returns:
        List of relevant document chunks with metadata
    """
    if vector_config is None:
        raise ValueError("vector_config must be provided")
    
    client = vector_config['client']
    collection_name = vector_config['collection_name']
    embedding_model = vector_config['embedding_model']
    
    print(f"\n-- Librarian RAG Tool Called --")
    print(f"  Query: '{query}'")
    
    # Step 1: Extract ticker from query if mentioned
    query_upper = query.upper()
    ticker_map = {
        'META': 'META', 'FACEBOOK': 'META', 'FB': 'META',
        'MSFT': 'MSFT', 'MICROSOFT': 'MSFT',
        'AAPL': 'AAPL', 'APPLE': 'AAPL',
        'GOOGL': 'GOOGL', 'GOOGLE': 'GOOGL', 'ALPHABET': 'GOOGL',
        'AA': 'AA', 'ALCOA': 'AA',
        'NVDA': 'NVDA', 'NVIDIA': 'NVDA',
        'TSLA': 'TSLA', 'TESLA': 'TSLA',
        'MU': 'MU', 'MICRON': 'MU',
        'KLAC': 'KLAC', 'KLA': 'KLAC',
        'EQIX': 'EQIX', 'EQUINIX': 'EQIX',
        'ADM': 'ADM'
    }
    target_ticker = None
    for key, ticker in ticker_map.items():
        if key in query_upper:
            target_ticker = ticker
            break
    
    # Step 2: Optimize Query
    optimize_prompt = f"""
    You are a query optimization expert. Rewrite the following user query to be more specific 
    and effective for searching through corporate financial documents (10-Ks, 10-Qs, 8-Ks, DEF 14A proxy statements). 
    Focus on key financial terms, products, and risk factors.
    {"Make sure to include the company name or ticker in the optimized query." if target_ticker else ""}
    
    User Query: {query}
    
    Optimized Query:
    """
    optimized_query = query_optimizer_llm.invoke(optimize_prompt).content
    optimized_query = optimized_query.replace('Optimized Query:', '').strip().strip('"')
    print(f"  ✅ Optimized query: '{optimized_query}'")
    if target_ticker:
        print(f"  📌 Target ticker: {target_ticker}")
    
    # Step 3: Vector Search (Semantic Similarity)
    query_embedding = list(embedding_model.embed([optimized_query]))[0]
    
    # If ticker is specified, filter by ticker in payload
    search_filter = None
    if target_ticker:
        from qdrant_client.http import models
        search_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="ticker",
                    match=models.MatchValue(value=target_ticker)
                )
            ]
        )
    
    search_results = client.search(
        collection_name=collection_name,
        query_vector=query_embedding.tolist(),
        limit=10 if target_ticker else 5,  # Get more results if filtering by ticker
        query_filter=search_filter,
        with_payload=True,
        with_vectors=False
    )
    print(f"  ✅ Retrieved {len(search_results)} results")
    
    # Filter and format results
    final_results = []
    for result in search_results:
        payload = result.payload
        result_ticker = payload.get('ticker', 'N/A')
        
        # If we're looking for a specific ticker, only include matching results
        if target_ticker and result_ticker != target_ticker:
            continue
        
        final_results.append({
            'source': payload.get('source', 'N/A'),
            'ticker': result_ticker,
            'content': payload.get('content', ''),
            'summary': payload.get('summary', ''),
            'keywords': payload.get('keywords', []),
            'is_table': payload.get('is_table', False),
            'table_summary': payload.get('table_summary', None),
            'text_as_html': payload.get('text_as_html', None),  # For table HTML content
            'similarity_score': float(result.score)  # Semantic similarity score from vector search
        })
    
    # Limit to top 5 results
    final_results = final_results[:5]
    
    if target_ticker and not any(r['ticker'] == target_ticker for r in final_results):
        print(f"  ⚠️  Warning: No results found for ticker {target_ticker}")
    
    print(f"  ✅ Returning {len(final_results)} results")
    return final_results


def analyst_sql_tool(query: str, db: SQLDatabase = None) -> str:
    """
    SQL agent tool for querying structured financial data from the database.
    
    This tool uses LangChain's SQL agent to understand natural language questions,
    translate them into SQL queries, execute them, and return natural language answers.
    
    Use it for questions about specific financial numbers, stock prices, technical indicators,
    or time-series data (e.g., 'What was AAPL's closing price on 2025-10-01?')
    
    Args:
        query: Natural language question about financial data
        db: LangChain SQLDatabase instance
    
    Returns:
        Natural language answer to the query
    """
    if db is None:
        raise ValueError("SQLDatabase instance must be provided")
    
    print(f"\n-- Analyst SQL Tool Called --")
    print(f"  Query: '{query}'")
    
    try:
        result = sql_agent_executor.invoke({"input": query})
        answer = result['output']
        print(f"  ✅ Query executed successfully")
        return answer
    except Exception as e:
        error_msg = f"Error executing SQL query: {e}"
        print(f"  ❌ {error_msg}")
        return error_msg


def create_sql_agent_executor(db: SQLDatabase, api_key: Optional[str] = None):
    """Create and return SQL agent executor."""
    global sql_agent_llm, sql_agent_executor
    
    if api_key:
        os.environ["OPENAI_API_KEY"] = api_key
    
    sql_agent_llm = ChatOpenAI(model="gpt-4o", temperature=0)
    sql_agent_executor = create_sql_agent(
        llm=sql_agent_llm,
        db=db,
        agent_type="openai-tools",
        verbose=False  # Set to True for detailed logs
    )
    
    return sql_agent_executor


def setup_tools_for_agent(vector_config: Dict = None, db: SQLDatabase = None, 
                         tavily_api_key: Optional[str] = None, api_key: Optional[str] = None):
    """
    Setup tools with global state for agent integration.
    
    This function initializes the global state needed by the @tool decorated functions.
    Call this before using the tools with an agent.
    
    Args:
        vector_config: Dictionary with 'client', 'collection_name', 'embedding_model'
        db: LangChain SQLDatabase instance
        tavily_api_key: Tavily API key for web search (optional if TAVILY_API_KEY env var is set)
        api_key: OpenAI API key (optional if OPENAI_API_KEY env var is set)
    """
    global _global_vector_config, _global_db, _global_scout_tool, query_optimizer_llm, sql_agent_executor
    
    if api_key:
        os.environ["OPENAI_API_KEY"] = api_key
    
    if "OPENAI_API_KEY" not in os.environ:
        raise ValueError("OPENAI_API_KEY not set. Set as environment variable or pass api_key")
    
    # Set Tavily API key if provided
    if tavily_api_key:
        os.environ["TAVILY_API_KEY"] = tavily_api_key
    
    # Initialize query optimizer LLM
    query_optimizer_llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    
    # Store global configs
    _global_vector_config = vector_config
    _global_db = db
    
    # Initialize SQL agent executor if db is provided
    if db:
        create_sql_agent_executor(db, api_key)
    
    # Initialize Scout web search tool
    if "TAVILY_API_KEY" in os.environ:
        scout_tool = TavilySearchResults(max_results=3)
        scout_tool.name = "scout_web_search_tool"
        scout_tool.description = (
            "This tool is a web search expert. Use it to find real-time information that is not available in the financial documents, "
            "such as current stock prices, recent news, or information about competitor companies."
        )
        _global_scout_tool = scout_tool
        print("✅ Scout web search tool initialized")
    else:
        print("⚠️  TAVILY_API_KEY not set. Scout web search tool will not be available.")
    
    print("✅ Tools initialized for agent integration")


# LangChain @tool decorated functions for agent integration
@tool
def librarian_rag_tool_agent(query: str) -> str:
    """
    Expert tool for finding and retrieving information from financial documents (10-K, 10-Q, 8-K filings).
    
    Use this tool to answer questions about:
    - Financial performance and metrics
    - Business segments and product lines
    - Risk factors and regulatory issues
    - Strategic initiatives and executive commentary
    - Revenue strategies and business models
    
    The input should be a clear, specific question about the financial documents.
    Returns formatted text with relevant document excerpts and metadata.
    """
    global _global_vector_config, query_optimizer_llm
    
    if _global_vector_config is None:
        return "Error: Vector store not configured. Call setup_tools_for_agent() first."
    
    # Use the underlying librarian_rag_tool function
    results = librarian_rag_tool(query, vector_config=_global_vector_config)
    
    # Format results as a string for the agent
    if not results:
        return "No relevant documents found for your query."
    
    # Check if query is about executive compensation and what document types we have
    query_lower = query.lower()
    is_exec_comp_query = any(term in query_lower for term in ['executive compensation', 'executive pay', 'executives compensation', 'ceo compensation', 'named executive'])
    
    # Check if query is requesting specific numbers/metrics
    is_numeric_query = any(term in query_lower for term in [
        'net sales', 'revenue', 'gross margin', 'operating income', 'net income', 'earnings',
        'cash flow', 'balance sheet', 'income statement', 'financial', 'numbers', 'figures',
        'amount', 'dollar', 'million', 'billion', '2022', '2023', '2024', '2025',
        'provide', 'show', 'give', 'list', 'what is', 'what was', 'how much'
    ])
    
    document_types = set()
    has_proxy = False
    has_10k = False
    for result in results:
        source = result['source']
        if 'DEF 14A' in source or 'DEF14A' in source or 'proxy' in source.lower():
            has_proxy = True
            document_types.add('DEF 14A (Proxy Statement)')
        if '10-K' in source:
            has_10k = True
            document_types.add('10-K')
        if '10-Q' in source:
            document_types.add('10-Q')
        if '8-K' in source:
            document_types.add('8-K')
    
    # Add warning if executive compensation is requested but no proxy statement found
    warning_note = ""
    if is_exec_comp_query and not has_proxy:
        warning_note = f"\n⚠️  IMPORTANT NOTE: Executive compensation details are typically found in DEF 14A (Proxy Statement) filings, not in 10-K filings. "
        warning_note += f"The 10-K filing may reference the proxy statement, but detailed compensation tables are in the proxy. "
        warning_note += f"Current results are from: {', '.join(sorted(document_types)) if document_types else 'unknown document types'}.\n"
        warning_note += f"If you need detailed executive compensation data, you may need to download and process the DEF 14A proxy statement.\n\n"
    
    # Determine content length based on query type
    # For numeric queries, include much more content to capture tables and numbers
    content_length = 2000 if is_numeric_query else 500
    
    formatted_output = warning_note
    formatted_output += f"Found {len(results)} relevant documents:\n\n"
    for i, result in enumerate(results, 1):
        formatted_output += f"{i}. Source: {result['source']} (Ticker: {result['ticker']})\n"
        formatted_output += f"   Similarity: {result['similarity_score']:.3f}\n"
        formatted_output += f"   Summary: {result['summary'][:200]}...\n"
        formatted_output += f"   Keywords: {', '.join(result['keywords'][:5])}\n"
        
        # For tables, include table_summary if available
        if result.get('is_table') and result.get('table_summary'):
            formatted_output += f"   Table Summary: {result['table_summary']}\n"
        
        # For numeric queries, prioritize table HTML content if available (contains structured data)
        if is_numeric_query and result.get('text_as_html'):
            # Include table HTML content for numeric queries - it contains structured financial data
            html_content = result['text_as_html']
            # Truncate HTML if too long, but keep more than regular content
            if len(html_content) > 3000:
                formatted_output += f"   Table HTML (truncated): {html_content[:3000]}...\n"
            else:
                formatted_output += f"   Table HTML: {html_content}\n"
        
        # Include content (prioritize full content for numeric queries to capture numbers)
        content = result['content']
        if is_numeric_query:
            # For numeric queries, include much more content to capture full tables and numbers
            if len(content) > 3000:
                formatted_output += f"   Content: {content[:3000]}...\n\n"
            else:
                formatted_output += f"   Content: {content}\n\n"
        else:
            # For non-numeric queries, use shorter content
            if len(content) > content_length:
                formatted_output += f"   Content: {content[:content_length]}...\n\n"
            else:
                formatted_output += f"   Content: {content}\n\n"
    
    return formatted_output


@tool
def analyst_sql_tool_agent(query: str) -> str:
    """
    Expert financial analyst tool that queries structured financial data from a database.
    
    Use this tool for questions about:
    - Specific stock prices, closing prices, or trading volumes
    - Technical indicators (e.g., moving averages, RSI)
    - Financial metrics at specific dates or time periods
    - Time-series data queries (e.g., 'What was AAPL's closing price on 2025-10-01?')
    
    The input should be a clear, specific question about financial data or stock metrics.
    Returns a natural language answer with the requested financial information.
    """
    global sql_agent_executor
    
    if sql_agent_executor is None:
        return "Error: SQL agent not configured. Call setup_tools_for_agent() with a database first."
    
    print(f"\n-- Analyst SQL Tool Called with query: '{query}' --")
    
    try:
        result = sql_agent_executor.invoke({"input": query})
        answer = result['output']
        print(f"  ✅ Query executed successfully")
        return answer
    except Exception as e:
        error_msg = f"Error executing SQL query: {e}"
        print(f"  ❌ {error_msg}")
        return error_msg


@tool
def scout_web_search_tool_agent(query: str) -> str:
    """
    Expert web search tool for finding real-time information.
    
    Use this tool to find information that is not available in the financial documents, such as:
    - Current stock prices and market data
    - Recent news and press releases
    - Information about competitor companies
    - Real-time market events and updates
    
    The input should be a clear, specific search query.
    Returns formatted search results with URLs and content snippets.
    """
    global _global_scout_tool
    
    if _global_scout_tool is None:
        return "Error: Scout web search tool not configured. Set TAVILY_API_KEY environment variable or pass tavily_api_key to setup_tools_for_agent()."
    
    print(f"\n-- Scout Tool Called with query: '{query}' --")
    
    try:
        result = _global_scout_tool.invoke({"query": query})
        print(f"  ✅ Retrieved {len(result)} search results")
        
        # Format results as a string for the agent
        if not result:
            return "No search results found for your query."
        
        formatted_output = f"Found {len(result)} search results:\n\n"
        for i, item in enumerate(result, 1):
            url = item.get('url', 'N/A')
            content = item.get('content', 'No content available')
            formatted_output += f"{i}. URL: {url}\n"
            formatted_output += f"   Content: {content[:300]}...\n\n"
        
        return formatted_output
    except Exception as e:
        error_msg = f"Error executing web search: {e}"
        print(f"  ❌ {error_msg}")
        return error_msg


def get_agent_tools() -> List:
    """
    Get list of LangChain tools ready for agent integration.
    
    Returns:
        List of @tool decorated functions that can be used with LangChain agents.
    
    Example:
        tools = get_agent_tools()
        agent = create_openai_tools_agent(llm, tools, prompt)
    """
    if _global_vector_config is None and _global_db is None and _global_scout_tool is None:
        raise ValueError(
            "Tools not configured. Call setup_tools_for_agent() first with at least one tool config."
        )
    
    tools = []
    
    if _global_vector_config:
        tools.append(librarian_rag_tool_agent)
    
    if _global_db:
        tools.append(analyst_sql_tool_agent)
    
    if _global_scout_tool:
        tools.append(scout_web_search_tool_agent)
    
    return tools


def ba_query(query: str, vector_config: Dict = None, db: SQLDatabase = None, 
             use_rag: bool = True, use_sql: bool = True) -> Dict[str, Any]:
    """
    Business Analyst unified query function that can use both RAG and SQL tools.
    
    Args:
        query: Natural language question
        vector_config: Vector store configuration
        db: SQL database instance
        use_rag: Whether to use RAG tool (default: True)
        use_sql: Whether to use SQL tool (default: True)
    
    Returns:
        Dictionary with results from both tools (if used)
    """
    results = {
        'query': query,
        'rag_results': None,
        'sql_results': None
    }
    
    if use_rag and vector_config:
        try:
            rag_results = librarian_rag_tool(query, vector_config=vector_config)
            results['rag_results'] = rag_results
        except Exception as e:
            print(f"⚠️  RAG tool error: {e}")
    
    if use_sql and db:
        try:
            sql_results = analyst_sql_tool(query, db=db)
            results['sql_results'] = sql_results
        except Exception as e:
            print(f"⚠️  SQL tool error: {e}")
    
    return results


def main():
    """Main function for CLI usage."""
    parser = argparse.ArgumentParser(
        description="Business Analyst (BA) RAG Tool - Query vector store and SQL database",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Query using RAG tool
  python3 ba_rag_tool.py --query "What is Microsoft's revenue strategy?"
  
  # Query using SQL tool
  python3 ba_rag_tool.py --query "What was AAPL's closing price on 2025-10-01?" --tool sql
  
  # Use both tools
  python3 ba_rag_tool.py --query "Compare MSFT and AAPL stock prices"
        """
    )
    
    parser.add_argument(
        '--query',
        type=str,
        required=True,
        help='Natural language question to answer'
    )
    
    parser.add_argument(
        '--tool',
        choices=['rag', 'sql', 'both'],
        default='both',
        help='Which tool to use (default: both)'
    )
    
    parser.add_argument(
        '--qdrant-path',
        type=str,
        default='qdrant_storage',
        help='Local Qdrant storage path (default: qdrant_storage)'
    )
    
    parser.add_argument(
        '--qdrant-url',
        type=str,
        help='Qdrant server URL (e.g., http://localhost:6333)'
    )
    
    parser.add_argument(
        '--collection-name',
        type=str,
        default='financial_docs_v4',
        help='Qdrant collection name (default: financial_docs_v4)'
    )
    
    parser.add_argument(
        '--db-path',
        type=str,
        default='financials.db',
        help='SQLite database path (default: financials.db)'
    )
    
    parser.add_argument(
        '--api-key',
        type=str,
        help='OpenAI API key (optional if OPENAI_API_KEY env var is set)'
    )
    
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Show verbose output from SQL agent'
    )
    
    args = parser.parse_args()
    
    if not TOOLS_AVAILABLE:
        sys.exit(1)
    
    # Initialize tools
    initialize_tools(args.api_key)
    
    # Load vector store if needed
    vector_config = None
    if args.tool in ['rag', 'both']:
        try:
            vector_config = load_vector_store_config(
                qdrant_path=args.qdrant_path if not args.qdrant_url else None,
                qdrant_url=args.qdrant_url,
                collection_name=args.collection_name
            )
        except Exception as e:
            print(f"❌ Error loading vector store: {e}")
            if args.tool == 'rag':
                sys.exit(1)
    
    # Load SQL database if needed
    db = None
    if args.tool in ['sql', 'both']:
        try:
            db = load_sql_database(args.db_path)
            create_sql_agent_executor(db, args.api_key)
        except Exception as e:
            print(f"❌ Error loading SQL database: {e}")
            if args.tool == 'sql':
                sys.exit(1)
    
    print(f"\n{'='*60}")
    print(f"🤖 Business Analyst Tool")
    print(f"{'='*60}")
    print(f"Query: {args.query}")
    print(f"Tool(s): {args.tool}")
    print(f"{'='*60}\n")
    
    # Execute query
    if args.tool == 'both':
        results = ba_query(
            args.query,
            vector_config=vector_config,
            db=db,
            use_rag=True,
            use_sql=True
        )
        
        # Display results
        if results['rag_results']:
            print("\n📚 RAG Results (Document Retrieval):")
            print("-" * 60)
            for i, result in enumerate(results['rag_results'], 1):
                print(f"\n{i}. Source: {result['source']} (Ticker: {result['ticker']})")
                print(f"   Similarity Score: {result['similarity_score']:.4f}")
                print(f"   Summary: {result['summary'][:200]}...")
                print(f"   Keywords: {', '.join(result['keywords'][:5])}")
        
        if results['sql_results']:
            print("\n📊 SQL Results (Structured Data):")
            print("-" * 60)
            print(results['sql_results'])
    
    elif args.tool == 'rag':
        results = librarian_rag_tool(args.query, vector_config=vector_config)
        print("\n📚 RAG Results:")
        print("-" * 60)
        for i, result in enumerate(results, 1):
            print(f"\n{i}. Source: {result['source']} (Ticker: {result['ticker']})")
            print(f"   Similarity Score: {result['similarity_score']:.4f}")
            print(f"   Summary: {result['summary'][:200]}...")
            print(f"   Content preview: {result['content'][:300]}...")
    
    elif args.tool == 'sql':
        result = analyst_sql_tool(args.query, db=db)
        print("\n📊 SQL Results:")
        print("-" * 60)
        print(result)
    
    print(f"\n{'='*60}")


if __name__ == "__main__":
    main()
