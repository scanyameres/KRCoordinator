// The admin page, opened with the "Admin" button in the header. Two columns.
// The right one has two parts, chosen with the buttons at its top:
// "Settings" (below) and "Documents" (components/DocumentsSection.jsx: the
// Kulturraum documents, editable after two warnings, and the search index of
// past emails, read-only).
//
//   +-------------------------------+-------------------------+
//   | GraphDiagram, detailed: every | Status (read-only)      |
//   | node and edge of the graph,   | Costs: today, last 7    |
//   |                               | days, total (read-only) |
//   | coloured for the selected     | The clicked node        |
//   | case. Click a node to see     | Settings: models,       |
//   | what it uses.                 | limits, thresholds and  |
//   |                               | prompts; Save / Discard |
//   +-------------------------------+-+-----------------------+
//                                   ║ drag this bar to make the settings
//                                     wider or narrower (ResizableSide)
//
// The settings come from the API (backend/app/settings.py), each with its
// label, explanation, current value and default. Each setting is one line;
// its explanation is behind a (?) button, and a prompt opens with "Expand".
// The four groups (models, limits, thresholds, prompts) can be folded; the
// prompts start folded, because they are many. While editing, the changes
// are kept in `edits` ({name: new value}); nothing is stored until "Save".
// A group with a change that is not saved yet shows a mark next to its
// title, so the change is noticed even when the group is folded. The API
// checks every value; if one is wrong, nothing is stored and the reason is
// shown.
//
// The status and what each node uses come from GET /api/system
// (backend/app/admin.py) and cannot be changed here. When a node is clicked,
// only the settings of that node are listed, in the order the node uses them.
//
// Three costs boxes (components/Costs.jsx) show what the AI models cost
// today, in the last 7 days and in total, and which step caused it, from
// GET /api/usage (backend/app/usage.py). Only today's box shows the daily
// limit. It is the only place of the interface that shows costs.

import { useEffect, useState } from "react";
import { api } from "../api.js";
import Costs from "./Costs.jsx";
import DocumentsSection from "./DocumentsSection.jsx";
import GraphDiagram from "./GraphDiagram.jsx";
import { ResizableSide } from "./Layout.jsx";

const GROUPS = ["models", "limits", "thresholds", "prompts"]; // in this order on the page
// Which groups are unfolded when the page opens: all but the long prompts.
const OPEN_AT_FIRST = { models: true, limits: true, thresholds: true, prompts: false };
const TIP_WIDTH = 320; // the widest the explanation shown on hover may be, in pixels

const USAGE_REFRESH_MS = 5000; // how often the costs boxes ask the API for fresh numbers

