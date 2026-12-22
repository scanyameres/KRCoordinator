"""Work on event proposals from the terminal (local demo, fake data).

The web interface (`app/api.py` and `frontend/`) does the same with more
comfort. This script is the quickest way to try the graph without it.

Run from the `backend` folder:

    uv run python -m app.run_case            # choose an email and work on it
    uv run python -m app.run_case --graph    # print the graph as a Mermaid diagram

The emails come from `sample_data/fake_emails.json` or the real mailbox
(MAIL_SOURCE in `.env`, see `app/emails.py`); nothing is sent anywhere.
Each email starts a case. (Adding an email to an existing case is only
possible in the web interface.) The state of every case is saved in
`backend/data/cases.sqlite`, so you can stop the program and continue later.
"""

import sys

from langchain_core.messages import HumanMessage
from langgraph.types import Command

from app.emails import load_emails
from app.planning.cases import config_for, get_graph
from app.planning.state import DETAIL_NAMES, detail_status

LINE = "-" * 72


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def case_status(graph, config: dict) -> str:
    """Describe where a case stands, read from its saved state."""
    snapshot = graph.get_state(config)
    if not snapshot.values:
        return "new"
    if snapshot.interrupts:
        return "waiting for review"
    if snapshot.next:
        return "stopped by an error"
    return snapshot.values.get("status") or "unknown"


def read_text(prompt: str) -> str:
    """Read several lines from the keyboard. A line with only "." ends the text."""
    print(f'{prompt} (finish with a line that contains only "."):')
    lines = []
    while (line := input()) != ".":
        lines.append(line)
    return "\n".join(lines).strip()


def run(graph, graph_input, config: dict) -> None:
    """Run the graph until it pauses or ends. A failure does not lose the case."""
    print("\nWorking...")
    try:
        graph.invoke(graph_input, config)
    except Exception as error:
        print(f"The run stopped with an error: {error}")
        print("Everything up to that point is saved. Choose the case again to continue.")


def show_case(graph, config: dict) -> None:
    """Print the conversation, the check results and the draft of a case."""
    state = graph.get_state(config).values

    print(f"\n{LINE}\nCONVERSATION")
    for message in state["messages"]:
        sender = "Organiser" if message.type == "human" else "Kulturraum (sent reply)"
        print(f"\n[{sender}]\n{message.content}")

    # The short first reply is only relevant until a full reply has been sent.
    if state.get("acknowledgement") and len(state["messages"]) == 1:
        print(f"\n{LINE}\nFIRST SHORT REPLY (sent)\n{state['acknowledgement']}")

    if state.get("category"):
        print(f"\n{LINE}\nKIND OF REQUEST: {state['category']} ({state['category_reason']})")

    if state.get("general_check"):
        print(f"\n{LINE}\nNOTES\n{state['general_check']['notes']}")

    if state.get("event"):
        print(f"\n{LINE}\nEVENT DETAILS")
        for name in DETAIL_NAMES:
            value = state["event"].get(name)
            status = detail_status(state["event"], name)
            print(f"  {name:<18} {'-' if value is None else value}  [{status}]")

    if state.get("draft"):
        print(f"\n{LINE}\nCHECKS")
        for name in ("values_check", "calendar_check", "infrastructure_check"):
            check = state.get(name)
            if not check:  # the general path runs no event checks
                continue
            print(f"- {name}: {check['status']} (confidence {check['confidence']:.2f})")
            print(f"    {check['notes']}")
            for conflict in check.get("conflicts", []):
                print(f"    SOURCES DISAGREE: {conflict}")

        flag = "UNCERTAIN, please read carefully" if state["uncertain"] else "ready"
        print(f"\nDECISION: {state['decision']}   DRAFT IS: {flag}")
        print(f"\n{LINE}\nDRAFT REPLY\n{state['draft']}")

    print(f"\n{LINE}\nSTEPS SO FAR")
    for step in state["steps"]:
        print(f"  {step}")
    print(LINE)


# ---------------------------------------------------------------------------
# The three things a volunteer can do with a case
# ---------------------------------------------------------------------------
def start_case(graph, email: dict, config: dict) -> None:
    """Feed the first email of a case into the graph."""
    text = f"From: {email['sender']}\nSubject: {email['subject']}\n\n{email['body']}"
    run(graph, {"messages": [HumanMessage(text)]}, config)


