# Phase 3: The Mastermind - Orchestrating the Reasoning Engine

This document describes the Phase 3 implementation that creates an advanced reasoning agent using LangGraph.

## Overview

Phase 3 implements a sophisticated reasoning engine that orchestrates multiple specialist tools through a cognitive loop with self-correction and causal inference capabilities.

## Architecture

The reasoning engine consists of 6 main nodes connected via LangGraph:

```
┌─────────────────┐
│  Ambiguity      │ (Gatekeeper)
│  Check          │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Planner        │ (Creates execution plan)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Tool Executor  │ (Executes tools from plan)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Auditor        │ (Verifies output quality)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Router         │ ───┐ (Conditional routing)
└─────────────────┘    │
                       │
    ┌──────────────────┼──────────────────┐
    │                  │                  │
    ▼                  ▼                  ▼
┌─────────┐      ┌─────────┐      ┌──────────┐
│ Planner │      │Executor │      │Synthesizer│
│ (retry) │      │(continue)│      │(finish)   │
└─────────┘      └─────────┘      └──────────┘
```

## Components

### 1. AgentState (TypedDict)
Defines the state structure passed between nodes:
- `original_request`: User's original query
- `clarification_question`: Optional clarification if query is ambiguous
- `plan`: List of tool calls to execute
- `intermediate_steps`: Results from executed tools
- `verification_history`: Audit results for quality control
- `final_response`: Final synthesized answer

### 2. Gatekeeper (Ambiguity Check Node)
**Purpose:** Detects if user queries are too vague and need clarification.

**Logic:**
- Analyzes the query for specificity
- Specific queries: include numbers, dates, named entities, comparisons
- Ambiguous queries: vague questions like "How is Microsoft doing?"
- If ambiguous, generates a clarifying question and stops

**Example:**
- Input: "Tell me about Microsoft's performance"
- Output: Clarification question asking for specific aspect

### 3. Planner Node
**Purpose:** Creates a step-by-step execution plan using available tools.

**Logic:**
- Analyzes the user request
- Selects appropriate tools from available set
- Creates a plan as a list of tool calls
- Always ends with 'FINISH'

**Example Plan:**
```python
["librarian_rag_tool_agent('What is Microsoft's revenue strategy?')", 
 "analyst_sql_tool_agent('What was MSFT's latest closing price?')", 
 'FINISH']
```

### 4. Tool Executor Node
**Purpose:** Executes the next tool in the plan.

**Logic:**
- Parses tool call syntax: `tool_name('input_string')`
- Maps tool name to actual tool function
- Invokes tool with parsed input
- Records result in `intermediate_steps`
- Removes executed step from plan

**Error Handling:**
- Gracefully handles parsing errors
- Records errors in intermediate steps
- Continues with next step even if one fails

### 5. Auditor (Verification Node)
**Purpose:** Verifies tool output quality and relevance.

**Logic:**
- Uses LLM to audit the most recent tool output
- Checks:
  - **Relevance:** Is output relevant to the request? (1-5)
  - **Consistency:** Is data internally consistent?
- Returns confidence score and reasoning

**VerificationResult Structure:**
```python
{
    "confidence_score": int,  # 1-5
    "is_consistent": bool,
    "is_relevant": bool,
    "reasoning": str
}
```

### 6. Advanced Router Node
**Purpose:** Central decision-maker that routes flow based on state.

**Decision Hierarchy:**
1. **Clarification needed?** → END (ask user)
2. **No plan exists?** → Planner
3. **Verification failed?** (confidence < 2) → Planner (re-plan)
4. **Plan finished?** → Synthesizer
5. **Otherwise** → Tool Executor (continue plan)

**Self-Correction:**
- If verification fails, clears plan to force re-planning
- Prevents infinite loops with verification count limit

### 7. Synthesizer (Strategist Node)
**Purpose:** Generates final answer with causal inference.

**Capabilities:**
- Summarizes findings from all tools
- **Connects the dots:** Identifies causal links between data points
- **Generates hypotheses:** Creates data-grounded insights
- Moves from reporting facts to generating strategic insights

**Example Output:**
- Summarizes revenue trends and risks separately
- **Then:** "The data suggests a possible link between revenue growth and AI investments, which also represent the main competitive risk..."

