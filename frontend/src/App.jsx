// The whole page. It keeps the data (emails, the selected case), asks the API
// for fresh data about twice a second, and hands the data to the components
// that draw the parts of the page:
//
//   +-----------------------------------------------------------------+
//   | header (logo, title, demo note)                                 |
//   +------------+-+-+-------------------------+-+--------------------+
//   | EmailList  |║| | GraphDiagram: the steps,|║| CaseInfo           |
//   | (choose)   |║| | the running one lit up  |║| (event details,    |
//   |------------|║| |=========================|║|  checks, steps)    |
//   | Temporary- |║| | CasePanel (conversation,|║|                    |
//   | Info       |║| | draft, buttons)         |║|                    |
//   +------------+-+-+-------------------------+-+--------------------+
//
// Layout (components/Layout.jsx): the bar marked ===== can be dragged up
// and down (SplitColumn); the line marked ----- cannot: TemporaryInfo is as
// high as its content (at most a quarter of the column) and the emails get
// the rest; the bar marked ║ can be dragged left and right to
// make the emails column or the case information wider or narrower
// (ResizableSide). Neither can be hidden; at their narrowest they still
// show their content.
//
// "Report a problem" and "Share a suggestion" in the header (both
// components/ReportProblem.jsx, with kind="suggestion" for the second) save a
// snapshot of the selected case and of the app for the developers.
//
// The "Admin" button in the header switches to the admin page
// (components/AdminPage.jsx: the whole graph, the settings, and what the AI
// models cost today) and back. The email columns are only hidden meanwhile,
// so nothing typed there is lost.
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
import { ResizableSide, SplitColumn } from "./components/Layout.jsx";
import Login from "./components/Login.jsx";
import AdminPage from "./components/AdminPage.jsx";
import ReportProblem from "./components/ReportProblem.jsx";
// The Kulturraum logo. Importing a picture gives its address (a text), which
// goes into <img src=...>; Vite puts the file into the built site.
// The source file is frontend/design/kr_logo_bckg.png; this is a copy.
import logo from "./assets/kr_logo_bckg.png";

const REFRESH_MS = 600; // how often the page asks the API for fresh data
const USER_KEY = "krc_user"; // where the browser remembers who signed in
// The demo sign-in is hidden for now: set to true to show the sign-in page
// and the "Signed in as" part of the header again.
const LOGIN_ENABLED = false;

