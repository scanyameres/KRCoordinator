// The page before signing in. It has the same layout as the real page, but
// only two parts are real:
//
//   - the diagram of the assistant's steps (it never shows an email), without
//     its buttons;
//   - the sign-in form, where the conversation will be.
//
// Everything else is blurred grey bars (`FakeText`). They are not the real
// panels with a blur on top: that could be switched off in the browser's
// developer tools. The real panels do not exist until someone signs in, and
// the API refuses to send emails before that (backend/app/auth.py).

import { useState } from "react";
import GraphDiagram from "./GraphDiagram.jsx";

// The lengths of the bars, so they look like lines of text.
const LINE_WIDTHS = ["45%", "90%", "70%", "85%", "55%", "95%", "65%", "80%", "50%", "75%"];

function FakeText({ lines }) {
  return Array.from({ length: lines }, (_, index) => (
    <div key={index} className="fake-line" style={{ width: LINE_WIDTHS[index % LINE_WIDTHS.length] }} />
  ));
}

// `checking`: the API has not said yet whether someone is signed in; the form
// waits, so it does not flash up on every reload.
export default function LockedPage({ diagram, checking, apiReachable, onSignIn, t }) {
  return (
    <div className="page">
      <header className="header" aria-hidden="true">
        <div className="header-title blurred">
          <div className="logo fake-line" />
          <div className="fake-line" />
          <div className="fake-line" />
        </div>
        <div className="header-right blurred">
          <div className="fake-line" />
          <div className="fake-line" />
        </div>
      </header>

      <main className="columns">
        <div className="left" aria-hidden="true">
          <section className="panel blurred" style={{ flex: 1 }}>
            <FakeText lines={20} />
          </section>
        </div>
        <div className="locked-gap" />

        <div className="centre">
          <div className="split">
            {/* The same shares of the height as in App.jsx */}
            <div className="split-part" style={{ flexGrow: 0.35 }}>
              <GraphDiagram layout={diagram.layout} descriptions={diagram.descriptions} locked t={t} />
            </div>
            <div className="split-gap" />
            <div className="split-part" style={{ flexGrow: 0.65 }}>
              <section className="panel login-panel">
                {(!checking || !apiReachable) && (
                  <LoginForm apiReachable={apiReachable} onSignIn={onSignIn} t={t} />
                )}
              </section>
            </div>
          </div>
        </div>

        <div className="locked-gap" />
        <div className="right" aria-hidden="true">
          <section className="panel blurred">
            <FakeText lines={20} />
          </section>
        </div>
      </main>
    </div>
  );
}

function LoginForm({ apiReachable, onSignIn, t }) {
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState(null); // null, "wrong" or "apiDown"

  async function submit(event) {
    event.preventDefault(); // a form would otherwise reload the page
    setSending(true);
    setError(null);
    try {
      await onSignIn(name, password); // on success this page disappears
    } catch (problem) {
      setError(problem.status === 401 ? "wrong" : "apiDown");
      setPassword("");
      setSending(false);
    }
  }

  return (
    <form className="login-box" onSubmit={submit}>
      <h2>{t("loginButton")}</h2>
      <label>
        {t("loginName")}
        <input
          type="text"
          autoFocus
          autoComplete="username"
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
      </label>
      <label>
        {t("loginPassword")}
        <input
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
      </label>
      {error === "wrong" && <div className="banner banner-error">{t("loginWrong")}</div>}
      {(error === "apiDown" || !apiReachable) && (
        <div className="banner banner-error">
          {t("apiDown")} <code>uv run uvicorn app.api:app --reload</code>
        </div>
      )}
      <button className="primary" type="submit" disabled={sending || !name.trim() || !password}>
        {t("loginButton")}
      </button>
    </form>
  );
}
