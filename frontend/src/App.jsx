// The whole page. It keeps the data (emails, the selected case), asks the API
// for fresh data about twice a second, and hands the data to the components
// that draw the parts of the page:
//
//   +---------------------------------------------------------------+
//   | header                                                        |
//   +------------+---------------------------+----------------------+
//   | EmailList  | GraphDiagram: the steps,  | CaseInfo             |
//   | (choose)   | the running one lit up    | (event details,      |
//   |            +---------------------------+  checks, steps)      |
//   | Temporary- | CasePanel (conversation,  |                      |
//   | Info       | draft, buttons)           |                      |
//   +------------+---------------------------+----------------------+
//
// For readers coming from Streamlit: `useState` is like st.session_state.
// When a value set with useState changes, React redraws what depends on it.

import { useEffect, useState } from "react";
import { api } from "./api.js";
import { STRINGS } from "./strings.js";
import EmailList from "./components/EmailList.jsx";
import GraphDiagram from "./components/GraphDiagram.jsx";
import CasePanel from "./components/CasePanel.jsx";
import CaseInfo from "./components/CaseInfo.jsx";
import TemporaryInfo from "./components/TemporaryInfo.jsx";

const REFRESH_MS = 600; // how often the page asks the API for fresh data

export default function App() {
  const [language, setLanguage] = useState("en");
  const [emails, setEmails] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [caseData, setCaseData] = useState(null); // the selected case, from the API
  const [diagram, setDiagram] = useState(""); // the graph as Mermaid text
  const [temporary, setTemporary] = useState([]); // facts with an end date
  const [apiReachable, setApiReachable] = useState(true);
  const [actionError, setActionError] = useState("");
  const [busy, setBusy] = useState(false); // true while a button's request is on its way

  // t("key") returns a text in the chosen language.
  const t = (key) => STRINGS[language][key] ?? key;

  // Fetch the diagram once the API answers. It never changes afterwards.
  useEffect(() => {
    if (apiReachable && !diagram) {
      api.graph().then((data) => setDiagram(data.mermaid)).catch(() => setApiReachable(false));
    }
  }, [apiReachable, diagram]);

  // Now and every REFRESH_MS: fetch the email list and the selected case.
  // This runs again from the start whenever another email is selected.
  useEffect(() => {
    let cancelled = false; // set when this effect is replaced; late answers are then ignored

    async function refresh() {
      try {
        const list = await api.emails();
        const current = selectedId ? await api.getCase(selectedId) : null;
        const facts = await api.temporary();
        if (cancelled) return;
        setEmails(list);
        setTemporary(facts);
        setCaseData(current);
        setApiReachable(true);
      } catch {
        if (!cancelled) setApiReachable(false);
      }
    }

    refresh();
    const timer = setInterval(refresh, REFRESH_MS);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [selectedId]);

  function select(id) {
    setSelectedId(id);
    setCaseData(null); // do not show the previous case while the new one loads
    setActionError("");
  }

  // Used by every button: send the request, show a refusal, refresh at once.
  async function act(request) {
    setBusy(true);
    setActionError("");
    try {
      await request();
      setCaseData(await api.getCase(selectedId));
    } catch (error) {
      setActionError(error.message);
    } finally {
      setBusy(false);
    }
  }

  const actions = {
    start: () => act(() => api.start(selectedId)),
    review: (answer) => act(() => api.review(selectedId, answer)),
    knowledge: (answer) => act(() => api.knowledge(selectedId, answer)),
    attach: (caseId) => act(() => api.attach(selectedId, caseId)),
    reply: (text) => act(() => api.reply(selectedId, text)),
    retry: () => act(() => api.retry(selectedId)),
    reset: () => act(() => api.reset(selectedId)),
  };

  // "Start over" next to "Emails": forget every case after the volunteer
  // confirmed it. Not part of `act`, because no email needs to be selected.
  async function resetAll() {
    if (!window.confirm(t("startOverAllConfirm"))) return;
    setBusy(true);
    setActionError("");
    try {
      await api.resetAll();
      setEmails(await api.emails());
      if (selectedId) setCaseData(await api.getCase(selectedId));
    } catch (error) {
      setActionError(error.message);
    } finally {
      setBusy(false);
    }
  }

  // Store the edited list of temporary facts, then show what was stored.
  // A refusal is thrown on, and shown by TemporaryInfo.
  async function saveTemporary(list) {
    await api.saveTemporary(list);
    setTemporary(await api.temporary());
  }

  const selectedEmail = emails.find((email) => email.id === selectedId);

  return (
    <div className="page">
      <header className="header">
        <div>
          <h1>{t("appTitle")}</h1>
          <span className="muted">{t("demoNote")}</span>
        </div>
        <div className="language">
          {["en", "de"].map((code) => (
            <button
              key={code}
              className={code === language ? "chip chip-active" : "chip"}
              onClick={() => setLanguage(code)}
            >
              {code.toUpperCase()}
            </button>
          ))}
        </div>
      </header>

      {!apiReachable && (
        <div className="banner banner-error">
          {t("apiDown")} <code>uv run uvicorn app.api:app --reload</code>
        </div>
      )}

      <main className="columns">
        <div className="left">
          <EmailList
            emails={emails}
            selectedId={selectedId}
            onSelect={select}
            onResetAll={resetAll}
            busy={busy}
            t={t}
          />
          <TemporaryInfo entries={temporary} onSave={saveTemporary} t={t} />
        </div>
        <div className="centre">
          <GraphDiagram source={diagram} caseData={caseData} t={t} />
          <CasePanel
            email={selectedEmail}
            caseData={caseData}
            actions={actions}
            busy={busy}
            actionError={actionError}
            t={t}
          />
        </div>
        <CaseInfo caseData={caseData} t={t} />
      </main>
    </div>
  );
}
