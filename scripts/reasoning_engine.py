#!/usr/bin/env python3
"""
Phase 3: The Mastermind - Orchestrating the Reasoning Engine

This script replicates Phase 3 from code.ipynb, creating an advanced reasoning agent
with LangGraph that orchestrates multiple specialist tools.

The reasoning engine includes:
1. Gatekeeper: Ambiguity detection and clarification
2. Planner: Creates execution plans
3. Tool Executor: Executes tools from the plan
4. Auditor: Verifies tool outputs for quality
5. Router: Advanced conditional routing logic
6. Synthesizer: Final synthesis with causal inference

Based on Phase 3 from agentic-rag code.ipynb.

Usage:
    python3 reasoning_engine.py --query "What is Microsoft's revenue strategy?"
    python3 reasoning_engine.py --query "Tell me about Microsoft's performance"  # Will trigger clarification
"""

import os
import sys
import json
import argparse
import ast
from pathlib import Path
from typing import List, Dict, Any, Optional, TypedDict

# Load environment variables from .env file if it exists
try:
    from dotenv import load_dotenv
    project_root = Path(__file__).parent.parent
    env_path = project_root / '.env'
    if env_path.exists():
        load_dotenv(env_path, override=False)
except ImportError:
    pass

# Try to import required packages
try:
    from langchain_openai import ChatOpenAI
    try:
        from pydantic import BaseModel, Field
    except ImportError:
        from langchain_core.pydantic_v1 import BaseModel, Field
    from langgraph.graph import StateGraph, END
    REASONING_AVAILABLE = True
except ImportError as e:
    print(f"❌ Error: Required packages not found: {e}")
    print("Please install with: pip install langchain langchain-openai langgraph pydantic python-dotenv")
    REASONING_AVAILABLE = False
    sys.exit(1)

# Import tools from ba_rag_tool
sys.path.insert(0, str(Path(__file__).parent))
from ba_rag_tool import (
    load_vector_store_config,
    load_sql_database,
    setup_tools_for_agent,
    get_agent_tools
)


# ============================================================================
# Step 3.1: Define AgentState TypedDict
# ============================================================================

class AgentState(TypedDict):
    """Defines the state of our agent graph."""
    original_request: str
    clarification_question: Optional[str]  # For ambiguity handling
    plan: List[str]
    intermediate_steps: List[Dict[str, Any]]
    verification_history: List[Dict[str, Any]]  # For self-correction
    final_response: str


# ============================================================================
# Step 3.2: The Gatekeeper Node - Ambiguity Detection
# ============================================================================

ambiguity_llm = None


def initialize_gatekeeper(api_key: Optional[str] = None):
    """Initialize the gatekeeper LLM."""
    global ambiguity_llm
    if api_key:
        os.environ["OPENAI_API_KEY"] = api_key
    ambiguity_llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)


