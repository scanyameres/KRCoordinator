"""
Sprint 3 - Part 3: state, reducers and short-term memory.

A tool-calling agent built on a raw StateGraph (topics 5-7):
  - one tool (fake weather lookup), bound with bind_tools and run by ToolNode;
  - the assistant -> tools -> assistant loop, routed by tools_condition;
  - short-term memory: compile(checkpointer=InMemorySaver()) + thread_id;
  - trimming: trim_messages limits what the MODEL SEES, while the STORED
    state (get_state) keeps the full history.

Run it and choose:
  1) the scripted demo, which shows memory per thread and trimming, or
  2) an interactive chat, where you talk to the graph yourself, switch
     threads, change the trim window and inspect the stored state (type /help).
"""

import os
from typing import Annotated

from typing_extensions import TypedDict
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, trim_messages
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
# How many messages the model sees per call, system prompt included
# (token_counter=len counts messages, not tokens). Small on purpose, so you can
# watch trimming happen after a few turns. Change it in the chat with /window.
MAX_VISIBLE_MESSAGES = 6

SYSTEM_PROMPT = SystemMessage(
    "You are a friendly assistant. Answer briefly. "
    "Use the get_weather tool when asked about the weather."
)

llm = ChatOpenAI(
    model="openai/gpt-6-luna",
    api_key=os.environ["OPENROUTER_API_KEY"],
    base_url="https://openrouter.ai/api/v1",
)


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------
class State(TypedDict):
    # add_messages is the reducer: messages returned by a node are APPENDED to
    # the list (or replace the message with the same id); they never overwrite it.
    messages: Annotated[list, add_messages]


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------
@tool
def get_weather(location: str) -> str:
    """Get the current weather for a location."""
    # Fake lookup: always sunny. The docstring above is what the model reads.
    return f"The current weather in {location} is sunny with a temperature of 25°C."


tools = [get_weather]
llm_with_tools = llm.bind_tools(tools)


# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------
def assistant(state: State):
    """Calls the model on a trimmed view of the history and stores only its reply."""
    visible = trim_messages(
        [SYSTEM_PROMPT] + state["messages"],
        strategy="last",
        max_tokens=MAX_VISIBLE_MESSAGES,
        token_counter=len,         # count messages, not tokens
        include_system=True,       # always keep the system prompt
        start_on="human",          # never start on an orphan tool result
        end_on=("human", "tool"),
    )
    # The system prompt is not stored in the state, so leave it out of the count.
    print(f"   [model sees {len(visible) - 1} of {len(state['messages'])} stored messages]")

    response = llm_with_tools.invoke(visible)
    return {"messages": [response]}  # only the new message; the reducer appends it


# ---------------------------------------------------------------------------
# Graph
# ---------------------------------------------------------------------------
structure = (
    StateGraph(State)
    .add_node("assistant", assistant)
    .add_node("tools", ToolNode(tools))
    .add_edge(START, "assistant")
    .add_conditional_edges("assistant", tools_condition)  # -> "tools" or END
    .add_edge("tools", "assistant")                       # the loop
)

checkpointer = InMemorySaver()
graph = structure.compile(checkpointer=checkpointer)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def config_for(thread_id: str) -> dict:
    """Every run on a checkpointed graph must say which thread (conversation) it belongs to."""
    return {"configurable": {"thread_id": thread_id}}


def ask(thread_id: str, text: str) -> str:
    """Sends one user message on a thread and prints the assistant's final reply."""
    result = graph.invoke({"messages": [("user", text)]}, config_for(thread_id))
    reply = result["messages"][-1].content
    print(f"[thread {thread_id}] Assistant: {reply}")
    return reply


def show_state(thread_id: str) -> None:
    """Prints the FULL stored history of a thread, which is never trimmed."""
    messages = graph.get_state(config_for(thread_id)).values.get("messages", [])
    print(f"\n=== Stored state of thread {thread_id}: {len(messages)} messages ===")
    for m in messages:
        m.pretty_print()


# ---------------------------------------------------------------------------
# 1) Scripted demo
# ---------------------------------------------------------------------------
def demo() -> None:
    script = [
        ("1", "Hi, I'm Ana"),
        ("1", "What's my name?"),                # same thread: remembers
        ("2", "What's my name?"),                # new thread: doesn't know
        ("1", "What's the weather in Madrid?"),  # tool call; trimming kicks in
        ("1", "What's the weather in Paris?"),
        ("1", "What's my name?"),                # intro trimmed away: forgets...
    ]
    for thread_id, text in script:
        print(f"\n[thread {thread_id}] You: {text}")
        ask(thread_id, text)
    show_state("1")                              # ...but it is still stored


# ---------------------------------------------------------------------------
# 2) Interactive chat
# ---------------------------------------------------------------------------
HELP = """Commands:
  /thread <id>   switch to (or start) a thread, e.g. /thread 2
  /window <n>    set how many messages the model sees (now {window})
  /state         show the full stored history of the current thread
  /help          show this help
  /quit          exit
Anything else is sent to the assistant."""


def chat() -> None:
    global MAX_VISIBLE_MESSAGES  # /window changes the setting the assistant node reads
    thread_id = "1"
    print(HELP.format(window=MAX_VISIBLE_MESSAGES))

    while True:
        text = input(f"\n[thread {thread_id}] You: ").strip()
        command, _, arg = text.partition(" ")

        if not text:
            continue
        elif command == "/quit":
            break
        elif command == "/help":
            print(HELP.format(window=MAX_VISIBLE_MESSAGES))
        elif command == "/state":
            show_state(thread_id)
        elif command == "/thread" and arg:
            thread_id = arg.strip()
            print(f"Switched to thread {thread_id}")
        elif command == "/window" and arg.strip().isdigit():
            MAX_VISIBLE_MESSAGES = int(arg)
            print(f"The model now sees at most {MAX_VISIBLE_MESSAGES} messages")
        elif command.startswith("/"):
            print("Unknown or incomplete command. Type /help.")
        else:
            ask(thread_id, text)


if __name__ == "__main__":
    choice = input("1) scripted demo   2) interactive chat   > ").strip()
    if choice == "1":
        demo()
    else:
        chat()


# ---------------------------------------------------------------------------
# Earlier experiments (kept for reference, not executed)
# ---------------------------------------------------------------------------
"""
# Version 2: plain chatbot with memory, no tools.
def chatbot_node(state: State):
    response = llm.invoke(state["messages"])
    return {"messages": [response]}

structure = (
    StateGraph(State)
    .add_node("chatbot_node", chatbot_node)
    .add_edge(START, "chatbot_node")
    .add_edge("chatbot_node", END)
)

# Version 1: three nodes in a row; the state has one string field and no
# reducer, so each node overwrites invoke_input.
class State(TypedDict):
    invoke_input: str

def node_a(state: State):
    print("Node A")
    print(f"Current state: {state}")
    return {"invoke_input": state["invoke_input"] + "a"}

def node_b(state: State):
    print("Node B")
    print(f"Current state: {state}")
    return {"invoke_input": state["invoke_input"] + "b"}

def node_c(state: State):
    print("Node C")
    print(f"Current state: {state}")
    return {"invoke_input": state["invoke_input"] + "c"}

structure = (
    StateGraph(State)
    .add_node("node_a", node_a)
    .add_node("node_b", node_b)
    .add_node("node_c", node_c)
    .add_edge(START, "node_a")
    .add_edge("node_a", "node_b")
    .add_edge("node_b", "node_c")
    .add_edge("node_c", END)
)
"""
