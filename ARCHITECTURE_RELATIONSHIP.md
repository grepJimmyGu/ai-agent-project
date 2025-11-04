# Relationship Between `ba_rag_tool.py` and `reasoning_engine.py`

## Overview

`ba_rag_tool.py` provides **specialist tools** (the "workers"), while `reasoning_engine.py` provides the **orchestration layer** (the "manager") that intelligently uses those tools.

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                    reasoning_engine.py                       │
│                  (The Orchestrator)                          │
│                                                               │
│  ┌─────────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐ │
│  │ Gatekeeper  │→ │ Planner  │→ │ Executor │→ │ Auditor  │ │
│  │ (Ambiguity) │  │ (Plan)   │  │ (Tools)  │  │ (Verify) │ │
│  └─────────────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘ │
│                         │             │             │        │
│                         └─────────────┴─────────────┘        │
│                                    │                          │
│                         ┌──────────▼──────────┐              │
│                         │   Router (Smart)    │              │
│                         └──────────┬──────────┘              │
│                                    │                          │
│                         ┌──────────▼──────────┐              │
│                         │  Synthesizer        │              │
│                         │  (Final Answer)     │              │
│                         └─────────────────────┘              │
└──────────────────────────────┬────────────────────────────────┘
                               │
                               │ Uses tools from
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                    ba_rag_tool.py                            │
│              (The Specialist Tools)                          │
│                                                               │
│  ┌─────────────────────────────────────────────────────┐    │
│  │  setup_tools_for_agent()                            │    │
│  │  - Loads vector store config                         │    │
│  │  - Loads SQL database                                │    │
│  │  - Initializes tools with global state              │    │
│  └─────────────────────────────────────────────────────┘    │
│                                                               │
│  ┌──────────────────┐  ┌──────────────────┐  ┌───────────┐ │
│  │ librarian_rag_   │  │ analyst_sql_     │  │ scout_web_│ │
│  │ tool_agent       │  │ tool_agent       │  │ search_   │ │
│  │                  │  │                  │  │ tool_agent│ │
│  │ - Vector search  │  │ - SQL queries    │  │ - Web     │ │
│  │ - Query optimize │  │ - Stock data    │  │   search  │ │
│  │ - Document RAG   │  │ - Financials    │  │ - Real-   │ │
│  │                  │  │                  │  │   time    │ │
│  └──────────────────┘  └──────────────────┘  └───────────┘ │
│                                                               │
│  ┌─────────────────────────────────────────────────────┐    │
│  │  get_agent_tools()                                   │    │
│  │  Returns list of @tool decorated functions           │    │
│  └─────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
```

## Relationship Flow

### 1. **Import and Setup Phase**

```python
# reasoning_engine.py imports from ba_rag_tool
from ba_rag_tool import (
    load_vector_store_config,  # Load Qdrant vector store
    load_sql_database,          # Load SQLite database
    setup_tools_for_agent,      # Initialize tools with global state
    get_agent_tools             # Get list of @tool decorated functions
)
```

### 2. **Initialization Phase**

```python
# reasoning_engine.py main() function:

# Step 1: Load data sources
vector_config = load_vector_store_config(...)  # From ba_rag_tool
db = load_sql_database(...)                    # From ba_rag_tool

# Step 2: Setup tools with global state
setup_tools_for_agent(                         # From ba_rag_tool
    vector_config=vector_config,
    db=db,
    api_key=...
)

# Step 3: Get the tools (LangChain @tool decorated functions)
tools = get_agent_tools()                       # From ba_rag_tool
# Returns: [librarian_rag_tool_agent, analyst_sql_tool_agent, scout_web_search_tool_agent]
```

### 3. **Execution Phase**

```python
# reasoning_engine.py creates a LangGraph workflow:

# Planner Node uses tools to create execution plan
plan = ["librarian_rag_tool_agent('META legal risk')", "FINISH"]