def ambiguity_check_node(state: AgentState) -> Dict[str, Any]:
    """Checks if the user's request is ambiguous and requires clarification."""
    global ambiguity_llm
    
    if ambiguity_llm is None:
        initialize_gatekeeper()
    
    print("\n-- Gatekeeper (Ambiguity Check) Node --")
    request = state['original_request']
    
    prompt = f"""You are an expert at identifying ambiguity. Given the user's request, is it specific enough to be answered with high precision using financial data?

**BE LENIENT**: When in doubt, accept the query. The system can search through comprehensive SEC filings (10-K, 10-Q, 8-K, DEF 14A) and find relevant information even for broad topics.

A specific request includes (accept ANY of these):
- A number, metric, or date (e.g., 'What was revenue in Q4 2023?')
- A named risk, strategy, or business segment (e.g., 'What are the AI-related risks?')
- A comparison between entities (e.g., 'Compare MSFT and AAPL revenue')
- A specific document type (e.g., 'What does the 10-K say about revenue strategy?')
- Executive compensation, board members, or governance topics
- Any query that mentions a specific company/ticker, document type (10-K, 10-Q, 8-K), and year/period
- Queries requesting "all" or "list" or "summary" of any topic
- **Queries with company/ticker + ANY topic/term** (e.g., 'META cash flow', 'AAPL user geography', 'MSFT AI strategy', 'GOOGL cloud revenue')
  - SEC filings contain comprehensive information about: financials, operations, risks, products, segments, users, technology, strategy, legal matters, governance, and more
  - If a company/ticker is mentioned with ANY topic, accept it - the system can find relevant information

Common topics in SEC filings that are acceptable:
- Financial metrics: revenue, cash flow, expenses, balance sheet, income statement, earnings
- Business topics: products, segments, markets, competition, strategy, operations
- Risk factors: legal, regulatory, operational, financial risks
- User metrics: user geography, user growth, engagement, demographics
- Technology: AI, cloud, innovation, R&D, intellectual property
- Governance: executive compensation, board, management, policies
- Legal: litigation, compliance, regulatory matters
- Operations: supply chain, manufacturing, sales, marketing

An ambiguous request is ONLY:
- 'How is Microsoft doing?' (no specific aspect)
- 'What's the outlook?' (no company, no topic)
- 'Tell me about performance' (no company, no specific aspect)
- Queries with NO company/ticker AND NO specific topic mentioned

Important guidelines (BE LENIENT):
1. If a query mentions a company/ticker AND any topic/term, ACCEPT IT - respond with 'OK'
2. The system searches through comprehensive SEC filings and can find relevant information for almost any topic
3. Even broad queries like "META user geography" or "MSFT strategy" are acceptable - the system will find relevant sections
4. When uncertain, err on the side of accepting the query rather than asking for clarification

If the request is specific enough to proceed (company + any topic), respond with exactly 'OK'.
Only ask for clarification if the query has NO company/ticker AND NO specific topic mentioned.

User Request: "{request}"
Response:"""
    
    response = ambiguity_llm.invoke(prompt).content
    
    if response.strip() == "OK":
        print("  - Request is specific. Proceeding to planner.")
        return {"clarification_question": None}
    else:
        print(f"  - Request is ambiguous. Generating clarification question.")
        return {"clarification_question": response}


# ============================================================================
# Step 3.3: The Planner Node
# ============================================================================

supervisor_llm = None
tools_list = []


def initialize_planner(tools: List, api_key: Optional[str] = None):
    """Initialize the planner LLM and tools."""
    global supervisor_llm, tools_list
    if api_key:
        os.environ["OPENAI_API_KEY"] = api_key
    supervisor_llm = ChatOpenAI(model="gpt-4o", temperature=0)
    tools_list = tools


def create_planner_prompt(tools: List) -> str:
    """Create the planner prompt template."""
    tool_descriptions = "\n".join([f"- {tool.name}: {tool.description.strip()}" for tool in tools])
    return f"""You are a master financial analyst agent, the Supervisor. Your task is to create a step-by-step plan to answer the user's request by intelligently selecting from the available tools.
**Available Tools:**
{tool_descriptions}
**Instructions:**
1. Analyze the user's request.
2. Create a clear, step-by-step plan. Each step must be a call to one of the available tools.
3. The final step in your plan should ALWAYS be 'FINISH'.
**Output Format:**
Return the plan as a Python-parseable list of strings. For example: ["librarian_rag_tool_agent('analyze revenue')", "FINISH"]
---
User Request: {{request}}
Plan:"""


planner_prompt_template = None


