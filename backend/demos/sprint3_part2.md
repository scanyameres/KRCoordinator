Overview
You now understand what agents are and why they matter. This part focuses on making them production-ready. Using LangChain's create_agent, you will learn how to manage agent state beyond simple message history — tracking domain-specific information, persisting state across sessions, and giving tools access to shared context. You will also implement middleware patterns for input validation, authorisation, and error handling: the kind of reliability engineering that separates a demo from a deployable system.

Table of contents
Building production-ready agents with LangChain
Agent state - beyond message history
The problem with messages-only memory
What is agent state?
Defining custom state
Setup: connect to OpenRouter
State persistence
Tool state - reading and writing
The challenge
Solution: ToolRuntime
Reading state in tools
Writing state from tools
Context vs state
Middleware - production agent control
What makes agents production-ready?
The middleware concept
The 6 middleware hooks
Example: Input validation middleware
Example: Tool authorisation
Example: Error handling
Built-in middleware
Middleware execution order
Putting it all together
Key concepts summary
State
Tool state access
Middleware
Lab 1: State management and tool state
Lab 2: Middleware for production
Estimated time to complete: 2 hours for reading and understanding core patterns, plus around 10 hours for practical labs.

Building production-ready agents with LangChain
alt_text
Preview

In Sprint 2, you learned the fundamentals of create_agent: how to create tools, add memory with checkpointers, and build basic conversational agents. Now it's time to master the three pillars of production agents:

Agent State - Moving beyond message history to track domain-specific information
Tool State Access - Giving tools read and write access to agent state
Middleware - The control layer that makes agents production-ready
In Sprint 2 Part 5, you learned that create_agent is built on LangGraph. In this lesson, we'll show you how to leverage LangChain's create_agent for real-world complexity. In Sprint 3 Part 3, you'll learn LangGraph directly for even greater control.

Agent state - beyond message history
The problem with messages-only memory
By default, agents only track conversation messages. But what if you're building:

A shopping assistant that needs to remember the user's cart items, budget, and preferences?
A research agent that accumulates findings, sources, and topics across multiple searches?
A customer support bot that tracks the user's account tier, open tickets, and resolution history?
Messages alone aren't enough. You need custom state.

What is agent state?
Agent state is structured data that persists throughout a conversation thread. Think of it as the agent's "working memory", i.e., information it can read and update as it works.

Key distinction:

Messages: The conversation history (what was said)
State: Domain-specific data (what the agent knows and tracks)
Defining custom state
Custom state must extend AgentState (Python | JavaScript). You have two approaches:

Setup: connect to OpenRouter
All code in this lesson assumes you have constructed a model client that points at OpenRouter. OpenRouter exposes an OpenAI-compatible API, so we reuse ChatOpenAI and only change the base_url and key. Set OPENROUTER_API_KEY in your environment first.

Python
from langchain_openai import ChatOpenAI
import os

llm = ChatOpenAI(
    model="openai/gpt-6-luna",
    base_url="https://openrouter.ai/api/v1",
    api_key=os.environ["OPENROUTER_API_KEY"],
)
JavaScript
Every example below uses this llm variable as the model= argument to create_agent.

Approach 1: State schema parameter
Define your state schema and pass it to create_agent:

Python
from langchain.agents import create_agent, AgentState

# Define custom state by extending AgentState
class ShoppingState(AgentState):
    cart_items: list[str]
    budget: float
    preferred_category: str

# Pass it to create_agent
agent = create_agent(
    model=llm,
    tools=[search_products, add_to_cart],
    state_schema=ShoppingState
)

# Now you can initialize state when invoking
agent.invoke({
    "messages": [{"role": "user", "content": "Find laptops under $1000"}],
    "cart_items": [],
    "budget": 1000.0,
    "preferred_category": "electronics"
})
When to use this: When your state is primarily used by tools and you want a simple, direct approach.

JavaScript
Approach 2: State via middleware (recommended)
This approach keeps state conceptually scoped to the middleware that uses it:

Python
from langchain.agents import AgentState, create_agent
from langchain.agents.middleware import AgentMiddleware

class ResearchState(AgentState):
    topics_explored: list[str]
    findings: dict[str, str]
    source_urls: list[str]

class ResearchMiddleware(AgentMiddleware):
    state_schema = ResearchState

    def before_model(self, state, runtime):
        # Initialize empty state if first run
        if not state.get("topics_explored"):
            return {
                "topics_explored": [],
                "findings": {},
                "source_urls": []
            }
        return None

agent = create_agent(
    model=llm,
    tools=[web_search, summarize_findings],
    middleware=[ResearchMiddleware()]
)
Why this is preferred: State is scoped to the middleware that manages it, making your code more modular and maintainable.

JavaScript
State persistence
State persists across conversation turns within the same thread. When you use a checkpointer with thread_id, the agent remembers state between invocations:

# First invocation
agent.invoke(
    {"messages": [{"role": "user", "content": "Research AI agents"}]},
    {"configurable": {"thread_id": "research-session-1"}}
)