export default function App() {
  const [language, setLanguage] = useState("en");
  // Who is signed in (a name), or null. Demo only: see components/Login.jsx.
  // localStorage keeps it across page reloads, like a very small cookie.
  const [user, setUser] = useState(() => localStorage.getItem(USER_KEY));
  const [emails, setEmails] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [caseData, setCaseData] = useState(null); // the selected case, from the API
  // The graph: { layout: what to draw (boxes, nodes, arrows), descriptions: {node: what it does} }
  const [diagram, setDiagram] = useState({ layout: null, descriptions: {} });
  const [temporary, setTemporary] = useState([]); // facts with an end date
  const [apiReachable, setApiReachable] = useState(true);
  const [actionError, setActionError] = useState("");
  const [busy, setBusy] = useState(false); // true while a button's request is on its way
  const [diagramSize, setDiagramSize] = useState("full"); // "full", "small" or "closed"
  const [view, setView] = useState("cases"); // "cases" (the main page) or "admin"

  // t("key") returns a text in the chosen language.
  const t = (key) => STRINGS[language][key] ?? key;

  // Fetch the diagram once the API answers, and again in the other language
  // when the language is switched (its labels are in the chosen language).
  useEffect(() => {
    if (apiReachable) {
      api.graph(false, language).then(setDiagram).catch(() => setApiReachable(false));
    }
  }, [apiReachable, language]);

  // Now and every REFRESH_MS: fetch the email list and the selected case.
  // This runs again from the start whenever another email is selected.
  useEffect(() => {
    if (LOGIN_ENABLED && !user) return; // nothing to show before signing in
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
  }, [selectedId, user]);

  function select(id) {
    setSelectedId(id);
    // Opening an unread email marks it as read: shown at once, then stored
    // (and passed on to the webmail) by the API.
    if (emails.find((email) => email.id === id)?.read === false) {
      setEmails((list) => list.map((email) => (email.id === id ? { ...email, read: true } : email)));
      api.markRead(id).catch(() => {}); // not worth an error message
    }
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
    calendar: (answer) => act(() => api.calendar(selectedId, answer)),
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

  function signIn(name) {
    localStorage.setItem(USER_KEY, name);
    setUser(name);
  }

  function signOut() {
    localStorage.removeItem(USER_KEY);
    setUser(null);
    setSelectedId(null);
    setCaseData(null);
  }

  const selectedEmail = emails.find((email) => email.id === selectedId);

  // The EN / DE buttons, used in the header and on the sign-in page.
  const languageSwitch = (
    <div className="language">
      {["en", "de"].map((code) => (
        <button
          key={code}
          type="button"
          className={code === language ? "chip chip-active" : "chip"}
          onClick={() => setLanguage(code)}
        >
          {code.toUpperCase()}
        </button>
      ))}
    </div>
  );

  if (LOGIN_ENABLED && !user) {
    return <Login onSignIn={signIn} languageSwitch={languageSwitch} logo={logo} t={t} />;
  }

  return (
    <div className="page">
      <header className="header">
        {/* One line: the logo, the title and, smaller, the demo note. */}
        <div className="header-title">
          <img className="logo" src={logo} alt="Kulturraum" />
          <h1>{t("appTitle")}</h1>
          <span className="muted demo-note">{t("demoNote")}</span>
        </div>
        <div className="header-right">
          <ReportProblem
            page={view}
            emailId={selectedId}
            context={{ language, action_error: actionError, api_reachable: apiReachable, case_status: caseData?.status }}
            t={t}
          />
          <ReportProblem
            kind="suggestion"
            page={view}
            emailId={selectedId}
            context={{ language, action_error: actionError, api_reachable: apiReachable, case_status: caseData?.status }}
            t={t}
          />
          <button className="link" onClick={() => setView(view === "admin" ? "cases" : "admin")}>
            {t(view === "admin" ? "backToCases" : "admin")}
          </button>
          {LOGIN_ENABLED && (
            <>
              <span className="muted">
                {t("signedInAs")} <strong>{user}</strong>
              </span>
              <button className="link" onClick={signOut}>
                {t("signOut")}
              </button>
            </>
          )}
          {languageSwitch}
        </div>
      </header>

      {!apiReachable && (
        <div className="banner banner-error">
          {t("apiDown")} <code>uv run uvicorn app.api:app --reload</code>
        </div>
      )}

      {/* A hidden column is only made invisible (`hidden`), not removed, so
          an edit in progress (e.g. temporary information) is kept. */}
      {view === "admin" && <AdminPage caseData={caseData} language={language} t={t} />}

      <main className="columns" hidden={view !== "cases"}>
        {/* The emails column: a fifth of the page at first, the bar at its
            right edge changes that. */}
        <ResizableSide className="left" initialShare={0.2} t={t}>
          <div className="left-stack">
            <EmailList
              emails={emails}
              selectedId={selectedId}
              onSelect={select}
              onResetAll={resetAll}
              busy={busy}
              language={language}
              t={t}
            />
            <TemporaryInfo entries={temporary} onSave={saveTemporary} t={t} />
          </div>
        </ResizableSide>
        <div className="centre">
          {/* A small or closed diagram sets its own height; the case gets the rest. */}
          <SplitColumn initialShare={0.35} fixedTop={diagramSize !== "full"} t={t}>
            <GraphDiagram
              layout={diagram.layout}
              descriptions={diagram.descriptions}
              caseData={caseData}
              size={diagramSize}
              onSize={setDiagramSize}
              t={t}
            />
            <CasePanel
              email={selectedEmail}
              caseData={caseData}
              actions={actions}
              busy={busy}
              actionError={actionError}
              t={t}
            />
          </SplitColumn>
        </div>
        {/* The case information: a quarter of the page at first, the bar at
            its left edge changes that, the same way as for the emails. */}
        <ResizableSide className="right" side="right" initialShare={0.25} t={t}>
          <CaseInfo caseData={caseData} t={t} />
        </ResizableSide>
      </main>
    </div>
  );
}