def planner_node(state: AgentState) -> Dict[str, Any]:
    """Creates a plan to answer the user's request."""
    global supervisor_llm, planner_prompt_template, tools_list
    
    if supervisor_llm is None or not tools_list:
        raise ValueError("Planner not initialized. Call initialize_planner() first.")
    
    print("\n-- Planner Node --")
    request = state['original_request']
    
    if planner_prompt_template is None:
        planner_prompt_template = create_planner_prompt(tools_list)
    
    prompt = planner_prompt_template.format(request=request)
    plan_str = supervisor_llm.invoke(prompt).content
    
    try:
        # Clean up the response (remove markdown code blocks if present)
        plan_str = plan_str.strip()
        if plan_str.startswith("```"):
            # Remove code block markers
            lines = plan_str.split("\n")
            plan_str = "\n".join(lines[1:-1])
        plan_str = plan_str.strip()
        
        # Try to parse as a Python list
        plan = ast.literal_eval(plan_str)
        print(f"  - Generated Plan: {plan}")
        return {"plan": plan}
    except Exception as e:
        print(f"  ⚠️  Error parsing plan: {e}")
        print(f"  - Raw plan string: {plan_str[:200]}...")
        print(f"  - Falling back to simple plan")
        # Fallback: try to extract tool calls manually
        return {"plan": ["FINISH"]}


# ============================================================================
# Step 3.4: The Tool Executor Node
# ============================================================================

tool_map = {}


def initialize_tool_map(tools: List):
    """Initialize the tool map for execution."""
    global tool_map
    tool_map = {tool.name: tool for tool in tools}


def tool_executor_node(state: AgentState) -> Dict[str, Any]:
    """Executes the next tool in the plan."""
    global tool_map
    
    if not tool_map:
        raise ValueError("Tool map not initialized. Call initialize_tool_map() first.")
    
    print("\n-- Tool Executor Node --")
    
    if not state.get('plan'):
        print("  - No plan available. Skipping.")
        return {"plan": [], "intermediate_steps": state.get('intermediate_steps', [])}
    
    next_step = state['plan'][0]
    
    if next_step == "FINISH":
        print("  - Plan is finished.")
        return {"plan": ["FINISH"], "intermediate_steps": state.get('intermediate_steps', [])}
    
    try:
        # Parse tool call: "tool_name('input_string')"
        tool_name = next_step.split('(')[0]
        # Extract the input string from parentheses
        start_idx = next_step.find('(') + 1
        end_idx = next_step.rfind(')')
        tool_input_str = next_step[start_idx:end_idx]
        
        # Handle quotes properly
        if tool_input_str.startswith("'") and tool_input_str.endswith("'"):
            tool_input = tool_input_str[1:-1]
        elif tool_input_str.startswith('"') and tool_input_str.endswith('"'):
            tool_input = tool_input_str[1:-1]
        else:
            # Try to evaluate (for more complex inputs)
            tool_input = ast.literal_eval(tool_input_str)
    except Exception as e:
        print(f"  ⚠️  Error parsing tool call: {e}")
        print(f"  - Skipping step: {next_step}")
        return {"plan": state['plan'][1:], "intermediate_steps": state.get('intermediate_steps', [])}
    
    print(f"  - Executing tool: {tool_name} with input: '{tool_input}'")
    
    if tool_name not in tool_map:
        print(f"  ⚠️  Tool '{tool_name}' not found. Available: {list(tool_map.keys())}")
        return {"plan": state['plan'][1:], "intermediate_steps": state.get('intermediate_steps', [])}
    
    tool_to_call = tool_map[tool_name]
    try:
        result = tool_to_call.invoke(tool_input)
        
        new_intermediate_step = {
            'tool_name': tool_name,
            'tool_input': tool_input,
            'tool_output': result
        }
        
        current_steps = state.get('intermediate_steps', [])
        return {
            "intermediate_steps": current_steps + [new_intermediate_step],
            "plan": state['plan'][1:]  # Remove executed step
        }
    except Exception as e:
        error_msg = f"Error executing tool: {e}"
        print(f"  ❌ {error_msg}")
        
        # Still record the error in intermediate steps
        new_intermediate_step = {
            'tool_name': tool_name,
            'tool_input': tool_input,
            'tool_output': error_msg
        }
        current_steps = state.get('intermediate_steps', [])
        return {
            "intermediate_steps": current_steps + [new_intermediate_step],
            "plan": state['plan'][1:]
        }


