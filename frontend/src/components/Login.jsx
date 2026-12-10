// The sign-in page, shown before the rest of the app.
//
// DEMO ONLY: nothing is checked. Any name and any password are accepted, and
// the name is only remembered in this browser (see `signIn` in App.jsx).
// A real sign-in needs the API to check the password and to refuse requests
// from people who are not signed in; that comes with the planned roles
// (drafter, sender, admin) once the app runs on a server.

import { useState } from "react";

// `logo` is the address of the Kulturraum logo (imported in App.jsx).
export default function Login({ onSignIn, languageSwitch, logo, t }) {
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");

  function submit(event) {
    event.preventDefault(); // a form would otherwise reload the page
    onSignIn(name.trim());
  }

  return (
    <div className="login-page">
      <form className="login-box" onSubmit={submit}>
        <div className="login-head">
          <div className="header-title">
            <img className="logo" src={logo} alt="Kulturraum" />
            <h1>{t("appTitle")}</h1>
          </div>
          {languageSwitch}
        </div>
        <label>
          {t("loginName")}
          <input type="text" autoFocus value={name} onChange={(event) => setName(event.target.value)} />
        </label>
        <label>
          {t("loginPassword")}
          <input type="password" value={password} onChange={(event) => setPassword(event.target.value)} />
        </label>
        <button className="primary" type="submit" disabled={!name.trim()}>
          {t("loginButton")}
        </button>
        <p className="muted">{t("loginDemoNote")}</p>
      </form>
    </div>
  );
}