# Second invocation - agent still has state from first call
agent.invoke(
    {"messages": [{"role": "user", "content": "What have we learned so far?"}]},
    {"configurable": {"thread_id": "research-session-1"}}  # Same thread
)
Tool state - reading and writing
The challenge
In Sprint 2, you built tools that take arguments from the LLM and return results. But real tools often need:

Context awareness: "What's the user's current cart?" "What tier subscription do they have?"
State updates: "Add this item to the cart" "Mark this task as complete"
Control flow: "Stop and ask the user for approval" "Skip the next step"
Standard tool parameters won't work, as you don't want to expose the tool's internal state to the LLM's tool schema.

Solution: ToolRuntime
The ToolRuntime parameter gives tools access to runtime information without exposing it to the LLM.

Think of it as a "backdoor" to the agent's internals that only the tool implementation sees.

Reading state in tools
Python
from langchain.tools import tool, ToolRuntime
from langchain.agents import create_agent, AgentState

class ShoppingState(AgentState):
    cart_items: list[str]
    budget: float

@tool
def check_budget_remaining(item_price: float, runtime: ToolRuntime) -> str:
    """Check if an item fits within the user's budget."""
    # Access state via runtime - this parameter is HIDDEN from the LLM
    budget = runtime.state.get("budget", 0)
    cart_items = runtime.state.get("cart_items", [])

    spent = len(cart_items) * 50  # Simplified calculation
    remaining = budget - spent

    if item_price <= remaining:
        return f"Yes, ${item_price} fits in your ${remaining} remaining budget"
    else:
        return f"No, only ${remaining} left in budget"

# The LLM only sees: check_budget_remaining(item_price: float)
# It doesn't know about the runtime parameter
Key insight: The LLM sees check_budget_remaining(item_price: float) in the tool schema. The runtime parameter is completely hidden; it's injected automatically by LangChain.

JavaScript
Writing state from tools
Tools can update state by returning a Command object:

Python
from langchain.tools import tool, ToolRuntime
from langgraph.types import Command
from langchain.messages import ToolMessage

@tool
def add_item_to_cart(item_name: str, runtime: ToolRuntime) -> Command:
    """Add an item to the shopping cart."""
    current_cart = runtime.state.get("cart_items", [])
    updated_cart = current_cart + [item_name]

    # Return Command to update state
    return Command(update={
        "cart_items": updated_cart,
        "messages": [
            ToolMessage(
                content=f"Added {item_name} to cart. Cart now has {len(updated_cart)} items.",
                tool_call_id=runtime.tool_call_id
            )
        ]
    })

@tool
def view_cart(runtime: ToolRuntime) -> str:
    """Show what's in the cart."""
    cart = runtime.state.get("cart_items", [])
    if not cart:
        return "Cart is empty"
    return f"Cart contains: {', '.join(cart)}"
The pattern:

Read current state from runtime.state
Compute the update
Return Command(update={...}) with new state values
JavaScript
Context vs state
State is mutable data that changes during the conversation:

Cart items, search results, task lists
Context is immutable configuration that stays constant:

User ID, API keys, database connections, subscription tier
Access context via runtime.context (Python) or config.context (JavaScript).

Middleware - production agent control
What makes agents production-ready?
The difference between a demo and a production agent:

Demo Agent	Production Agent
No input validation	Validates and sanitises all inputs
Unlimited API calls	Rate limits and cost controls
Exposes sensitive data	Redacts PII, applies guardrails
No error handling	Graceful failures with retries
No audit trail	Comprehensive logging
Middleware is how you add these production features.

The middleware concept
Middleware (Python | JavaScript) intercepts the agent execution flow at specific points, letting you:

Inspect what's happening
Modify data (requests, responses, state)
Make decisions (allow/block, retry/fail)
Think of middleware as "checkpoints" in the agent loop where you can intervene.

The 6 middleware hooks
Hook	When	Common Uses
before_agent	Before agent starts	Validate request, load user data
before_model	Before LLM call	Trim messages, inject context, modify prompt
wrap_model_call	Around LLM call	Dynamic model selection, request interception
wrap_tool_call	Around tool call	Authorisation, logging, error handling
after_model	After LLM response	Output validation, content filtering
after_agent	After agent completes	Save results, cleanup, analytics
Example: Input validation middleware
Python
from langchain.agents.middleware import AgentMiddleware

class InputValidationMiddleware(AgentMiddleware):
    def before_model(self, state, runtime):
        messages = state.get("messages", [])

        # Keep conversation manageable - only last 20 messages
        if len(messages) > 20:
            return {"messages": messages[-20:]}

        return None  # No changes

agent = create_agent(
    model=llm,
    tools=[search, calculate],
    middleware=[InputValidationMiddleware()]
)
What this does: Before every LLM call, checks message count. If over 20, trims to most recent 20. Prevents context overflow.

JavaScript
Example: Tool authorisation
Python
from langchain.agents.middleware import wrap_tool_call
from langchain_core.messages import ToolMessage