# ============================================================================
# Step 3.5: The Auditor Node - Cognitive Self-Correction
# ============================================================================

class VerificationResult(BaseModel):
    """Structured output for the Auditor node."""
    confidence_score: int = Field(description="Score from 1-5 on confidence in the tool's output.")
    is_consistent: bool = Field(description="Is the output internally consistent?")
    is_relevant: bool = Field(description="Is the output relevant to the original user request?")
    reasoning: str = Field(description="Brief reasoning for the scores.")


auditor_llm = None


def initialize_auditor(api_key: Optional[str] = None):
    """Initialize the auditor LLM."""
    global auditor_llm
    if api_key:
        os.environ["OPENAI_API_KEY"] = api_key
    auditor_llm = ChatOpenAI(model="gpt-4o", temperature=0).with_structured_output(VerificationResult)


def verification_node(state: AgentState) -> Dict[str, Any]:
    """Audits the most recent tool output for quality and relevance."""
    global auditor_llm
    
    if auditor_llm is None:
        initialize_auditor()
    
    print("\n-- Auditor (Self-Correction) Node --")
    request = state['original_request']
    
    if not state.get('intermediate_steps'):
        print("  - No intermediate steps to verify. Skipping.")
        return {"verification_history": state.get('verification_history', [])}
    
    last_step = state['intermediate_steps'][-1]
    
    prompt = f"""You are a meticulous fact-checker and auditor. Given the user's original request and the output from a tool, please audit the output.
    
    **User Request:** {request}
    **Tool:** {last_step['tool_name']}
    **Tool Output:** {json.dumps(last_step['tool_output'], indent=2)}
    
    **Audit Checklist:**
    1.  **Relevance:** Is this output directly relevant to answering the user's request? (Score 1-5, where 5 is highly relevant).
    2.  **Consistency:** Is the data internally consistent? (e.g., no contradictory statements).
    
    Based on this, provide a confidence score and a brief reasoning."""
    
    audit_result = auditor_llm.invoke(prompt)
    print(f"  - Audit Confidence Score: {audit_result.confidence_score}/5")
    
    current_history = state.get('verification_history', [])
    return {"verification_history": current_history + [audit_result.model_dump()]}


# ============================================================================
# Step 3.6: Advanced Conditional Router
# ============================================================================

def router_node(state: AgentState) -> str:
    """This node decides the next step in the graph based on the current state."""
    print("\n-- Advanced Router Node --")
    
    # Check for clarification first, this is a terminal state
    if state.get("clarification_question"):
        print("  - Decision: Ambiguity detected. Halting to ask user.")
        return END
    
    # Check if we need to start the main workflow
    if not state.get("plan"):
        print("  - Decision: New request. Routing to planner.")
        return "planner"
    
    # Check the last verification result if it exists
    # Only re-plan if we've tried multiple times and it's consistently failing
    if state.get("verification_history"):
        last_verification = state["verification_history"][-1]
        verification_count = len(state["verification_history"])
        
        # Only re-plan if confidence is very low AND we haven't re-planned too many times
        if last_verification["confidence_score"] < 2 and verification_count < 10:
            print("  - Decision: Verification failed (very low confidence). Returning to planner.")
            # Clear the plan to force replanning, but keep intermediate steps
            state['plan'] = []
            return "planner"
    
    # Check if the plan is complete
    if not state.get("plan") or state["plan"][0] == "FINISH":
        print("  - Decision: Plan is complete. Routing to synthesizer.")
        return "synthesize"
    else:
        print("  - Decision: Plan has more steps. Routing to tool executor.")
        return "execute_tool"


# ============================================================================
# Step 3.7: The Strategist Node - Synthesizer with Causal Inference
# ============================================================================

synthesizer_llm = None


def initialize_synthesizer(api_key: Optional[str] = None):
    """Initialize the synthesizer LLM."""
    global synthesizer_llm
    if api_key:
        os.environ["OPENAI_API_KEY"] = api_key
    synthesizer_llm = ChatOpenAI(model="gpt-4o", temperature=0.2)