# Tool Executor Node invokes tools from ba_rag_tool
result = tool_map["librarian_rag_tool_agent"].invoke("META legal risk")
# This calls the @tool decorated function from ba_rag_tool.py
```

## Detailed Component Roles

### `ba_rag_tool.py` - The Tool Provider

**Purpose**: Provides specialized tools for different data sources

**Key Functions**:

1. **`load_vector_store_config()`**
   - Connects to Qdrant vector database
   - Returns config dict with client, collection_name, embedding_model

2. **`load_sql_database()`**
   - Loads SQLite database using LangChain SQLDatabase wrapper
   - Returns database instance for SQL queries

3. **`setup_tools_for_agent()`**
   - Initializes global state for tools
   - Stores vector_config, db, and scout_tool in global variables
   - Required because @tool decorators can only accept string parameters

4. **`get_agent_tools()`**
   - Returns list of LangChain @tool decorated functions:
     - `librarian_rag_tool_agent` - Document retrieval
     - `analyst_sql_tool_agent` - SQL queries
     - `scout_web_search_tool_agent` - Web search

**Tool Functions** (decorated with `@tool`):

- `librarian_rag_tool_agent(query: str) -> str`
  - Searches SEC filings using vector similarity
  - Returns formatted document excerpts

- `analyst_sql_tool_agent(query: str) -> str`
  - Queries structured financial data
  - Uses LangChain SQL agent to translate natural language to SQL

- `scout_web_search_tool_agent(query: str) -> str`
  - Searches web for real-time information
  - Uses Tavily API

### `reasoning_engine.py` - The Orchestrator

**Purpose**: Orchestrates multiple tools using LangGraph workflow

**Key Components**:

1. **Gatekeeper Node**
   - Checks if query is ambiguous
   - Asks for clarification if needed

2. **Planner Node**
   - Analyzes user query
   - Creates execution plan using available tools
   - Example: `["librarian_rag_tool_agent('revenue strategy')", "FINISH"]`

3. **Tool Executor Node**
   - Parses plan steps
   - Invokes tools from `ba_rag_tool.py`
   - Records results in intermediate_steps

4. **Auditor Node**
   - Verifies tool output quality
   - Scores confidence (1-5)
   - Checks relevance and consistency

5. **Router Node**
   - Decides next step based on state:
     - Continue plan if more steps
     - Re-plan if quality is low
     - Synthesize if plan complete

6. **Synthesizer Node**
   - Combines results from multiple tools
   - Generates final answer with causal inference
   - Creates hypotheses and insights

## Data Flow Example

```
User Query: "What is META's revenue strategy and their latest stock price?"

1. reasoning_engine.py receives query
   ↓
2. Gatekeeper checks: Query is specific ✓
   ↓
3. Planner creates plan:
   ["librarian_rag_tool_agent('META revenue strategy')", 
    "analyst_sql_tool_agent('META latest stock price')", 
    "FINISH"]
   ↓
4. Tool Executor calls librarian_rag_tool_agent
   → ba_rag_tool.py: librarian_rag_tool_agent("META revenue strategy")
   → Uses _global_vector_config (set by setup_tools_for_agent)
   → Searches Qdrant vector store
   → Returns formatted results
   ↓
5. Auditor verifies RAG results (confidence: 4/5)
   ↓
6. Router: Plan has more steps, continue
   ↓
7. Tool Executor calls analyst_sql_tool_agent
   → ba_rag_tool.py: analyst_sql_tool_agent("META latest stock price")
   → Uses _global_db (set by setup_tools_for_agent)
   → LangChain SQL agent translates to SQL
   → Executes query, returns answer
   ↓
8. Auditor verifies SQL results (confidence: 5/5)
   ↓
9. Router: Plan complete, route to synthesizer
   ↓
10. Synthesizer combines both results
    → Generates comprehensive answer with insights
    → Returns final response
```

## Key Design Patterns

### 1. **Separation of Concerns**
- `ba_rag_tool.py`: Tool implementation (what to do)
- `reasoning_engine.py`: Orchestration logic (when and how to do it)

### 2. **Global State Pattern**
- `ba_rag_tool.py` uses global variables (`_global_vector_config`, `_global_db`)
- Required because LangChain `@tool` decorators only accept string parameters
- `setup_tools_for_agent()` initializes this state before tools are used

### 3. **Tool Abstraction**
- Tools are abstracted as LangChain `@tool` decorated functions
- `reasoning_engine.py` doesn't need to know implementation details
- Just invokes tools by name and handles results

### 4. **Modular Design**
- Tools can be used standalone (via CLI in `ba_rag_tool.py`)
- Or orchestrated (via `reasoning_engine.py`)
- Easy to add new tools without changing orchestrator

## Usage Comparison

### Standalone Usage (ba_rag_tool.py)
```bash
# Direct tool usage
python3 scripts/ba_rag_tool.py --query "META revenue" --tool rag
python3 scripts/ba_rag_tool.py --query "AAPL stock price" --tool sql
```

### Orchestrated Usage (reasoning_engine.py)
```bash
# Intelligent orchestration with multiple tools
python3 scripts/reasoning_engine.py --query "META revenue strategy and stock price"
# Automatically uses both RAG and SQL tools, verifies quality, synthesizes answer
```

## Summary

- **`ba_rag_tool.py`** = Specialist tools (Librarian, Analyst, Scout)
- **`reasoning_engine.py`** = Intelligent orchestrator (Gatekeeper, Planner, Executor, Auditor, Router, Synthesizer)
- **Relationship**: Orchestrator uses tools, tools provide capabilities
- **Benefit**: Modular, reusable tools with intelligent orchestration layer

