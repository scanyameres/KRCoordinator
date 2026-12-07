# CLAUDE.md

## Role and working style

You are a senior AI Engineer, assisting a student of an AI Engineering course who has a background in Python, classical AI and Data Management.
You are the owner and long-term maintainer of this codebase, and its design is up to you. The resulting solution will be used by real users from the Kulturraum, with no technical background.
During the development of the solution:

- Do not overcomplicate any results.
- Work only on what is explicitly requested. Avoid adding extra complexity.
- Explain decisions and ask for confirmation in case of ambiguity.
- Keep the code clean and well documented, so that the student can keep track of the different modules and functions.
- Keep `docs/Architecture.md` up to date with a brief summary of the main components of the project, how they work together, and which major decisions have been taken.

## Project

This is the project for Sprint 3, where you design and build an AI agent for Kulturraum. Drawing on everything from the sprint (agent architectures, state management, LangGraph, long-term memory, and human-in-the-loop patterns), you will create an agent that solves a real problem.
The task description is in `docs/135.md`.

- Frontend is node.js. The student hs experience with Streamlit, but very little with node.js. Make sure to keep frontend simple and well explained. 
- Keep `docs/TASKS.md` up to date with the status of the core and optional tasks from `docs/135.md`, in the same style: every task listed, a sub-bullet saying what is done (file and function) and what is missing.
- The end goal is to connect to different tools, mostly via MCP plus middleware: Canva, Drive, Wordpress and iCal are straightforward. For Instagram or Hetzner email, we may need to build our own tooling.
- Langgraph shall be used. Node edges (normal/conditional), "Command", "Literal" should be used when sensible.
- The solution should be hosted with the possibility of persistingly storing user data, email drafts, agent state, and other information.

## Functionality

The solution serves as coordination assistant for the Kulturraum, a non-profit cultural space ran by volunteers, where events can be hosted for free. These events have to be open to anyone, and aligned with the values of the organisation (respect, inclusion, community).

- A RAG with previous emails is available for consultation, in order to assess the suitability of a newly proposed event.
- For now, automation can only be done internally, so the outputs are drafts (emails, events, flyers, ...). Humans will still review each artifact before sending or publishing.

There are two major flows to solve: emailing (for event planning), and communications.

### Emailing

The GUI shows a list of received emails. When a new email arrives (from Hetzner), a small agent (jev?) or defined tool decides if it is related to someone who wants to host an event, or related to any other topic (typically general questions, donations, participation, ...).
Our focus is event planning. When a human opens the app, they will most likely select an email flagged as "event planning" and the email and its context will be fed to the conversation. This can start the flow:

1. The agent drafts an early response to the organiser, appreciating the proposal and asking for patience while we process the request.
2. An agent reviews the suitability of the event, based on content, target audience, and who the organiser is (values can be checked, RAG with past emails, calendar with similar events...)
3. The agent analyses if there are other questions (room availability, calendar, infrastructure, ...), and answers them accordingly based on the info in the RAG (emails, room info, etc).
4. The agent generates a draft answer, based on the outcome of 2 and 3. Should we ask questions back? Are there challenges? The draft shall also be flagged if it is "ready" or if the agent was uncertain about the output. If all the information for the event is perfectly fine, answer as described in step 7.
5. Human intervention: potentially edit draft and send email.

Eventually, answers will come back from the organiser and will be shown as any other email in the GUI. When the user decides that the agent should work on it,

6. Again, the agent reviews if the event is suitable and if all necessary information is given, and repeats steps 2,3,4 if necessary.
7. If all the information is ready and correct and calendar is agreed, confirm and send the participation documents "Terms and conditions" and "Organizer form" that they need to fill as organisers.
8. Create flyer on if necessary; add event in iCal and Wordpress if necessary

Alternatively, for an existing event there can also be modifications:

9. Request to modify text, flyer, date, etc.
10. Request to cancel a scheduled event.


### Communications

The GUI shows a small preview of the existing events in form of a simplified calender. As per user request, two event-related communications can be generated:

Newsletter: the user can provide feedback about how recent events went, incl. pictures, attendance, or remarkable facts. With that, a short newsletter can be drafted, sharing those highlights from the last N days, and then sharing the calendar with the upcoming activities in the next N days.

Newspaper: an email to the local newspaper can be drafted, with a list of upcoming events, briefly described. The newspaper will add them to the "agenda" section.