def review_knowledge(graph, config: dict, notes: list[dict]) -> dict | None:
    """Ask about each fact found in the volunteer's input. None means "later"."""
    print(f"\n{LINE}\nYOUR INPUT CONTAINS FACTS ABOUT THE KULTURRAUM")
    choices = []
    for note in notes:
        print(f"\n[{note['kind']}] {note['fact']}" + (f"  (until {note['until']})" if note["until"] else ""))
        if note["kind"] == "conflict":
            print(f"  WARNING: {note['source_document']} says: {note['source_quote']}")
            print(f"  {note['question']}")
        choice = input("  [k]eep  [u]pdate  [d]iscard  [b]ack to the draft, I was wrong  [l]ater > ").strip().lower()
        if choice == "l":
            return None
        if choice == "b":
            return {"choices": [{"action": "discard"} for _ in notes], "back_to_draft": True}
        if choice == "u":
            fact = input("  New text (empty = keep the text) > ").strip() or note["fact"]
            until = input("  Valid until YYYY-MM-DD (empty = permanent) > ").strip() or None
            choices.append({"action": "edit", "fact": fact, "until": until})
        elif choice == "k":
            choices.append({"action": "keep", "fact": note["fact"], "until": note["until"]})
        else:
            choices.append({"action": "discard"})
    return {"choices": choices, "back_to_draft": False}


def review_calendar(requests: list[dict]) -> dict | None:
    """Approve or reject each calendar change the agent proposes. None means "later"."""
    print(f"\n{LINE}\nTHE ASSISTANT WANTS TO CHANGE THE CALENDAR (nothing changed yet)")
    decisions = []
    for request in requests:
        print(f"\n  {request['description']}")
        choice = input("  [a]pprove  [r]eject  [l]ater > ").strip().lower()
        if choice == "l":
            return None
        if choice == "a":
            decisions.append({"type": "approve"})
        else:
            reason = input("  Why? (optional, the assistant reads it) > ").strip()
            decisions.append({"type": "reject", "message": reason} if reason else {"type": "reject"})
    return {"decisions": decisions}


def review(graph, config: dict) -> None:
    """Show the draft and pass the volunteer's answer back into the graph."""
    while case_status(graph, config) == "waiting for review":
        interrupt_value = graph.get_state(config).interrupts[0].value
        if "action_requests" in interrupt_value:  # HumanInTheLoopMiddleware in revise_draft
            answer = review_calendar(interrupt_value["action_requests"])
            if answer is None:
                print("Left waiting for review.")
                return
            run(graph, Command(resume=answer), config)
            continue
        if interrupt_value.get("type") == "knowledge":
            answer = review_knowledge(graph, config, interrupt_value["notes"])
            if answer is None:
                print("Left waiting for review.")
                return
            run(graph, Command(resume=answer), config)
            continue

        show_case(graph, config)
        choice = input(
            "[a]pprove  [e]dit yourself  [r]evise with feedback  re[j]ect  [l]ater > "
        ).strip().lower()

        if choice == "a":
            answer = {"action": "approve"}
        elif choice == "e":
            answer = {"action": "edit", "text": read_text("Your text")}
        elif choice == "r":
            answer = {"action": "revise", "text": read_text("What should change")}
        elif choice == "j":
            answer = {"action": "reject"}
        elif choice == "l":
            print("Left waiting for review.")
            return
        else:
            continue

        # Continue the paused graph: interrupt() in human_review returns `answer`.
        run(graph, Command(resume=answer), config)

    print(f"\nCase status: {case_status(graph, config)}")


def add_reply(graph, config: dict) -> None:
    """Add the organiser's answer to a case and let the graph work on it."""
    show_case(graph, config)
    text = read_text("Type the organiser's answer, or nothing to go back")
    if text:
        # Same thread_id: the graph starts again with the whole conversation.
        run(graph, {"messages": [HumanMessage(text)]}, config)
        review(graph, config)


# ---------------------------------------------------------------------------
# Menu
# ---------------------------------------------------------------------------
def main() -> None:
    graph = get_graph()

    if "--graph" in sys.argv:
        print(graph.get_graph().draw_mermaid())
        return

    emails = load_emails()
    while True:
        print("\nEmails:")
        for number, email in enumerate(emails, start=1):
            status = case_status(graph, config_for(email["id"]))
            print(f"  {number}. [{status:<18}] {email['subject']}  ({email['sender']})")

        choice = input("\nNumber of the email to work on, or q to quit > ").strip().lower()
        if choice == "q":
            break
        if not choice.isdigit() or not 1 <= int(choice) <= len(emails):
            continue

        email = emails[int(choice) - 1]
        config = config_for(email["id"])
        status = case_status(graph, config)

        if status == "new":
            start_case(graph, email, config)
            review(graph, config)
        elif status == "waiting for review":
            review(graph, config)
        elif status == "stopped by an error":
            run(graph, None, config)  # None = continue from the last saved step
            review(graph, config)
        else:
            add_reply(graph, config)


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print("\nBye.")
