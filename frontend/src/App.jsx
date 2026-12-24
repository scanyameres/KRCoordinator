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
// Before signing in, the LockedPage is shown instead: the same layout with
// everything blurred except the diagram, and the intro film next to the
// sign-in form in the middle.
//
// "Report" and "Suggestion" in the header (both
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
import LockedPage from "./components/LockedPage.jsx";
import AdminPage from "./components/AdminPage.jsx";
import ReportProblem from "./components/ReportProblem.jsx";
import { BookIcon, EnvelopeIcon, GearIcon } from "./components/Icons.jsx";
// The Kulturraum logo. Importing a picture gives its address (a text), which
// goes into <img src=...>; Vite puts the file into the built site.
// The source file is frontend/design/kr_logo_bckg.png; this is a copy.
import logo from "./assets/kr_logo_bckg.png";

const REFRESH_MS = 600; // how often the page asks the API for fresh data
const SESSION_RETRY_MS = 2000; // how often to ask again while the API is starting

export default function App() {
  const [language, setLanguage] = useState("en");
  // Who is signed in: a name, null (nobody), or undefined (not known yet: the
  // API has not answered). Without a name only the LockedPage is shown.
  const [user, setUser] = useState(undefined);
  const [emails, setEmails] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [caseData, setCaseData] = useState(null); // the selected case, from the API
  // The graph: { layout: what to draw (boxes, nodes, arrows), descriptions: {node: what it does} }
  const [diagram, setDiagram] = useState({ layout: null, descriptions: {} });
  const [temporary, setTemporary] = useState([]); // facts with an end date
  const [apiReachable, setApiReachable] = useState(true);
  const [actionError, setActionError] = useState("");
  const [busy, setBusy] = useState(false); // true while a button's request is on its way
  const [diagramSize, setDiagramSize] = useState("small"); // "small" or "closed"
  const [view, setView] = useState("cases"); // "cases" (the main page) or "admin"

  // t("key") returns a text in the chosen language.
  const t = (key) => STRINGS[language][key] ?? key;

  // When the page opens: ask the API who is signed in (the browser may still
  // have a valid session cookie). Asked again until the API answers.
  useEffect(() => {
    if (user !== undefined) return;
    async function check() {
      try {
        const { name } = await api.session();
        setApiReachable(true);
        setUser(name);
      } catch {
        setApiReachable(false);
      }
    }
    check();
    const timer = setInterval(check, SESSION_RETRY_MS);
    return () => clearInterval(timer);
  }, [user]);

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
    if (!user) return; // nothing to show before signing in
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
      } catch (error) {
        if (cancelled) return;
        if (error.status === 401) lock(); // the session has ended
        else setApiReachable(false);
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

  // Send name and password to the API. A refusal is thrown on, and shown by
  // the LockedPage.
  async function signIn(name, password) {
    const answer = await api.login(name, password);
    setApiReachable(true);
    setUser(answer.name);
  }

  // Back to the locked page, and forget everything that was loaded.
  function lock() {
    setUser(null);
    setEmails([]);
    setTemporary([]);
    setSelectedId(null);
    setCaseData(null);
    setActionError("");
    setView("cases");
  }

  // Lock only once the API has really ended the session: otherwise a reload
  // would open the app again.
  async function signOut() {
    try {
      await api.logout();
      lock();
    } catch {
      setApiReachable(false);
    }
  }

  const selectedEmail = emails.find((email) => email.id === selectedId);

  // Nobody signed in: the locked page instead of the app. None of the parts
  // below exist in the page then, so there is nothing to find behind the blur.
  if (!user) {
    return (
      <LockedPage diagram={diagram} checking={user === undefined} apiReachable={apiReachable} onSignIn={signIn} t={t} />
    );
  }

  // The EN / DE buttons in the header.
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

  return (
    <div className="page">
      <header className="header">
        {/* One line: the logo and the title. */}
        <div className="header-title">
          <img className="logo" src={logo} alt="Kulturraum" />
          <h1>{t("appTitle")}</h1>
        </div>
        <div className="header-right">
          {/* The help (user guide, one-page overviews, films) opens in a new
              tab. The pages are plain files in docs/user/, served by the API. */}
          <button className="link icon-button" onClick={() => window.open("/api/help/", "_blank")}>
            <BookIcon />
            {t("helpPages")}
          </button>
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
          <button className="link icon-button" onClick={() => setView(view === "admin" ? "cases" : "admin")}>
            {view === "admin" ? <EnvelopeIcon /> : <GearIcon />}
            {t(view === "admin" ? "backToCases" : "admin")}
          </button>
          <span className="muted">
            {t("signedInAs")} <strong>{user}</strong>
          </span>
          <button className="link" onClick={signOut}>
            {t("signOut")}
          </button>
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
          {/* The diagram (small or closed) sets its own height; the case gets the rest. */}
          <SplitColumn initialShare={0.35} fixedTop t={t}>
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
          <CaseInfo caseData={caseData} onAnswer={actions.review} busy={busy} t={t} />
        </ResizableSide>
      </main>
    </div>
  );
}
