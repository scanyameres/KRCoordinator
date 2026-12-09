// The admin page, opened with the "Admin" button in the header. Two columns:
//
//   +-------------------------------+-------------------------+
//   | GraphDiagram, detailed: every | Settings: models,       |
//   | node and edge of the graph,   | limits, thresholds and  |
//   | coloured for the selected     | prompts; Save / Discard |
//   | case                          |                         |
//   +-------------------------------+-------------------------+
//
// The settings come from the API (backend/app/settings.py), each with its
// label, explanation, current value and default. While editing, the changes
// are kept in `edits` ({name: new value}); nothing is stored until "Save".
// The API checks every value; if one is wrong, nothing is stored and the
// reason is shown.

import { useEffect, useState } from "react";
import { api } from "../api.js";
import GraphDiagram from "./GraphDiagram.jsx";

const GROUPS = ["models", "limits", "thresholds", "prompts"]; // in this order on the page

export default function AdminPage({ caseData, t }) {
  const [diagram, setDiagram] = useState(""); // the detailed graph as Mermaid text
  const [settings, setSettings] = useState([]); // as stored, from the API
  const [edits, setEdits] = useState({}); // unsaved changes: {name: value}
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false); // shows "Saved." after a save

  // Load the diagram and the settings once, when the page opens.
  useEffect(() => {
    api.graph(true).then((data) => setDiagram(data.mermaid)).catch((e) => setError(e.message));
    api.settings().then(setSettings).catch((e) => setError(e.message));
  }, []);

  function change(name, value) {
    setEdits({ ...edits, [name]: value });
    setSaved(false);
  }

  async function save() {
    try {
      await api.saveSettings(edits);
      setSettings(await api.settings());
      setEdits({});
      setError("");
      setSaved(true);
    } catch (problem) {
      setError(problem.message);
    }
  }

  // A field shows the unsaved change if there is one, otherwise the stored value.
  const shown = (setting) => (setting.name in edits ? edits[setting.name] : setting.value);
  const unsaved = Object.keys(edits).length > 0;

  return (
    <div className="admin">
      <div className="admin-diagram">
        <GraphDiagram source={diagram} caseData={caseData} title={t("diagramDetailed")} t={t} />
      </div>

      <section className="panel admin-settings">
        <div className="panel-head">
          <h2>{t("settingsTitle")}</h2>
          <div className="row">
            <button className="primary" disabled={!unsaved} onClick={save}>
              {t("save")}
            </button>
            <button disabled={!unsaved} onClick={() => { setEdits({}); setError(""); }}>
              {t("discardChanges")}
            </button>
          </div>
        </div>
        {error && <p className="banner banner-error">{error}</p>}
        {saved && !unsaved && <p className="muted">{t("settingsSaved")}</p>}
        <p className="muted">{t("settingsNote")}</p>

        {GROUPS.map((group) => (
          <div key={group}>
            <h3>{t(`settingsGroup_${group}`)}</h3>
            {settings
              .filter((setting) => setting.group === group)
              .map((setting) => (
                <SettingField
                  key={setting.name}
                  setting={setting}
                  value={shown(setting)}
                  onChange={(value) => change(setting.name, value)}
                  t={t}
                />
              ))}
          </div>
        ))}
      </section>
    </div>
  );
}

// One setting: label, explanation, the input field, and "Reset to default"
// when the value differs from the default.
function SettingField({ setting, value, onChange, t }) {
  const isDefault = String(value) === String(setting.default);

  let input;
  if (setting.type === "prompt") {
    input = <textarea rows={8} value={value} onChange={(event) => onChange(event.target.value)} />;
  } else if (setting.type === "text") {
    input = <input type="text" value={value} onChange={(event) => onChange(event.target.value)} />;
  } else {
    // "integer" or "number"; the API checks the range again.
    input = (
      <input
        type="number"
        min={setting.min}
        max={setting.max}
        step={setting.type === "integer" ? 1 : 0.05}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
    );
  }

  return (
    <div className="setting">
      <div className="setting-head">
        <strong>{setting.label}</strong>
        {!isDefault && (
          <>
            <span className="flag flag-uncertain">{t("settingChanged")}</span>
            <button className="link" onClick={() => onChange(setting.default)}>
              {t("resetDefault")}
            </button>
          </>
        )}
      </div>
      <div className="muted">{setting.help}</div>
      {input}
      {setting.type === "prompt" && setting.placeholders.length > 0 && (
        <div className="muted">
          {t("placeholdersHint")} {setting.placeholders.map((name) => `{${name}}`).join(", ")}
        </div>
      )}
    </div>
  );
}