export default function AdminPage({ caseData, language, t }) {
  const [diagram, setDiagram] = useState(""); // the detailed graph as Mermaid text
  const [settings, setSettings] = useState([]); // as stored, from the API
  const [edits, setEdits] = useState({}); // unsaved changes: {name: value}
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false); // shows "Saved." after a save
  const [system, setSystem] = useState(null); // { status, nodes } from the API
  const [usage, setUsage] = useState(null); // { today, last_7_days, total }: calls, tokens and cost, from the API
  const [node, setNode] = useState(null); // the clicked node, or null: all settings
  const [openGroups, setOpenGroups] = useState(OPEN_AT_FIRST); // {group: unfolded?}
  const [section, setSection] = useState("settings"); // "settings" or "documents"

  // Load the diagram, the settings and the status once, when the page opens.
  useEffect(() => {
    api.graph(true).then((data) => setDiagram(data.mermaid)).catch((e) => setError(e.message));
    api.settings().then(setSettings).catch((e) => setError(e.message));
    api.system().then(setSystem).catch((e) => setError(e.message));
  }, []);

  // The costs: now, and every few seconds while the page is open, so a
  // run going on is seen. The timer is stopped when the page is left. A
  // failed request is ignored: the numbers shown simply stay until the next one.
  useEffect(() => {
    const refresh = () => api.usage().then(setUsage).catch(() => {});
    refresh();
    const timer = setInterval(refresh, USAGE_REFRESH_MS);
    return () => clearInterval(timer);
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
  const nodeInfo = node && system?.nodes[node];
  // "Total costs since 10 Dec 2026": the first day with a call, written the
  // way the chosen language writes dates. Without any call yet: "Total costs".
  const since = usage?.total.since;
  const totalTitle = since
    ? `${t("costsTotalTitle")} ${t("costsSince")} ${new Date(since).toLocaleDateString(language, { dateStyle: "medium" })}`
    : t("costsTotalTitle"); // undefined for start, end and tools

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

      {/* The settings: 40 % of the page at first, the bar at their left edge
          changes that (between 25 % and 60 %). */}
      <ResizableSide
        side="right"
        className="panel admin-settings"
        initialShare={0.4}
        minShare={0.25}
        maxShare={0.6}
        t={t}
      >
        <div className="panel-head">
          {/* The two parts of this column; the chosen one is highlighted. */}
          <div className="row">
            {["settings", "documents"].map((name) => (
              <button
                key={name}
                className={section === name ? "chip chip-active" : "chip"}
                onClick={() => setSection(name)}
              >
                {t(name === "settings" ? "settingsTitle" : "docsTitle")}
              </button>
            ))}
          </div>
          {section === "settings" && (
            <div className="row">
              <button className="primary" disabled={!unsaved} onClick={save}>
                {t("save")}
              </button>
              <button disabled={!unsaved} onClick={() => { setEdits({}); setError(""); }}>
                {t("discardChanges")}
              </button>
            </div>
          )}
        </div>

        {/* Hidden, not removed, so unsaved settings are kept meanwhile. */}
        {section === "documents" && <DocumentsSection language={language} t={t} />}
        <div hidden={section !== "settings"}>
        {error && <p className="banner banner-error">{error}</p>}
        {saved && !unsaved && <p className="muted">{t("settingsSaved")}</p>}
        <p className="muted">{t("settingsNote")}</p>

        {system && <SystemStatus status={system.status} t={t} />}
        <Costs usage={usage?.today} title={t("costsTitle")} language={language} t={t} />
        <Costs usage={usage?.last_7_days} title={t("costsWeekTitle")} language={language} t={t} />
        <Costs usage={usage?.total} title={totalTitle} language={language} t={t} />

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

        {nodeInfo ? (
          // Only the settings of the clicked node, in the order it uses them.
          <div className="setting-list">
            {nodeInfo.settings
              .map((name) => settings.find((setting) => setting.name === name))
              .filter(Boolean)
              .map(field)}
          </div>
        ) : (
          // No node clicked: every setting, by group. A click on a group's
          // title folds or unfolds it (<details>, as in the status above).
          !node &&
          GROUPS.map((group) => {
            const inGroup = settings.filter((setting) => setting.group === group);
            return (
              <details
                key={group}
                className="setting-group"
                open={openGroups[group]}
                onToggle={(event) => {
                  const open = event.currentTarget.open; // read now: the event is reused
                  setOpenGroups((groups) => ({ ...groups, [group]: open }));
                }}
              >
                <summary>
                  <h3>{t(`settingsGroup_${group}`)}</h3>
                  {/* A change that is not saved yet: also seen when folded. */}
                  {inGroup.some((setting) => setting.name in edits) && (
                    <span className="flag flag-uncertain">{t("unsavedChange")}</span>
                  )}
                </summary>
                <div className="setting-list">{inGroup.map(field)}</div>
              </details>
            );
          })
        )}
        </div>
      </ResizableSide>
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
//   - a number or a choice is one line: label, (?), the allowed range of a
//     number, the input field (a dropdown menu for a choice);
//   - a prompt is one line too, until "Expand" opens its text field.
// The explanation is behind the (?) button, in two ways:
//   - the mouse over the button (or the Tab key reaching it) shows it at
//     once in a small box next to the button (`tip`);
//   - a click shows it below the line until a second click hides it. This is
//     what works on a touch screen, where there is no mouse to hover with.
// "Reset" appears when the value differs from the default.
function SettingField({ setting, value, onChange, t }) {
  const [help, setHelp] = useState(false); // is the explanation shown below the line?
  const [open, setOpen] = useState(false); // is the prompt's text field shown?
  const [tip, setTip] = useState(null); // where the hover box goes on the screen, or null
  const isDefault = String(value) === String(setting.default);
  const isPrompt = setting.type === "prompt";
  const isNumber = setting.type === "integer" || setting.type === "number";

  // The hover box is placed on the screen, not inside the panel (CSS
  // `position: fixed`), so the panel's edges and its sticky title cannot cut
  // it off. It goes below the button, or above it when there is little room
  // below, and is moved left when it would leave the window.
  function showTip(event) {
    const button = event.currentTarget.getBoundingClientRect();
    const width = Math.min(TIP_WIDTH, window.innerWidth - 16);
    const left = Math.max(8, Math.min(button.left, window.innerWidth - width - 8));
    const roomBelow = window.innerHeight - button.bottom;
    setTip(
      roomBelow > 200
        ? { left, width, top: button.bottom + 6 }
        : { left, width, bottom: window.innerHeight - button.top + 6 }
    );
  }

  // While the box is shown: hide it when anything scrolls, because the
  // button moves away from under it. (`true`: also scrolling inside a panel.)
  useEffect(() => {
    if (!tip) return;
    const hide = () => setTip(null);
    window.addEventListener("scroll", hide, true);
    return () => window.removeEventListener("scroll", hide, true);
  }, [tip]);

  // The explanation, used for the hover box and below the line.
  const explanation = (
    <>
      {setting.help}
      {isPrompt && setting.placeholders.length > 0 && (
        <>
          {" "}
          {t("placeholdersHint")} {setting.placeholders.map((name) => `{${name}}`).join(", ")}
        </>
      )}
    </>
  );

  let input;
  if (isPrompt) {
    input = <textarea rows={8} value={value} onChange={(event) => onChange(event.target.value)} />;
  } else if (setting.type === "choice") {
    // A dropdown menu. A value stored earlier that is not in the list (typed
    // in before the list existed) is added as one more option, so it is
    // shown as it is and can be kept.
    const stored = setting.options.includes(setting.value) ? null : setting.value;
    input = (
      <select value={value} onChange={(event) => onChange(event.target.value)}>
        {setting.options.map((option) => (
          <option key={option} value={option}>
            {option}
          </option>
        ))}
        {stored && (
          <option value={stored}>
            {stored} ({t("notInList")})
          </option>
        )}
      </select>
    );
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
          aria-label={t("settingHelp")}
          onClick={() => {
            setHelp(!help);
            setTip(null); // the click answers the hover: no box on top of it
          }}
          onMouseEnter={showTip}
          onMouseLeave={() => setTip(null)}
          onFocus={showTip}
          onBlur={() => setTip(null)}
        >
          ?
        </button>
        {/* The hover box; not needed while the explanation is open below. */}
        {tip && !help && (
          <div className="help-tip" role="tooltip" style={tip}>
            {explanation}
          </div>
        )}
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
          <span className="setting-input">
            {/* The allowed range of a number, e.g. "1–5"; the API enforces it. */}
            {isNumber && (
              <span className="setting-range muted" title={t("allowedRange")}>
                {setting.min}–{setting.max}
              </span>
            )}
            {input}
          </span>
        )}
      </div>
      {help && <div className="muted">{explanation}</div>}
      {isPrompt && open && input}
    </div>
  );
}
