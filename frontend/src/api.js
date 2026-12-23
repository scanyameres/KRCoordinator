// All calls to the Python API (backend/app/api.py) in one place.
// Every function returns the JSON the API answers with.

async function request(path, options) {
  const response = await fetch("/api" + path, options);
  const data = await response.json();
  if (!response.ok) {
    // The API explains refused actions in "detail" (see `perform` in api.py).
    const detail = typeof data.detail === "string" ? data.detail : response.statusText;
    const error = new Error(detail);
    error.status = response.status; // 401 = not signed in (see App.jsx)
    throw error;
  }
  return data;
}

// Send data along: POST for an action, PUT to replace a stored list.
function post(path, body = {}, method = "POST") {
  return request(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export const api = {
  // Sign-in. The browser keeps the session cookie by itself and sends it with
  // every request; the page never sees it.
  session: () => request("/session"), // { name } or { name: null }
  login: (name, password) => post("/login", { name, password }), // { name }
  logout: () => post("/logout"),
  emails: () => request("/emails"),
  // The graph. Detailed (admin page): every node and edge, as Mermaid text:
  // { mermaid }. Otherwise the compact diagram, with labels in `language`
  // ("en" or "de"), as data to draw, and a sentence per node:
  // { layout: { boxes, nodes, edges, ... }, descriptions: { node: text } }.
  graph: (detailed = false, language = "en") =>
    request(detailed ? "/graph?detailed=true" : `/graph?language=${language}`),
  getCase: (id) => request(`/cases/${id}`),
  start: (id) => post(`/cases/${id}/start`),
  // answer = { action: "approve" | "edit" | "revise" | "reject", text }
  review: (id, answer) => post(`/cases/${id}/review`, answer),
  // answer = { choices: [{ action: "keep" | "edit" | "discard", fact, until }], back_to_draft }
  knowledge: (id, answer) => post(`/cases/${id}/knowledge`, answer),
  // answer = { decisions: [{ type: "approve" | "reject", message }] }, one per proposed calendar change
  calendar: (id, answer) => post(`/cases/${id}/calendar`, answer),
  reply: (id, text) => post(`/cases/${id}/reply`, { text }),
  // Does a new email continue an open case? A suggestion from the model.
  related: (id) => request(`/emails/${id}/related`),
  markRead: (id) => post(`/emails/${id}/read`), // the volunteer opened the email
  attach: (id, caseId) => post(`/emails/${id}/attach`, { case_id: caseId }),
  // The temporary facts: [{ fact, until (null = no end date), source, added, expired }]
  temporary: () => request("/knowledge/temporary"),
  saveTemporary: (facts) => post("/knowledge/temporary", facts, "PUT"),
  // The events in the calendar: [{ id, date, start, end, title, case_id }]
  calendar: () => request("/calendar"),
  // Dates held for requests still in planning (orange): [{ date, start, end, title, case_id }]
  calendarHolds: () => request("/calendar/holds"),
  saveCalendar: (events) => post("/calendar", events, "PUT"),
  // Admin page: [{ name, group, label, help, type, value, default, min, max, placeholders }]
  settings: () => request("/settings"),
  saveSettings: (values) => post("/settings", values, "PUT"), // { name: new value, ... }
  // Admin page, read-only: { status: { openrouter_key_set, models, storage, emails_in_inbox },
  //                         nodes: { node: { kind, settings, documents, tools } } }
  system: () => request("/system"),
  // Admin page, today's use of the models:
  //   { calls, input_tokens, output_tokens, cost, limit, limit_reached,
  //     breakdown: [{ source, model, calls, input_tokens, output_tokens, cost, calls_without_cost }] }
  usage: () => request("/usage"),
  // Admin page, documents: { documents: [{ name, characters, lines, changed }],
  //                          past_emails_index: { available, chunks, conversations, ... } }
  documents: () => request("/documents"),
  document: (name) => request(`/documents/${name}`), // { name, text }
  saveDocument: (name, text) => post(`/documents/${name}`, { text }, "PUT"),
  // "Report a problem" / "Share a suggestion":
  //   { kind: "problem" | "suggestion", note, page, email_id, client } -> { ok, file }
  report: (report) => post("/reports", report),
  retry: (id) => post(`/cases/${id}/retry`),
  reset: (id) => request(`/cases/${id}`, { method: "DELETE" }),
  resetAll: () => request("/cases", { method: "DELETE" }), // every case at once
};