@wrap_tool_call
def authorize_tools(request, handler):
    """Only allow certain tools based on user tier."""
    tool_name = request.tool_call["name"]

    # Imagine we have user tier in context
    # user_tier = request.runtime.context.tier

    # For demo, we'll block "expensive" tools
    expensive_tools = ["web_scrape_full_site", "train_model"]

    if tool_name in expensive_tools:
        return ToolMessage(
            content=f"Tool '{tool_name}' requires premium subscription",
            tool_call_id=request.tool_call["id"]
        )

    # Allow the tool to run
    return handler(request)

agent = create_agent(
    model=llm,
    tools=[search, web_scrape_full_site, train_model],
    middleware=[authorize_tools]
)
What this does: Intercepts every tool call. Blocks premium tools with an error message instead of running them.

JavaScript
Example: Error handling
Python
from langchain.agents.middleware import wrap_tool_call
from langchain_core.messages import ToolMessage

@wrap_tool_call
def handle_tool_errors(request, handler):
    """Catch tool errors and return friendly messages."""
    try:
        print(f"[TOOL] Calling {request.tool_call['name']}")
        result = handler(request)
        print(f"[TOOL] Success: {request.tool_call['name']}")
        return result
    except Exception as e:
        print(f"[TOOL] Error in {request.tool_call['name']}: {e}")
        return ToolMessage(
            content=f"Tool encountered an error: {str(e)[:100]}. Please try a different approach.",
            tool_call_id=request.tool_call["id"]
        )
What this does: Wraps every tool call in try/except. On failure, returns error message to the agent instead of crashing.

JavaScript
Built-in middleware
LangChain provides ready-to-use middleware for common patterns:

SummarizationMiddleware: Automatically summarises old messages when conversation gets long
HumanInTheLoopMiddleware: Pauses execution for human approval on sensitive tool calls
PIIMiddleware: Redacts personally identifiable information
See the official LangChain documentation for usage details.

Middleware execution order
Multiple middleware run in a specific order:

User sends message
    ↓
middleware1.before_agent()
middleware2.before_agent()
middleware3.before_agent()
    ↓
[Agent loop begins]
    ↓
middleware1.before_model()
middleware2.before_model()
middleware3.before_model()
    ↓
middleware1.wrap_model_call(
  middleware2.wrap_model_call(
    middleware3.wrap_model_call(
      → MODEL CALL →
    )
  )
)
    ↓
middleware3.after_model()
middleware2.after_model()
middleware1.after_model()
    ↓
[If tool calls needed, similar wrap pattern]
    ↓
middleware3.after_agent()
middleware2.after_agent()
middleware1.after_agent()
    ↓
Response to user
Key pattern:

before_* hooks: Run first-to-last
wrap_* hooks: Wrap around each other, with the first wrapping the next, and so on
after_* hooks: Run last-to-first (reverse order)
Putting it all together
Let's see how state, tools, and middleware work together in a complete flow:

1. User: "Add a laptop to my cart and check if I can afford it"

2. [before_agent middleware]
   ✓ Validate user is authenticated
   ✓ Load user's budget from database into state

3. [before_model middleware]
   ✓ Trim old messages if needed
   ✓ Inject user preferences into system prompt

4. [Model decides: call add_item_to_cart("laptop")]

5. [wrap_tool_call middleware]
   ✓ Check user has permission for this tool
   ✓ Log the tool call for audit trail

6. [Tool: add_item_to_cart]
   ✓ Read current cart from state via ToolRuntime
   ✓ Add laptop to cart
   ✓ Return Command to update state

7. [State updated: cart_items = ["laptop"]]

8. [Model decides: call check_budget_remaining(800)]

9. [wrap_tool_call middleware]
   ✓ Authorize and log

10. [Tool: check_budget_remaining]
    ✓ Read budget from state
    ✓ Calculate remaining budget
    ✓ Return result

11. [after_model middleware]
    ✓ Check response doesn't contain PII
    ✓ Validate output format

12. [after_agent middleware]
    ✓ Save conversation to database
    ✓ Track metrics (tokens used, tools called)

13. Response: "I've added the laptop to your cart. At $800, it fits
    within your $1000 budget. You have $200 remaining."
Every step is controlled and observable. That's production-ready.

Key concepts summary
State
Purpose: Track domain-specific information beyond messages
How: Extend AgentState with custom fields
When: Shopping carts, research findings, task lists, user preferences
Persistence: Tied to thread ID via checkpointers
Tool state access
Purpose: Let tools read and write agent state
How: ToolRuntime parameter (hidden from LLM)
Read: runtime.state["field_name"]
Write: Return Command(update={...})
Context: Immutable config via runtime.context
Middleware
Purpose: Add production features (auth, logging, guardrails, error handling)
How: Hooks at 6 execution points
Key hooks: before_model, wrap_tool_call, after_model
Pattern: Inspect → Decide → Modify
Order: before (first-to-last), wrap (nested), after (last-to-first)