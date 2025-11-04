# BA RAG Tool - Agent Integration Guide

This guide explains how to use the Business Analyst (BA) RAG tools with LangChain agents using the `@tool` decorator.

## Overview

The `ba_rag_tool.py` script provides three specialized tools that can be used:
1. **Standalone via CLI** (original functionality)
2. **As LangChain agent tools** using `@tool` decorator (for agent integration)

## Tools Available

### 1. `librarian_rag_tool_agent` (@tool)
Expert tool for finding and retrieving information from financial documents (10-K, 10-Q, 8-K filings).

**Use cases:**
- Financial performance and metrics
- Business segments and product lines
- Risk factors and regulatory issues
- Strategic initiatives and executive commentary
- Revenue strategies and business models

### 2. `analyst_sql_tool_agent` (@tool)
Expert financial analyst tool that queries structured financial data from a database.

**Use cases:**
- Specific stock prices, closing prices, or trading volumes
- Technical indicators (e.g., moving averages, RSI)
- Financial metrics at specific dates or time periods
- Time-series data queries

### 3. `scout_web_search_tool_agent` (@tool)
Expert web search tool for finding real-time information that is not available in financial documents.

**Use cases:**
- Current stock prices and market data
- Recent news and press releases
- Information about competitor companies
- Real-time market events and updates

**Note:** Requires `TAVILY_API_KEY` to be set in environment variables or passed to `setup_tools_for_agent()`.

## Quick Start

### Step 1: Setup Tools

```python
from ba_rag_tool import (
    load_vector_store_config,
    load_sql_database,
    setup_tools_for_agent,
    get_agent_tools
)

# Load vector store
vector_config = load_vector_store_config(
    qdrant_path="qdrant_storage",
    collection_name="financial_combined.db"
)

# Load SQL database
db = load_sql_database("financials.db")

# Initialize tools for agent (including Scout web search if TAVILY_API_KEY is set)
setup_tools_for_agent(
    vector_config=vector_config,
    db=db,
    tavily_api_key="your-tavily-key",  # Optional if TAVILY_API_KEY env var is set
    api_key="your-api-key"  # Optional if OPENAI_API_KEY env var is set
)

# Get the tools
tools = get_agent_tools()
```

### Step 2: Create Agent

```python
from langchain_openai import ChatOpenAI
from langchain.agents import create_openai_tools_agent, AgentExecutor
from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder

# Create prompt
prompt = ChatPromptTemplate.from_messages([
    ("system", """You are a Business Analyst AI assistant with access to:
1. Financial documents (10-K, 10-Q, 8-K filings) - via librarian tool
2. Structured financial data (stock prices, metrics) - via analyst SQL tool
3. Real-time web information (current prices, news) - via scout web search tool

Use the appropriate tool(s) to answer user questions accurately."""),
    ("user", "{input}"),
    MessagesPlaceholder(variable_name="agent_scratchpad"),
])

# Initialize LLM
llm = ChatOpenAI(model="gpt-4o", temperature=0)

# Create agent
agent = create_openai_tools_agent(llm, tools, prompt)

# Create executor
agent_executor = AgentExecutor(
    agent=agent,
    tools=tools,
    verbose=True,
    handle_parsing_errors=True
)
```

### Step 3: Use Agent

```python
result = agent_executor.invoke({
    "input": "What is Microsoft's revenue strategy and what was their latest stock price?"
})

print(result['output'])
```

## Example Scripts

### 1. Test Tool Wrapping
```bash
python3 scripts/test_agent_tools.py
```

This script verifies that the tools are properly wrapped and can be invoked directly.

### 2. Full Agent Integration Example
```bash
python3 scripts/example_agent_integration.py --query "Compare MSFT and AAPL stock prices"
```

This script demonstrates a complete agent setup with both RAG and SQL tools.

## API Reference

### `setup_tools_for_agent(vector_config, db, tavily_api_key, api_key)`
Setup tools with global state for agent integration.

**Parameters:**
- `vector_config` (Dict, optional): Dictionary with 'client', 'collection_name', 'embedding_model'
- `db` (SQLDatabase, optional): LangChain SQLDatabase instance
- `tavily_api_key` (str, optional): Tavily API key for web search (or set TAVILY_API_KEY env var)
- `api_key` (str, optional): OpenAI API key (or set OPENAI_API_KEY env var)

**Note:** At least one tool must be configured. Scout web search requires `TAVILY_API_KEY`.

### `get_agent_tools() -> List`
Get list of LangChain tools ready for agent integration.

**Returns:**
- List of `@tool` decorated functions

**Raises:**
- `ValueError`: If tools not configured (call `setup_tools_for_agent()` first)

### Direct Tool Access

You can also invoke the tools directly:

```python
# After setup_tools_for_agent() has been called
from ba_rag_tool import librarian_rag_tool_agent, analyst_sql_tool_agent

# Invoke RAG tool
rag_result = librarian_rag_tool_agent.invoke("What are the main risks?")

# Invoke SQL tool
sql_result = analyst_sql_tool_agent.invoke("What was AAPL's latest closing price?")

# Invoke Scout web search tool (if configured)
web_result = scout_web_search_tool_agent.invoke("What is the current stock price of Microsoft?")
```

## CLI Usage (Still Available)

The original CLI functionality remains unchanged:

```bash
# RAG only
python3 scripts/ba_rag_tool.py --query "What is Microsoft's revenue strategy?" --tool rag

# SQL only
python3 scripts/ba_rag_tool.py --query "What was AAPL's closing price?" --tool sql

# Both tools
python3 scripts/ba_rag_tool.py --query "Compare MSFT and AAPL" --tool both
```

## Architecture Notes

- **Global State**: The tools use global variables (`_global_vector_config`, `_global_db`) to store configuration. This is required because `@tool` decorated functions can only accept string parameters.

- **Tool Wrapping**: The underlying functions (`librarian_rag_tool`, `analyst_sql_tool`) accept complex objects (Dict, SQLDatabase), while the `@tool` decorated versions (`librarian_rag_tool_agent`, `analyst_sql_tool_agent`) only accept strings and access the global state.

- **Output Formatting**: The `@tool` decorated functions format their output as strings suitable for agent consumption, while the underlying functions return structured data (List[Dict] or Dict).

## Troubleshooting

### Error: "Vector store not configured"
- Make sure to call `setup_tools_for_agent()` with `vector_config` before using the RAG tool.

### Error: "SQL agent not configured"
- Make sure to call `setup_tools_for_agent()` with `db` before using the SQL tool.

### Error: "OPENAI_API_KEY not set"
- Set the environment variable or pass `api_key` to `setup_tools_for_agent()`.

## See Also

- `ba_rag_tool.py` - Main tool implementation
- `example_agent_integration.py` - Full agent example
- `test_agent_tools.py` - Tool testing script

