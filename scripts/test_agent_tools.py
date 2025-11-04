#!/usr/bin/env python3
"""
Test script to verify @tool decorated functions work correctly.
"""

import os
import sys
from pathlib import Path

# Add scripts to path
sys.path.insert(0, str(Path(__file__).parent))

from ba_rag_tool import (
    load_vector_store_config,
    load_sql_database,
    setup_tools_for_agent,
    get_agent_tools,
    librarian_rag_tool_agent,
    analyst_sql_tool_agent
)

def test_tool_wrapping():
    """Test that tools are properly wrapped."""
    
    # Set API key
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("❌ OPENAI_API_KEY not set")
        return False
    
    print("🧪 Testing tool wrapping...")
    
    # Load configs
    try:
        print("\n1. Loading vector store...")
        vector_config = load_vector_store_config(
            qdrant_path="qdrant_storage",
            collection_name="financial_combined.db"
        )
        print("   ✅ Vector store loaded")
        
        print("\n2. Loading SQL database...")
        db = load_sql_database("financials.db")
        print("   ✅ SQL database loaded")
        
        print("\n3. Setting up tools for agent...")
        setup_tools_for_agent(
            vector_config=vector_config,
            db=db,
            api_key=api_key
        )
        print("   ✅ Tools initialized")
        
        print("\n4. Getting agent tools...")
        tools = get_agent_tools()
        print(f"   ✅ Got {len(tools)} tool(s)")
        
        # Check tool attributes
        for tool in tools:
            print(f"   - Tool: {tool.name}")
            print(f"     Description: {tool.description[:100]}...")
        
        print("\n5. Testing RAG tool directly...")
        rag_result = librarian_rag_tool_agent.invoke("What is Microsoft's revenue strategy?")
        print(f"   ✅ RAG tool returned {len(rag_result)} characters")
        
        print("\n6. Testing SQL tool directly...")
        sql_result = analyst_sql_tool_agent.invoke("What symbols are in the database?")
        print(f"   ✅ SQL tool returned: {sql_result[:100]}...")
        
        print("\n✅ All tests passed!")
        return True
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = test_tool_wrapping()
    sys.exit(0 if success else 1)


