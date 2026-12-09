// All calls to the Python API (backend/app/api.py) in one place.
// Every function returns the JSON the API answers with.

async function request(path, options) {
  const response = await fetch("/api" + path, options);
  const data = await response.json();
  if (!response.ok) {
    // The API explains refused actions in "detail" (see `perform` in api.py).
    const detail = typeof data.detail === "string" ? data.detail : response.statusText;
    throw new Error(detail);
  }
  return data;
}

function post(path, body = {}) {
  return request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export const api = {
  emails: () => request("/emails"),
  graph: () => request("/graph"),
  getCase: (id) => request(`/cases/${id}`),
  start: (id) => post(`/cases/${id}/start`),
  // answer = { action: "approve" | "edit" | "revise" | "reject", text }
  review: (id, answer) => post(`/cases/${id}/review`, answer),
  // answer = { choices: [{ action: "keep" | "update" | "discard", fact, until }], back_to_draft }
  knowledge: (id, answer) => post(`/cases/${id}/knowledge`, answer),
  reply: (id, text) => post(`/cases/${id}/reply`, { text }),
  // Does a new email continue an open case? A suggestion from the model.
  related: (id) => request(`/emails/${id}/related`),
  attach: (id, caseId) => post(`/emails/${id}/attach`, { case_id: caseId }),
  temporary: () => request("/knowledge/temporary"),
  // The events in the calendar: [{ date, start, end, title }]
  calendar: () => request("/calendar"),
  retry: (id) => post(`/cases/${id}/retry`),
  reset: (id) => request(`/cases/${id}`, { method: "DELETE" }),
};