## Usage

### Basic Usage

```bash
python3 scripts/reasoning_engine.py --query "What is Microsoft's revenue strategy?"
```

### With Custom Paths

```bash
python3 scripts/reasoning_engine.py \
    --query "Compare MSFT and AAPL revenue strategies" \
    --qdrant-path qdrant_storage \
    --db-path financials.db \
    --collection-name financial_combined.db
```

### Programmatic Usage

```python
from reasoning_engine import build_reasoning_graph, run_reasoning_engine
from ba_rag_tool import setup_tools_for_agent, get_agent_tools, load_vector_store_config, load_sql_database

# Setup
vector_config = load_vector_store_config()
db = load_sql_database()
setup_tools_for_agent(vector_config=vector_config, db=db)
tools = get_agent_tools()

# Run
result = run_reasoning_engine("What is Microsoft's revenue strategy?", tools)
```

## Features

### 1. Ambiguity Detection
Automatically detects vague queries and asks for clarification before proceeding, saving computation and improving user experience.

### 2. Intelligent Planning
Creates multi-step plans using the most appropriate tools for each query.

### 3. Quality Verification
Audits tool outputs to ensure relevance and consistency before proceeding.

### 4. Self-Correction
If a tool output is low quality, the system can re-plan and try a different approach.

### 5. Causal Inference
The synthesizer doesn't just list facts - it connects them to generate insights.

### 6. Error Recovery
Handles errors gracefully and continues execution when possible.

## Tool Integration

The reasoning engine works with all tools from `ba_rag_tool.py`:

- ✅ `librarian_rag_tool_agent` - Document retrieval from SEC filings
- ✅ `analyst_sql_tool_agent` - SQL queries for structured data
- ✅ `scout_web_search_tool_agent` - Real-time web search (if Tavily API key set)

## Example Queries

### Simple Query (Single Tool)
```bash
python3 reasoning_engine.py --query "What is Microsoft's revenue strategy?"
```
**Flow:** Gatekeeper → Planner → Executor (RAG) → Auditor → Router → Synthesizer

### Ambiguous Query
```bash
python3 reasoning_engine.py --query "Tell me about Microsoft's performance"
```
**Flow:** Gatekeeper → END (asks for clarification)

### Complex Query (Multiple Tools)
```bash
python3 reasoning_engine.py --query "What is Microsoft's revenue strategy and their latest stock price?"
```
**Flow:** Gatekeeper → Planner → Executor (RAG) → Auditor → Router → Executor (SQL) → Auditor → Router → Synthesizer

## Configuration

### Environment Variables
- `OPENAI_API_KEY` - Required for LLMs
- `TAVILY_API_KEY` - Optional, for web search tool

### Parameters
- `--recursion-limit` - Maximum graph steps (default: 30)
- `--qdrant-path` - Local Qdrant storage path
- `--db-path` - SQLite database path
- `--collection-name` - Qdrant collection name

## Architecture Benefits

1. **Modularity:** Each node is independent and testable
2. **Transparency:** Full execution trace visible in output
3. **Robustness:** Self-correction and error handling
4. **Intelligence:** Causal inference generates strategic insights
5. **Flexibility:** Easy to add new tools or modify nodes

## Troubleshooting

### Recursion Limit Reached
If you see "Recursion limit reached":
- The query may be too complex
- Increase recursion limit: `config = {"recursion_limit": 50}`
- Check for infinite loops in router logic

### Low Confidence Scores
If auditor consistently gives low scores:
- Verify tools are returning relevant data
- Check if query is actually answerable with available tools
- Review tool outputs in intermediate_steps

### Tool Not Found
If executor can't find a tool:
- Verify tool name matches exactly (case-sensitive)
- Check that `setup_tools_for_agent()` was called
- Ensure tool is in `get_agent_tools()` return list

## Next Steps

Phase 3 is complete! The reasoning engine can now:
- ✅ Detect ambiguous queries
- ✅ Plan multi-tool execution
- ✅ Verify output quality
- ✅ Self-correct on failures
- ✅ Synthesize insights with causal inference

You can now proceed to Phase 4 (Evaluation) or Phase 6 (Memory, Proactivity, Vision).


