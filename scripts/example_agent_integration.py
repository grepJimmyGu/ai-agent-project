#!/usr/bin/env python3
"""
Example: Using BA RAG Tools with LangChain Agents

This script demonstrates how to use the @tool decorated functions from ba_rag_tool.py
with a LangChain agent.

Usage:
    python3 example_agent_integration.py --query "What is Microsoft's revenue strategy?"
    python3 example_agent_integration.py --query "Compare MSFT and AAPL stock prices"
"""

import os
import sys
import argparse
from pathlib import Path

# Load environment variables from .env file if it exists
try:
    from dotenv import load_dotenv
    project_root = Path(__file__).parent.parent
    env_path = project_root / '.env'
    if env_path.exists():
        load_dotenv(env_path, override=False)
except ImportError:
    pass

try:
    from langchain_openai import ChatOpenAI
    from langchain.agents import create_openai_tools_agent, AgentExecutor
    from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder
    from langchain_community.utilities import SQLDatabase
except ImportError as e:
    print(f"❌ Error: Required packages not found: {e}")
    print("Please install with: pip install langchain langchain-openai langchain-community python-dotenv")
    sys.exit(1)

# Import BA tools
sys.path.insert(0, str(Path(__file__).parent))
from ba_rag_tool import (
    load_vector_store_config,
    load_sql_database,
    setup_tools_for_agent,
    get_agent_tools
)


def create_ba_agent(vector_config=None, db=None, api_key=None):
    """
    Create a Business Analyst agent with access to RAG and SQL tools.
    
    Args:
        vector_config: Vector store configuration (from load_vector_store_config)
        db: SQLDatabase instance (from load_sql_database)
        api_key: OpenAI API key
    
    Returns:
        AgentExecutor instance
    """
    # Setup tools for agent
    setup_tools_for_agent(vector_config=vector_config, db=db, api_key=api_key)
    
    # Get the tools
    tools = get_agent_tools()
    
    if not tools:
        raise ValueError("No tools available. Provide vector_config and/or db.")
    
    # Create the agent prompt
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are a Business Analyst AI assistant with access to:
1. Financial documents (10-K, 10-Q, 8-K filings) - via librarian tool
2. Structured financial data (stock prices, metrics) - via analyst SQL tool

Use the appropriate tool(s) to answer user questions accurately. When you have information from both sources, synthesize them into a comprehensive answer.

Be clear, accurate, and cite your sources when possible."""),
        ("user", "{input}"),
        MessagesPlaceholder(variable_name="agent_scratchpad"),
    ])
    
    # Initialize LLM
    llm = ChatOpenAI(model="gpt-4o", temperature=0, api_key=api_key)
    
    # Create agent
    agent = create_openai_tools_agent(llm, tools, prompt)
    
    # Create executor
    agent_executor = AgentExecutor(
        agent=agent,
        tools=tools,
        verbose=True,
        handle_parsing_errors=True
    )
    
    return agent_executor


def main():
    """Main function for CLI usage."""
    parser = argparse.ArgumentParser(
        description="Example: Using BA RAG Tools with LangChain Agents",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Query using agent with both tools
  python3 example_agent_integration.py --query "What is Microsoft's revenue strategy?"
  
  # Query about stock prices
  python3 example_agent_integration.py --query "What was AAPL's latest closing price?"
  
  # Complex query requiring both tools
  python3 example_agent_integration.py --query "Compare MSFT and AAPL: their strategies and stock prices"
        """
    )
    
    parser.add_argument(
        '--query',
        type=str,
        required=True,
        help='Natural language question to answer'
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
        default='financial_combined.db',
        help='Qdrant collection name (default: financial_combined.db)'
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
        '--skip-rag',
        action='store_true',
        help='Skip RAG tool (only use SQL)'
    )
    
    parser.add_argument(
        '--skip-sql',
        action='store_true',
        help='Skip SQL tool (only use RAG)'
    )
    
    args = parser.parse_args()
    
    # Set API key
    if args.api_key:
        os.environ["OPENAI_API_KEY"] = args.api_key
    
    if "OPENAI_API_KEY" not in os.environ:
        print("❌ Error: OPENAI_API_KEY not set. Set as environment variable or use --api-key")
        sys.exit(1)
    
    # Load vector store if needed
    vector_config = None
    if not args.skip_rag:
        try:
            vector_config = load_vector_store_config(
                qdrant_path=args.qdrant_path if not args.qdrant_url else None,
                qdrant_url=args.qdrant_url,
                collection_name=args.collection_name
            )
        except Exception as e:
            print(f"⚠️  Warning: Could not load vector store: {e}")
            if not args.skip_sql:
                print("   Continuing with SQL only...")
            else:
                print("❌ Error: No tools available")
                sys.exit(1)
    
    # Load SQL database if needed
    db = None
    if not args.skip_sql:
        try:
            db = load_sql_database(args.db_path)
        except Exception as e:
            print(f"⚠️  Warning: Could not load SQL database: {e}")
            if not args.skip_rag:
                print("   Continuing with RAG only...")
            else:
                print("❌ Error: No tools available")
                sys.exit(1)
    
    if not vector_config and not db:
        print("❌ Error: At least one tool must be available")
        sys.exit(1)
    
    print(f"\n{'='*60}")
    print(f"🤖 Business Analyst Agent")
    print(f"{'='*60}")
    print(f"Query: {args.query}")
    print(f"Tools: RAG={'✅' if vector_config else '❌'}, SQL={'✅' if db else '❌'}")
    print(f"{'='*60}\n")
    
    # Create and run agent
    try:
        agent = create_ba_agent(
            vector_config=vector_config,
            db=db,
            api_key=args.api_key
        )
        
        result = agent.invoke({"input": args.query})
        
        print(f"\n{'='*60}")
        print("📊 Agent Response:")
        print(f"{'='*60}")
        print(result['output'])
        print(f"{'='*60}\n")
        
    except Exception as e:
        print(f"\n❌ Error running agent: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