def synthesizer_node(state: AgentState) -> Dict[str, Any]:
    """Synthesizes a comprehensive answer with causal inference."""
    global synthesizer_llm
    
    if synthesizer_llm is None:
        initialize_synthesizer()
    
    print("\n-- Strategist (Synthesizer) Node --")
    request = state['original_request']
    
    # Format context from intermediate steps
    context = "\n\n".join([
        f"## Tool: {step['tool_name']}\nInput: {step['tool_input']}\nOutput: {json.dumps(step['tool_output'], indent=2)}"
        for step in state.get('intermediate_steps', [])
    ])
    
    prompt = f"""You are an expert financial analyst acting as a strategist. Your task is to synthesize a comprehensive answer to the user's request based on the context provided by your specialist agents, generating novel insights where possible.

**User Request:**
{request}

**Context from Agents:**
---
{context}
---

**Instructions:**
1.  Carefully review the context from the tool outputs.
2.  Construct a clear, well-written, and accurate answer to the user's original request.
3.  **Connect the Dots (Causal Inference):** After summarizing the findings, analyze the combined information. Is there a plausible causal link or correlation between different pieces of data (e.g., a risk mentioned by the Librarian and a financial trend from the Analyst)?
4.  **Frame as Hypothesis:** Clearly state this connection as a data-grounded hypothesis, using phrases like 'The data suggests a possible link...' or 'One potential hypothesis is...'. This is your key value-add.

Final Answer:
"""
    
    final_answer = synthesizer_llm.invoke(prompt).content
    print("  - Generated final answer with causal inference.")
    return {"final_response": final_answer}


# ============================================================================
# Step 3.8: Compile and Assemble the Graph
# ============================================================================

reasoning_graph = None


def build_reasoning_graph(tools: List, api_key: Optional[str] = None):
    """Build and compile the reasoning graph."""
    global reasoning_graph, tool_map
    
    # Initialize all components
    initialize_gatekeeper(api_key)
    initialize_planner(tools, api_key)
    initialize_tool_map(tools)
    initialize_auditor(api_key)
    initialize_synthesizer(api_key)
    
    # Build the graph
    graph_builder = StateGraph(AgentState)
    
    # Add nodes
    graph_builder.add_node("ambiguity_check", ambiguity_check_node)
    graph_builder.add_node("planner", planner_node)
    graph_builder.add_node("execute_tool", tool_executor_node)
    graph_builder.add_node("verify", verification_node)
    graph_builder.add_node("synthesize", synthesizer_node)
    
    # Define the entry point
    graph_builder.set_entry_point("ambiguity_check")
    
    # Define the conditional edge from the ambiguity checker
    graph_builder.add_conditional_edges(
        "ambiguity_check",
        lambda state: "planner" if state.get("clarification_question") is None else END,
        {"planner": "planner", END: END}
    )
    
    # After planning, always execute a tool
    graph_builder.add_edge("planner", "execute_tool")
    
    # After execution, always verify
    graph_builder.add_edge("execute_tool", "verify")
    
    # The ADVANCED ROUTER connects the verification step to the next logical node
    graph_builder.add_conditional_edges(
        "verify",
        router_node,
        {
            "planner": "planner",
            "execute_tool": "execute_tool",
            "synthesize": "synthesize",
        }
    )
    
    # The synthesizer is a terminal node
    graph_builder.add_edge("synthesize", END)
    
    # Compile the graph
    reasoning_graph = graph_builder.compile()
    print("✅ Reasoning graph compiled successfully!")
    
    return reasoning_graph


