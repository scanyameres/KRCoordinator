// The admin page, opened with the "Admin" button in the header. Two columns:
//
//   +-------------------------------+-------------------------+
//   | GraphDiagram, detailed: every | Status (read-only)      |
//   | node and edge of the graph,   | The clicked node        |
//   | coloured for the selected     | Settings: models,       |
//   | case. Click a node to see     | limits, thresholds and  |
//   | what it uses.                 | prompts; Save / Discard |
//   +-------------------------------+-------------------------+
//
// The settings come from the API (backend/app/settings.py), each with its
// label, explanation, current value and default. Each setting is one line;
// its explanation is behind a (?) button, and a prompt opens with "Expand". While editing, the changes
// are kept in `edits` ({name: new value}); nothing is stored until "Save".
// The API checks every value; if one is wrong, nothing is stored and the
// reason is shown.
//
// The status and what each node uses come from GET /api/system
// (backend/app/admin.py) and cannot be changed here. When a node is clicked,
// only the settings of that node are listed, in the order the node uses them.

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
  const [system, setSystem] = useState(null); // { status, nodes } from the API
  const [node, setNode] = useState(null); // the clicked node, or null: all settings

  // Load the diagram, the settings and the status once, when the page opens.
  useEffect(() => {
    api.graph(true).then((data) => setDiagram(data.mermaid)).catch((e) => setError(e.message));
    api.settings().then(setSettings).catch((e) => setError(e.message));
    api.system().then(setSystem).catch((e) => setError(e.message));
  }, []);

  function change(name, value) {
    setEdits({ ...edits, [name]: value });
    setSaved(false);
  }

  async function save() {
    try {
      await api.saveSettings(edits);
      setSettings(await api.settings());
      setSystem(await api.system()); // the models in the status may have changed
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
  const nodeInfo = node && system?.nodes[node]; // undefined for start, end and tools

  const field = (setting) => (
    <SettingField
      key={setting.name}
      setting={setting}
      value={shown(setting)}
      onChange={(value) => change(setting.name, value)}
      t={t}
    />
  );

  return (
    <div className="admin">
      <div className="admin-diagram">
        <GraphDiagram
          source={diagram}
          caseData={caseData}
          title={t("diagramDetailed")}
          onNodeClick={setNode}
          t={t}
        />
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

        {system && <SystemStatus status={system.status} t={t} />}

        {!node && <p className="node-card muted">{t("nodeHint")}</p>}
        {node && (
          <div className="node-card">
            <div className="setting-head">
              <strong>
                {t("nodeTitle")}: <code>{node}</code>
              </strong>
              <button className="link" onClick={() => setNode(null)}>
                {t("showAllSettings")}
              </button>
            </div>
            {nodeInfo ? (
              <>
                <div className="muted">{t(`nodeKind_${nodeInfo.kind}`)}</div>
                {nodeInfo.documents && (
                  <div>
                    {t("nodeDocuments")} {nodeInfo.documents.join(", ")}
                  </div>
                )}
                {nodeInfo.tools && (
                  <div>
                    {t("nodeTools")} {nodeInfo.tools.join(", ")}
                  </div>
                )}
                {nodeInfo.settings.length === 0 && <div className="muted">{t("nodeNone")}</div>}
              </>
            ) : (
              <div className="muted">{t("nodeUnknown")}</div>
            )}
          </div>
        )}

        {nodeInfo
          ? // Only the settings of the clicked node, in the order it uses them.
            nodeInfo.settings
              .map((name) => settings.find((setting) => setting.name === name))
              .filter(Boolean)
              .map(field)
          : // No node clicked: every setting, by group.
            !node &&
            GROUPS.map((group) => (
              <div key={group}>
                <h3>{t(`settingsGroup_${group}`)}</h3>
                {settings.filter((setting) => setting.group === group).map(field)}
              </div>
            ))}
      </section>
    </div>
  );
}

// The read-only status: is the key set, which models, where the data is.
// Folded by default, so the settings stay at the top.
function SystemStatus({ status, t }) {
  return (
    <details className="node-card">
      <summary>
        <strong>{t("statusTitle")}</strong>
        {!status.openrouter_key_set && <span className="flag flag-missing">{t("statusKey")}</span>}
      </summary>
      <table className="status-table">
        <tbody>
          <tr>
            <td>{t("statusKey")}</td>
            <td>{t(status.openrouter_key_set ? "statusKeySet" : "statusKeyMissing")}</td>
          </tr>
          <tr>
            <td>{t("statusModels")}</td>
            <td>
              triage: <code>{status.models.triage}</code>
              <br />
              agent: <code>{status.models.agent}</code>
              <br />
              embedding: <code>{status.models.embedding}</code>
            </td>
          </tr>
          <tr>
            <td>{t("statusInbox")}</td>
            <td>{status.emails_in_inbox}</td>
          </tr>
        </tbody>
      </table>
      <h4>{t("statusStorage")}</h4>
      <table className="status-table">
        <tbody>
          {status.storage.map((row) => (
            <tr key={row.path}>
              <td>{row.label}</td>
              <td>
                <code>{row.path}</code>
                <div className="muted">{row.exists ? row.amount : "—"}</div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}

// One setting, kept short:
//   - a number or a short text is one line: label, (?), the input field;
//   - a prompt is one line too, until "Expand" opens its text field.
// The explanation is hidden behind the (?) button: a click shows it below the
// line, a second click hides it. "Reset" appears when the value differs from
// the default.
function SettingField({ setting, value, onChange, t }) {
  const [help, setHelp] = useState(false); // is the explanation shown?
  const [open, setOpen] = useState(false); // is the prompt's text field shown?
  const isDefault = String(value) === String(setting.default);
  const isPrompt = setting.type === "prompt";

  let input;
  if (isPrompt) {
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
        <span className="setting-label">{setting.label}</span>
        <button
          className={help ? "help help-open" : "help"}
          title={setting.help}
          aria-label={t("settingHelp")}
          onClick={() => setHelp(!help)}
        >
          ?
        </button>
        {!isDefault && (
          <button className="link" title={t("settingChanged")} onClick={() => onChange(setting.default)}>
            {t("resetDefault")}
          </button>
        )}
        {isPrompt ? (
          <button className="link setting-input" onClick={() => setOpen(!open)}>
            {t(open ? "collapse" : "expand")}
          </button>
        ) : (
          <span className="setting-input">{input}</span>
        )}
      </div>
      {help && (
        <div className="muted">
          {setting.help}
          {isPrompt && setting.placeholders.length > 0 && (
            <>
              {" "}
              {t("placeholdersHint")} {setting.placeholders.map((name) => `{${name}}`).join(", ")}
            </>
          )}
        </div>
      )}
      {isPrompt && open && input}
    </div>
  );
}
