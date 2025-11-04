#!/usr/bin/env python3
"""
Example: Using LangChain SQLDatabase for Agent Integration

This script demonstrates how to load and use the LangChain SQLDatabase wrapper
created by build_knowledge_base.py for easy integration with LangChain agents.

Usage:
    python3 example_langchain_sqldb.py --db-info langchain_sqldb_info.json
    python3 example_langchain_sqldb.py --db-path financials.db
"""

import json
import argparse
from pathlib import Path
from langchain_community.utilities import SQLDatabase
from langchain_community.agent_toolkits import create_sql_agent
from langchain_openai import ChatOpenAI


def load_langchain_db(db_info_path: str = None, db_path: str = None) -> SQLDatabase:
    """Load LangChain SQLDatabase from info file or direct path."""
    if db_info_path:
        with open(db_info_path, 'r') as f:
            db_info = json.load(f)
        connection_string = db_info['connection_string']
        print(f"✅ Loaded database from info file: {db_info_path}")
    elif db_path:
        connection_string = f"sqlite:///{db_path}"
        print(f"✅ Loaded database from path: {db_path}")
    else:
        raise ValueError("Either db_info_path or db_path must be provided")
    
    # Create SQLDatabase instance
    db = SQLDatabase.from_uri(connection_string)
    
    # Test connection
    try:
        tables = db.get_usable_table_names()
        print(f"📋 Available tables: {tables}")
        return db
    except Exception as e:
        print(f"❌ Error connecting to database: {e}")
        raise


def demonstrate_basic_queries(db: SQLDatabase):
    """Demonstrate basic database queries."""
    print(f"\n🔍 Basic Database Queries:")
    print(f"{'='*50}")
    
    # Query 1: Get symbol counts
    query1 = "SELECT symbol, COUNT(*) as count FROM stock_metrics GROUP BY symbol"
    result1 = db.run(query1)
    print(f"📊 Symbol counts:\n{result1}")
    
    # Query 2: Get latest prices
    query2 = "SELECT symbol, date, close, volume FROM stock_metrics ORDER BY date DESC LIMIT 5"
    result2 = db.run(query2)
    print(f"\n📈 Latest prices:\n{result2}")
    
    # Query 3: Get average prices by symbol
    query3 = "SELECT symbol, AVG(close) as avg_price, MAX(close) as max_price, MIN(close) as min_price FROM stock_metrics GROUP BY symbol"
    result3 = db.run(query3)
    print(f"\n📊 Price statistics:\n{result3}")


def demonstrate_agent_integration(db: SQLDatabase, api_key: str = None):
    """Demonstrate LangChain agent integration with SQLDatabase."""
    print(f"\n🤖 LangChain Agent Integration:")
    print(f"{'='*50}")
    
    if not api_key:
        print("⚠️  No API key provided, skipping agent demo")
        return
    
    try:
        # Initialize LLM
        llm = ChatOpenAI(
            model="gpt-4o-mini",
            temperature=0,
            api_key=api_key
        )
        
        # Create SQL agent
        agent = create_sql_agent(
            llm=llm,
            db=db,
            agent_type="openai-tools",
            verbose=True
        )
        
        # Example queries
        queries = [
            "What are the available symbols in the database?",
            "What is the latest closing price for MSFT?",
            "Which symbol has the highest average price?",
            "Show me the RSI values for AAPL in the last 5 days"
        ]
        
        for query in queries:
            print(f"\n❓ Query: {query}")
            try:
                response = agent.invoke({"input": query})
                print(f"🤖 Response: {response['output']}")
            except Exception as e:
                print(f"❌ Error: {e}")
                
    except Exception as e:
        print(f"❌ Error setting up agent: {e}")


def main():
    parser = argparse.ArgumentParser(description="Demonstrate LangChain SQLDatabase usage")
    parser.add_argument('--db-info', help='Path to langchain_sqldb_info.json file')
    parser.add_argument('--db-path', help='Direct path to SQLite database file')
    parser.add_argument('--api-key', help='OpenAI API key for agent demo')
    
    args = parser.parse_args()
    
    if not args.db_info and not args.db_path:
        print("❌ Error: Either --db-info or --db-path must be provided")
        return
    
    try:
        # Load database
        db = load_langchain_db(args.db_info, args.db_path)
        
        # Demonstrate basic queries
        demonstrate_basic_queries(db)
        
        # Demonstrate agent integration
        demonstrate_agent_integration(db, args.api_key)
        
    except Exception as e:
        print(f"❌ Error: {e}")


if __name__ == "__main__":
    main()
