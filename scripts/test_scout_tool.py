#!/usr/bin/env python3
"""
Test script for Scout web search tool.
"""

import os
import sys
from pathlib import Path

# Add scripts to path
sys.path.insert(0, str(Path(__file__).parent))

# Load environment variables
try:
    from dotenv import load_dotenv
    project_root = Path(__file__).parent.parent
    env_path = project_root / '.env'
    if env_path.exists():
        load_dotenv(env_path, override=False)
except ImportError:
    pass

from ba_rag_tool import (
    setup_tools_for_agent,
    get_agent_tools,
    scout_web_search_tool_agent
)


def test_scout_tool_structure():
    """Test the Scout tool structure without API key."""
    print("🧪 Testing Scout Tool Structure (No API Key)\n")
    print("=" * 60)
    
    print("1. Checking tool metadata...")
    print(f"   Tool name: {scout_web_search_tool_agent.name}")
    print(f"   Tool description: {scout_web_search_tool_agent.description[:100]}...")
    print("   ✅ Tool metadata accessible\n")
    
    print("2. Testing error handling (without API key)...")
    result = scout_web_search_tool_agent.invoke("test query")
    if "Error" in result and "TAVILY_API_KEY" in result:
        print("   ✅ Error handling works correctly")
        print(f"   Error message: {result[:80]}...")
    else:
        print(f"   ⚠️  Unexpected result: {result[:100]}")
    print()
    
    return True


def test_scout_tool_with_api():
    """Test the Scout tool with Tavily API key."""
    print("\n🧪 Testing Scout Tool with API Key\n")
    print("=" * 60)
    
    # Check if Tavily API key is available
    tavily_key = os.environ.get("TAVILY_API_KEY")
    if not tavily_key:
        print("⚠️  TAVILY_API_KEY not found in environment variables.")
        print("   Set it in .env file or as environment variable to test the tool.")
        print("\n   Example: export TAVILY_API_KEY='your-key-here'")
        return False
    
    print(f"✅ TAVILY_API_KEY found: {tavily_key[:10]}...\n")
    
    try:
        # Setup tools (only Scout, no need for vector store or DB)
        print("1. Setting up Scout tool...")
        setup_tools_for_agent(tavily_api_key=tavily_key)
        print("   ✅ Setup complete\n")
        
        # Get tools
        print("2. Getting agent tools...")
        tools = get_agent_tools()
        print(f"   ✅ Got {len(tools)} tool(s)")
        for tool in tools:
            print(f"      - {tool.name}")
        print()
        
        # Test the tool directly
        print("3. Testing Scout tool with query: 'What is the current stock price of Microsoft (MSFT)?'")
        print("-" * 60)
        
        query = "What is the current stock price of Microsoft (MSFT)?"
        result = scout_web_search_tool_agent.invoke(query)
        
        print("\n✅ Tool executed successfully!")
        print("\n📊 Results:")
        print("-" * 60)
        print(result)
        print("-" * 60)
        
        # Test another query
        print("\n4. Testing with another query: 'Latest news about Apple Inc'")
        print("-" * 60)
        
        query2 = "Latest news about Apple Inc"
        result2 = scout_web_search_tool_agent.invoke(query2)
        
        print("\n✅ Tool executed successfully!")
        print("\n📊 Results:")
        print("-" * 60)
        print(result2)
        print("-" * 60)
        
        print("\n✅ All tests passed!")
        return True
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all tests."""
    print("=" * 60)
    print("Scout Tool Test Suite")
    print("=" * 60)
    print()
    
    # Check if API key exists for summary
    tavily_key = os.environ.get("TAVILY_API_KEY")
    
    # Always test structure
    structure_ok = test_scout_tool_structure()
    
    # Test with API if available
    api_ok = test_scout_tool_with_api()
    
    print("\n" + "=" * 60)
    print("Test Summary")
    print("=" * 60)
    print(f"Structure Test: {'✅ PASSED' if structure_ok else '❌ FAILED'}")
    if api_ok is True:
        print(f"API Test: ✅ PASSED")
    elif api_ok is False and tavily_key:
        print(f"API Test: ❌ FAILED")
    else:
        print(f"API Test: ⚠️  SKIPPED (No API Key)")
    
    print("\n📝 Note: To test with real API calls, add TAVILY_API_KEY to .env file")
    print("   Get a free API key at: https://tavily.com")
    
    # Return success if structure is OK (API test is optional)
    return structure_ok


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