def run_reasoning_engine(query: str, tools: List, api_key: Optional[str] = None, recursion_limit: int = 30):
    """Run the reasoning engine with a query."""
    global reasoning_graph
    
    if reasoning_graph is None:
        build_reasoning_graph(tools, api_key)
    
    print(f"\n{'='*60}")
    print(f"🤖 Reasoning Engine")
    print(f"{'='*60}")
    print(f"Query: {query}")
    print(f"{'='*60}\n")
    
    # Ensure initial state has empty lists for accumulation
    inputs = {
        "original_request": query,
        "verification_history": [],
        "intermediate_steps": [],
        "plan": []
    }
    
    final_state = {}
    # Use streaming to see the flow, but capture the last state
    # Set recursion limit to prevent infinite loops
    config = {"recursion_limit": recursion_limit}
    
    try:
        for output in reasoning_graph.stream(inputs, stream_mode="values", config=config):
            final_state.update(output)
    except Exception as e:
        if "recursion_limit" in str(e):
            print(f"\n⚠️  Recursion limit reached. Using current state for final answer.")
            # Try to synthesize with what we have
            if final_state.get('intermediate_steps'):
                try:
                    synth_result = synthesizer_node(final_state)
                    final_state.update(synth_result)
                except:
                    pass
        else:
            raise
    
    print(f"\n{'='*60}")
    if final_state.get('clarification_question'):
        print("📝 FINAL RESPONSE (CLARIFICATION)")
        print(f"{'='*60}")
        print(final_state['clarification_question'])
    elif final_state.get('final_response'):
        print("📊 FINAL SYNTHESIZED RESPONSE")
        print(f"{'='*60}")
        print(final_state['final_response'])
    elif final_state.get('intermediate_steps'):
        print("📊 PARTIAL RESPONSE (from intermediate steps)")
        print(f"{'='*60}")
        print("Due to complexity, here are the tool outputs:")
        for i, step in enumerate(final_state['intermediate_steps'], 1):
            print(f"\n{i}. {step['tool_name']}: {step['tool_output'][:300]}...")
    else:
        print("⚠️  No response generated")
    print(f"{'='*60}\n")
    
    return final_state


# ============================================================================
# Main Function
# ============================================================================

def main():
    """Main function for CLI usage."""
    parser = argparse.ArgumentParser(
        description="Phase 3: Reasoning Engine - Orchestrating the Reasoning Engine",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Simple query
  python3 reasoning_engine.py --query "What is Microsoft's revenue strategy?"
  
  # Ambiguous query (will trigger clarification)
  python3 reasoning_engine.py --query "Tell me about Microsoft's performance"
  
  # Complex query requiring multiple tools
  python3 reasoning_engine.py --query "Analyze Microsoft's revenue and find competitive risks"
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
        '--tavily-api-key',
        type=str,
        help='Tavily API key for web search (optional if TAVILY_API_KEY env var is set)'
    )
    
    args = parser.parse_args()
    
    if not REASONING_AVAILABLE:
        sys.exit(1)
    
    # Load tools
    print("🔧 Setting up tools...")
    
    # Load vector store if available
    vector_config = None
    try:
        vector_config = load_vector_store_config(
            qdrant_path=args.qdrant_path if not args.qdrant_url else None,
            qdrant_url=args.qdrant_url,
            collection_name=args.collection_name
        )
    except Exception as e:
        print(f"⚠️  Could not load vector store: {e}")
    
    # Load SQL database if available
    db = None
    try:
        db = load_sql_database(args.db_path)
    except Exception as e:
        print(f"⚠️  Could not load SQL database: {e}")
    
    # Setup tools for agent
    try:
        setup_tools_for_agent(
            vector_config=vector_config,
            db=db,
            tavily_api_key=args.tavily_api_key,
            api_key=args.api_key
        )
    except Exception as e:
        print(f"❌ Error setting up tools: {e}")
        sys.exit(1)
    
    # Get tools
    tools = get_agent_tools()
    if not tools:
        print("❌ No tools available. At least one tool must be configured.")
        sys.exit(1)
    
    print(f"✅ {len(tools)} tool(s) available: {[t.name for t in tools]}\n")
    
    # Run the reasoning engine
    try:
        run_reasoning_engine(args.query, tools, args.api_key)
    except Exception as e:
        print(f"\n❌ Error running reasoning engine: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

