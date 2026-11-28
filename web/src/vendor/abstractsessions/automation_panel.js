// dist/automations/AutomationPanel.js
import { jsx as _jsx21, jsxs as _jsxs20, Fragment as _Fragment9 } from "react/jsx-runtime";

// dist/tool_call_words_view.js
import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";

// dist/tool_call_words.js
var REGIONS = {
  "us-en": "US English",
  "uk-en": "UK English",
  "wt-wt": "any region",
  "fr-fr": "French (France)",
  "de-de": "German (Germany)",
  "es-es": "Spanish (Spain)",
  "it-it": "Italian (Italy)",
  "ca-en": "Canadian English",
  "au-en": "Australian English",
  "in-en": "Indian English"
};
var TIME_RANGES = { d: "past day", w: "past week", m: "past month", y: "past year" };
function str(v) {
  return typeof v === "string" ? v.trim() : typeof v === "number" || typeof v === "boolean" ? String(v) : "";
}
function prettyQuotes(text2) {
  let open = true;
  return text2.replace(/"/g, () => {
    const q = open ? "\u201C" : "\u201D";
    open = !open;
    return q;
  });
}
function shortUrl(raw) {
  const text2 = str(raw);
  let host = "";
  let path = "";
  try {
    const u = new URL(text2);
    host = u.host.replace(/^www\./, "");
    path = u.pathname.replace(/\/+$/, "");
  } catch {
    return text2;
  }
  const parts = path.split("/").filter(Boolean);
  if (parts.length <= 2)
    return parts.length ? `${host}/${parts.join("/")}` : host;
  return `${host}/${parts[0]}/\u2026/${parts[parts.length - 1]}`;
}
function readableKey(key) {
  const words = key.replace(/[_-]+/g, " ").trim();
  return words ? words[0].toUpperCase() + words.slice(1) : key;
}
function readableValue(v) {
  if (v === true)
    return "yes";
  if (v === false)
    return "no";
  if (v === null || v === void 0)
    return "none";
  if (Array.isArray(v))
    return v.map(readableValue).join(", ");
  if (typeof v === "object") {
    return Object.entries(v).map(([k, x]) => `${readableKey(k).toLowerCase()} ${readableValue(x)}`).join(", ");
  }
  return String(v);
}
function searchDetails(a) {
  const out = [];
  const n = a.num_results ?? a.max_results ?? a.limit;
  if (typeof n === "number")
    out.push(`${n} ${n === 1 ? "result" : "results"}`);
  const region = str(a.region).toLowerCase();
  if (region)
    out.push(REGIONS[region] ?? region);
  const range = str(a.time_range).toLowerCase();
  if (range)
    out.push(TIME_RANGES[range] ?? range);
  const safe = str(a.safe_search).toLowerCase();
  if (safe)
    out.push(safe === "off" ? "safe search off" : `${safe} safe search`);
  return out;
}
function pageDetails(a) {
  const out = [];
  if (a.include_full_content === false)
    out.push("summary only");
  if (a.include_full_content === true)
    out.push("full content");
  if (a.keep_links === false)
    out.push("without links");
  if (a.keep_links === true)
    out.push("with links");
  return out;
}
var TEMPLATES = {
  fetch_url: { verb: "Fetch", lead: "the page", key: (a) => shortUrl(str(a.url)), details: pageDetails, noun: ["page fetch", "page fetches"] },
  skim_url: { verb: "Skim", lead: "the page", key: (a) => shortUrl(str(a.url)), details: pageDetails, noun: ["page skim", "page skims"] },
  web_search: { verb: "Search", lead: "the web for", key: (a) => prettyQuotes(str(a.query)), details: searchDetails, noun: ["web search", "web searches"] },
  skim_websearch: { verb: "Search", lead: "the web for", key: (a) => prettyQuotes(str(a.query)), details: searchDetails, noun: ["web search", "web searches"] },
  read_file: { verb: "Read", lead: "the file", key: (a) => str(a.file_path ?? a.path), details: () => [], noun: ["file read", "file reads"] },
  write_file: { verb: "Write", lead: "the file", key: (a) => str(a.file_path ?? a.path), details: () => [], noun: ["file write", "file writes"] },
  edit_file: { verb: "Edit", lead: "the file", key: (a) => str(a.file_path ?? a.path), details: () => [], noun: ["file edit", "file edits"] },
  list_files: { verb: "List", lead: "the folder", key: (a) => str(a.directory_path ?? a.path) || "the workspace", details: () => [], noun: ["folder listing", "folder listings"] },
  execute_command: { verb: "Run", lead: "the command", key: (a) => str(a.command), details: () => [], noun: ["command", "commands"] },
  send_email: { verb: "Email", lead: "", key: (a) => readableValue(a.to), details: (a) => str(a.subject) ? [`subject \u201C${str(a.subject)}\u201D`] : [], noun: ["email", "emails"] },
  browser_probe: { verb: "Check", lead: "the page renders", key: (a) => shortUrl(str(a.target)) || str(a.target), details: () => [], noun: ["page check", "page checks"] }
};
function describeToolCall(call) {
  const name = str(call.name) || "tool";
  const args = call.arguments && typeof call.arguments === "object" ? call.arguments : {};
  const t = TEMPLATES[name];
  if (!t) {
    const fallback = Object.entries(args).map(([k, v]) => ({ label: readableKey(k), value: readableValue(v) }));
    const verb = readableKey(name.includes("::") ? name.split("::").pop() || name : name);
    return { verb, lead: "", key: "", details: [], sentence: verb, fallback, noun: [verb.toLowerCase(), `${verb.toLowerCase()} calls`] };
  }
  const key = t.key(args);
  const details = t.details(args);
  const head = [t.verb, t.lead, key].filter(Boolean).join(" ");
  return { verb: t.verb, lead: t.lead, key, details, sentence: details.length ? `${head} (${details.join(", ")})` : head, fallback: null, noun: t.noun };
}

// dist/tool_call_words_view.js
function toolCallLine(call) {
  const w = describeToolCall(call);
  if (w.fallback)
    return w.fallback.length ? w.fallback.map((f) => `${f.label}: ${f.value}`).join(" \xB7 ") : "no arguments";
  const head = [w.lead, w.key].filter(Boolean).join(" ");
  return w.details.length ? `${head} (${w.details.join(", ")})` : head;
}
function ToolCallWordsList(props) {
  const calls = props.calls || [];
  return _jsxs("div", { className: `af-toolwords${props.className ? ` ${props.className}` : ""}`, children: [props.heading ? _jsx("p", { className: "af-toolwords__heading", id: props.headingId, children: _jsx("strong", { children: props.heading }) }) : null, _jsx("ul", { className: "af-toolwords__list", "aria-label": props.label ?? "Tool calls", children: calls.map((call, i) => {
    const w = describeToolCall(call);
    const line = toolCallLine(call);
    return _jsxs("li", { className: "af-toolwords__call", "data-tool": call.name, title: `${w.verb} ${line}`, children: [_jsx("span", { className: "af-toolwords__verb", title: call.name, children: w.verb }), " ", _jsx("span", { className: "af-toolwords__text", children: line })] }, `${call.name}:${i}`);
  }) })] });
}

// dist/automations/prepare_target.js
async function prepareAutomationTarget(target, options) {
  const entry = target.flow_id === "@default" ? options.workflows?.data?.gatewayDefault : null;
  const ref = "bundle_ref" in target ? target.bundle_ref : entry?.status === "ok" ? `${entry.bundleId}@${entry.bundleVersion}` : "";
  const flow = target.flow_id !== "@default" ? target.flow_id : entry?.status === "ok" ? entry.flowId : "";
  if (!ref || !flow || !options.request)
    throw new Error("Workflow inputs could not be checked. Refresh the workflow list and try again.");
  const at = ref.lastIndexOf("@");
  const bundle = at < 0 ? ref : ref.slice(0, at), version = at < 0 ? "" : ref.slice(at + 1);
  const raw = await options.request(`bundles/${encodeURIComponent(bundle)}/flows/${encodeURIComponent(flow)}/input_schema${version ? `?bundle_version=${encodeURIComponent(version)}` : ""}`, { signal: new AbortController().signal });
  const schema = raw?.input_data_schema || raw;
  if (!schema || typeof schema !== "object" || !schema.properties)
    throw new Error("This workflow does not report its input requirements. Choose another workflow.");
  const input = { ...raw.defaults || {} };
  for (const [key, field] of Object.entries(schema.properties))
    if (field && "default" in field)
      input[key] = field.default;
  Object.assign(input, target.input_data || {});
  const missing = (Array.isArray(schema.required) ? schema.required : []).filter((key) => input[key] === void 0);
  if (missing.length)
    throw new Error(`This workflow needs additional inputs: ${missing.join(", ")}. Configure a new automation from that workflow's input form, or choose a compatible workflow.`);
  return { ...target, input_data: input };
}

// dist/automations/automation_edit_words.json
var automation_edit_words_default = {
  about: "Words shared by every client for editing an automation, its Failed group and the live line of a run in progress. Canonical copy: abstractuic ui-kit/src/automations/automation_edit_words.json; clients that cannot import the kit vendor it byte for byte. Schedule words (kinds, days, time zone line) stay in automation_controls.json.",
  edit: {
    heading: "Edit automation",
    save: "Save changes",
    cancel: "Cancel",
    apply_note: "Changes apply from the next run.",
    discard_question: "Discard your changes?",
    discard_changes: "Discard changes",
    keep_editing: "Keep editing",
    sections: {
      what: { title: "What it does", hint: "" },
      model: { title: "Model", hint: "The model each run uses." },
      schedule: { title: "Schedule", hint: "When it runs." },
      memory: { title: "Memory", hint: "" },
      tools: { title: "Tools", hint: "What it may use while it runs." },
      results: { title: "Results", hint: "Where each result goes." }
    },
    fields: {
      title: "Title",
      task: "Task",
      provider: "Provider",
      model: "Model",
      reasoning_and_speed: "Reasoning & speed",
      memory_switch: "Builds on earlier runs",
      memory_off: "Each run starts fresh.",
      memory_on: "Each run reads what its earlier runs produced.",
      memory_budget: "Reads up to (tokens of its earlier runs)",
      memory_budget_hint: "Each run reads its latest earlier runs up to this size; the most recent one is always read in full."
    },
    tools: {
      auto: "Run without asking",
      ask: "Ask before each",
      per_tool: "Choose per tool"
    },
    model_default: "Workflow / Gateway default",
    model_not_listed: "The gateway does not list this model. Runs may fail until you choose another one.",
    model_not_listed_suffix: "(not listed)",
    model_half_pair: "Choose both a provider and a model, or use the gateway default.",
    flow_not_installed_suffix: "(not installed)",
    flow_not_installed: "This flow is no longer installed. Choose another one to save.",
    flow_not_installed_short: "This flow is no longer installed.",
    no_schedule: "This automation starts on an event, not on a schedule.",
    no_schedule_manual: "This automation runs only when someone presses Run now.",
    tools_replace_flow: "Choosing per tool replaces the flow's own tools with this selection.",
    interval_invalid: "Interval must be a whole number of minutes, hours or days.",
    check_interval_min: "The check interval is at least 60 seconds.",
    first_run_after_save: "First run: one interval after you save.",
    task_required: "Task is required.",
    title_required: "Title is required.",
    model_errors: {
      providers: "The providers could not be read: {reason}",
      models: "The models could not be read: {reason}",
      default: "The gateway's default could not be read: {reason}"
    }
  },
  groups: {
    label: "{section} \xB7 {count}",
    failed: "Failed",
    remember_failed: "Could not remember the folded section: {reason}"
  },
  failed: {
    explain: "This automation hit a problem and has not restarted by itself. You can restart it now.",
    restart: "Restart",
    restart_hint: "Turn it back on and schedule its next run.",
    restarted: "Back on. Next run: {when}.",
    back_on: "Back on.",
    turn_on: "Turn back on",
    edit_flow_hint: "Choose an installed flow in Edit, then turn it back on.",
    technical: "Technical details"
  },
  live: {
    starting: "Starting\u2026",
    thinking: "Thinking\u2026",
    waiting: "Waiting for you",
    retry: "Waiting to retry (attempt {attempt})",
    steps_one: "1 step so far",
    steps_many: "{count} steps so far"
  },
  run: {
    notify_sent: "The message that was sent",
    working: "Running"
  },
  header: {
    next: "Next {when}",
    next_title: "Next run: {when}",
    runs_one: "1 run",
    runs_many: "{count} runs",
    runs_title: "Runs so far: {count}",
    memory_off: "Starts fresh",
    memory_on_title: "Each run reads what its earlier runs produced, up to {tokens} tokens.",
    flow_title: "Flow: {name}",
    when_title: "When it runs: {rule}",
    model_title: "Model: {model}",
    files: "Files",
    files_title: "Browse the automation's files",
    workspaces_open: "Choose the folders its runs may use",
    details: "Details",
    details_hint: "Everything about this automation: its flow, trigger, tools, results, retries and folder",
    details_title: "Details \xB7 {title}",
    archived: "Archived: it does not run. Its history stays readable.",
    task_title: "Task: {task}",
    tools_title: "Tools: {tools}",
    results_title: "Results: {results}",
    change_hint: "Click to change it",
    parameters: "Its settings"
  },
  thread: {
    task_title: "Task",
    answer_title: "Assistant",
    run_line: "Run #{index}",
    new: "New",
    earlier: "Earlier runs ({count} more)",
    earlier_loading: "Loading earlier runs\u2026",
    talk_placeholder: "Talk about its latest run",
    not_run_yet: "It has not run yet",
    loading: "Loading its runs\u2026",
    waiting: "waiting for you",
    stopped: "It was stopped before it answered.",
    no_answer: "It finished without a written answer.",
    failed: "It failed.",
    sent_to: "Sent to {where}"
  },
  context: {
    button: "Context",
    button_hint: "What this run was given",
    title: "What run #{index} was given",
    loading: "Reading what this run was given\u2026",
    failed: "Could not read what this run was given: {reason}",
    builds_on: "Builds on earlier runs: {messages} earlier messages carried in, {tokens} of {budget} tokens.",
    builds_on_no_numbers: "Builds on earlier runs.",
    starts_fresh: "This run starts fresh: no earlier runs were carried in.",
    count_differs: "The run's record counts {counted} earlier messages; {listed} are listed here.",
    instructions: "Instructions beyond the task",
    system: "System instructions",
    context_task: "Task kept in the run's context",
    earlier: "Earlier runs carried in",
    left_out: "{messages} older messages (about {tokens} tokens) were left out: the run keeps its most recent {budget} tokens of history.",
    run_label: "Run #{index}",
    from_task: "The task",
    from_answer: "The answer",
    trigger: "This run's message, as the agent received it",
    details: "Details",
    model: "Model",
    tools: "Tools it was allowed",
    no_tools: "None",
    raw: "Raw inputs"
  }
};

// dist/automations/automation_words.js
var AUTOMATION_EDIT_WORDS = automation_edit_words_default;

// dist/automations/automation_live_line.js
import { jsx as _jsx2, Fragment as _Fragment, jsxs as _jsxs2 } from "react/jsx-runtime";
import { useEffect, useState } from "react";

// dist/automations/automation_live.js
function automationLiveWords(current) {
  const w = AUTOMATION_EDIT_WORDS.live;
  if (!current)
    return null;
  if (current.status === "backoff")
    return { elapsedFrom: null, text: w.retry.replace("{attempt}", String(current.attempt)), steps: null };
  if (current.status === "admitted")
    return { elapsedFrom: null, text: w.starting, steps: null };
  const live = current.live;
  if (!live)
    return null;
  const elapsedFrom = Date.parse(live.started_at);
  if (Number.isNaN(elapsedFrom))
    return null;
  let text2;
  switch (live.state) {
    case "starting":
      text2 = w.starting;
      break;
    case "thinking":
      text2 = w.thinking;
      break;
    case "waiting":
      text2 = w.waiting;
      break;
    case "tool": {
      if (!live.tool || typeof live.tool.name !== "string")
        return null;
      const words = describeToolCall({ name: live.tool.name, arguments: live.tool.arguments });
      text2 = [words.verb, words.lead, words.key].filter(Boolean).join(" ");
      break;
    }
    default:
      return null;
  }
  const n = live.steps_done;
  const steps = Number.isSafeInteger(n) && n > 0 ? n === 1 ? w.steps_one : w.steps_many.replace("{count}", String(n)) : null;
  return { elapsedFrom, text: text2, steps };
}
function liveElapsed(fromMs, nowMs) {
  const total = Math.max(0, Math.floor((nowMs - fromMs) / 1e3));
  const h = Math.floor(total / 3600);
  const m = Math.floor(total % 3600 / 60);
  const s = String(total % 60).padStart(2, "0");
  return h > 0 ? `${h}:${String(m).padStart(2, "0")}:${s}` : `${m}:${s}`;
}

// dist/automations/automation_live_line.js
function AutomationLiveLine(p) {
  const words = automationLiveWords(p.current);
  const ticking = words !== null && words.elapsedFrom !== null;
  const [now, setNow] = useState(() => p.nowMs ?? Date.now());
  useEffect(() => {
    if (!ticking)
      return;
    const t = setInterval(() => setNow(Date.now()), 1e3);
    return () => clearInterval(t);
  }, [ticking]);
  if (!words)
    return null;
  const state = p.current?.live && words.elapsedFrom !== null ? p.current.live.state : p.current?.status;
  return _jsxs2("div", { className: `af-auto-live${p.className ? ` ${p.className}` : ""}`, "data-live-state": state, children: [_jsxs2("span", { className: "af-auto-live__now", children: [words.elapsedFrom !== null ? _jsxs2(_Fragment, { children: [_jsx2("span", { className: "af-auto-live__elapsed", children: liveElapsed(words.elapsedFrom, now) }), " \xB7", " "] }) : null, words.text] }), words.steps ? _jsx2("span", { className: "af-auto-live__steps", children: words.steps }) : null] });
}

// dist/automations/AutomationPanel.js
import React6, { useEffect as useEffect10, useId as useId5, useLayoutEffect, useRef as useRef8, useState as useState9 } from "react";

// dist/visible_content.js
import { jsx as _jsx3 } from "react/jsx-runtime";
import { useEffect as useEffect2, useRef } from "react";
function VisibleContentMarker(p) {
  const ref = useRef(null), callback = useRef(p.onConsume);
  callback.current = p.onConsume;
  useEffect2(() => {
    const el = ref.current;
    if (!el || !p.enabled)
      return;
    const notify = callback.current;
    let timer, done = false;
    const visible = () => {
      if (document.hidden || !document.hasFocus() || !el.isConnected)
        return false;
      const b = el.getBoundingClientRect();
      if (b.width <= 0 || b.height <= 0 || b.top < 0 || b.bottom > window.innerHeight)
        return false;
      const hit = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2);
      return hit === el || Boolean(hit && el.contains(hit));
    };
    const check = () => {
      if (done)
        return;
      clearTimeout(timer);
      if (visible())
        timer = setTimeout(() => {
          if (visible()) {
            done = true;
            notify();
          }
        }, 250);
    };
    const observer = new IntersectionObserver(check, { threshold: 1 });
    observer.observe(el);
    for (const event of ["focus", "blur", "resize", "pointerup", "keyup", "scroll"])
      window.addEventListener(event, check, true);
    document.addEventListener("visibilitychange", check);
    check();
    return () => {
      clearTimeout(timer);
      observer.disconnect();
      for (const event of ["focus", "blur", "resize", "pointerup", "keyup", "scroll"])
        window.removeEventListener(event, check, true);
      document.removeEventListener("visibilitychange", check);
    };
  }, [p.enabled, p.ownerKey, p.contentKey]);
  return _jsx3("span", { ref, "aria-hidden": "true", className: "af-session-read-marker", style: { display: "block", width: "100%", height: 1 } });
}

// dist/icon.js
import { jsx as _jsx4, Fragment as _Fragment2, jsxs as _jsxs3 } from "react/jsx-runtime";
var GRID_16 = /* @__PURE__ */ new Set(["board", "inbox", "server", "agent", "playCircle", "list", "gear"]);
function paths(name) {
  switch (name) {
    case "chat":
      return _jsx4("path", { d: "M21 15a2 2 0 0 1-2 2H8l-5 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" });
    case "plus":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M12 5v14" }), _jsx4("path", { d: "M5 12h14" })] });
    case "history":
      return _jsxs3(_Fragment2, { children: [_jsx4("circle", { cx: "12", cy: "12", r: "9" }), _jsx4("path", { d: "M12 7v5l3 3" })] });
    case "refresh":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M21 12a9 9 0 0 0-15.5-6.4L3 8" }), _jsx4("path", { d: "M3 3v5h5" }), _jsx4("path", { d: "M3 12a9 9 0 0 0 15.5 6.4L21 16" }), _jsx4("path", { d: "M21 21v-5h-5" })] });
    case "cog":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z" }), _jsx4("circle", { cx: "12", cy: "12", r: "3" })] });
    case "activity":
      return _jsx4("path", { d: "M22 12h-4l-3 9L9 3l-3 9H2" });
    case "settings":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M4 6h16" }), _jsx4("circle", { cx: "8", cy: "6", r: "2" }), _jsx4("path", { d: "M4 12h16" }), _jsx4("circle", { cx: "16", cy: "12", r: "2" }), _jsx4("path", { d: "M4 18h16" }), _jsx4("circle", { cx: "10", cy: "18", r: "2" })] });
    case "user":
      return _jsxs3(_Fragment2, { children: [_jsx4("circle", { cx: "12", cy: "8", r: "4" }), _jsx4("path", { d: "M4 21a8 8 0 0 1 16 0" })] });
    case "bot":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M12 2v3" }), _jsx4("rect", { x: "5", y: "6", width: "14", height: "14", rx: "3" }), _jsx4("circle", { cx: "9", cy: "13", r: "1", fill: "currentColor", stroke: "none" }), _jsx4("circle", { cx: "15", cy: "13", r: "1", fill: "currentColor", stroke: "none" }), _jsx4("path", { d: "M9 17h6" })] });
    case "paperclip":
      return _jsx4("path", { d: "M21.44 11.05l-9.19 9.19a5.5 5.5 0 0 1-7.78-7.78l9.19-9.19a3.5 3.5 0 0 1 4.95 4.95l-9.2 9.19a1.5 1.5 0 0 1-2.12-2.12l8.49-8.48" });
    case "mic":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M12 14a3 3 0 0 0 3-3V5a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3z" }), _jsx4("path", { d: "M19 11a7 7 0 0 1-14 0" }), _jsx4("path", { d: "M12 18v4" }), _jsx4("path", { d: "M8 22h8" })] });
    case "speaker":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M11 5L6 9H2v6h4l5 4V5z" }), _jsx4("path", { d: "M15.5 8.5a5 5 0 0 1 0 7" }), _jsx4("path", { d: "M18 6a9 9 0 0 1 0 12" })] });
    case "pause":
      return _jsxs3(_Fragment2, { children: [_jsx4("rect", { x: "6", y: "4", width: "4", height: "16", rx: "1", fill: "currentColor", stroke: "none" }), _jsx4("rect", { x: "14", y: "4", width: "4", height: "16", rx: "1", fill: "currentColor", stroke: "none" })] });
    case "terminal":
      return _jsxs3(_Fragment2, { children: [_jsx4("rect", { x: "3", y: "4", width: "18", height: "16", rx: "2", ry: "2" }), _jsx4("path", { d: "M7 9l3 3-3 3" }), _jsx4("path", { d: "M12 15h5" })] });
    case "edit":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M12 20h9" }), _jsx4("path", { d: "M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4 12.5-12.5z" })] });
    case "download":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" }), _jsx4("path", { d: "M7 10l5 5 5-5" }), _jsx4("path", { d: "M12 15V3" })] });
    case "loader":
      return _jsx4("path", { d: "M21 12a9 9 0 1 1-3.3-6.9" });
    case "info":
      return _jsxs3(_Fragment2, { children: [_jsx4("circle", { cx: "12", cy: "12", r: "10" }), _jsx4("path", { d: "M12 16v-4" }), _jsx4("circle", { cx: "12", cy: "8", r: "0.75", fill: "currentColor", stroke: "none" })] });
    case "about":
      return _jsxs3(_Fragment2, { children: [_jsx4("circle", { cx: "12", cy: "12", r: "9" }), _jsx4("circle", { cx: "12", cy: "7.5", r: "1.5", fill: "currentColor", stroke: "none" }), _jsx4("path", { d: "M12 11v6" })] });
    case "warning":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M12 3l10 18H2L12 3z" }), _jsx4("path", { d: "M12 9v4" }), _jsx4("circle", { cx: "12", cy: "17", r: "0.75", fill: "currentColor", stroke: "none" })] });
    case "error":
      return _jsxs3(_Fragment2, { children: [_jsx4("circle", { cx: "12", cy: "12", r: "10" }), _jsx4("path", { d: "M15 9l-6 6" }), _jsx4("path", { d: "M9 9l6 6" })] });
    case "copy":
      return _jsxs3(_Fragment2, { children: [_jsx4("rect", { x: "9", y: "9", width: "13", height: "13", rx: "2" }), _jsx4("path", { d: "M5 15V5a2 2 0 0 1 2-2h10" })] });
    case "check":
      return _jsx4("path", { d: "M20 6L9 17l-5-5" });
    case "x":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M18 6L6 18" }), _jsx4("path", { d: "M6 6l12 12" })] });
    case "chevronDown":
      return _jsx4("path", { d: "M6 9l6 6 6-6" });
    case "chevronRight":
      return _jsx4("path", { d: "M9 18l6-6-6-6" });
    case "trash":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M3 6h18" }), _jsx4("path", { d: "M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" }), _jsx4("path", { d: "M6 6l1 16h10l1-16" }), _jsx4("path", { d: "M10 11v6" }), _jsx4("path", { d: "M14 11v6" })] });
    case "send":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M22 2L11 13" }), _jsx4("path", { d: "M22 2L15 22l-4-9-9-4 20-7z" })] });
    case "thumbsUp":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M7 10v11" }), _jsx4("path", { d: "M7 10l4.5-8a2 2 0 0 1 3.6 1.5L14 8h5.2a2 2 0 0 1 2 2.4l-1.6 8a2 2 0 0 1-2 1.6H7" })] });
    case "thumbsDown":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M17 14V3" }), _jsx4("path", { d: "M17 14l-4.5 8a2 2 0 0 1-3.6-1.5L10 16H4.8a2 2 0 0 1-2-2.4l1.6-8a2 2 0 0 1 2-1.6H17" })] });
    // The filled twins reuse the stroke twins' exact coordinates — the mitt
    // outline is CLOSED (z) and filled per-path, the stem stays a stroked
    // line — so toggling stroke↔filled never shifts a pixel.
    case "thumbsUpFilled":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M7 10v11" }), _jsx4("path", { d: "M7 10l4.5-8a2 2 0 0 1 3.6 1.5L14 8h5.2a2 2 0 0 1 2 2.4l-1.6 8a2 2 0 0 1-2 1.6H7z", fill: "currentColor", stroke: "none" })] });
    case "thumbsDownFilled":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M17 14V3" }), _jsx4("path", { d: "M17 14l-4.5 8a2 2 0 0 1-3.6-1.5L10 16H4.8a2 2 0 0 1-2-2.4l1.6-8a2 2 0 0 1 2-1.6H17z", fill: "currentColor", stroke: "none" })] });
    case "board":
      return _jsxs3(_Fragment2, { children: [_jsx4("rect", { x: "1.5", y: "2", width: "3.6", height: "12", rx: "1" }), _jsx4("rect", { x: "6.2", y: "2", width: "3.6", height: "8.5", rx: "1" }), _jsx4("rect", { x: "10.9", y: "2", width: "3.6", height: "5.5", rx: "1" })] });
    case "inbox":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M2 9.5 L4 3.5 h8 l2 6" }), _jsx4("path", { d: "M2 9.5 v3 h12 v-3" }), _jsx4("path", { d: "M2 9.5 h3.4 l1 1.6 h3.2 l1-1.6 H14" })] });
    case "server":
      return _jsxs3(_Fragment2, { children: [_jsx4("rect", { x: "2", y: "2.5", width: "12", height: "4.6", rx: "1.2" }), _jsx4("rect", { x: "2", y: "8.9", width: "12", height: "4.6", rx: "1.2" }), _jsx4("circle", { cx: "4.6", cy: "4.8", r: "0.8", fill: "currentColor", stroke: "none" }), _jsx4("circle", { cx: "4.6", cy: "11.2", r: "0.8", fill: "currentColor", stroke: "none" })] });
    case "agent":
      return _jsxs3(_Fragment2, { children: [_jsx4("rect", { x: "3", y: "4.5", width: "10", height: "8", rx: "2" }), _jsx4("path", { d: "M8 4.5V2.2" }), _jsx4("circle", { cx: "8", cy: "1.8", r: "0.9", fill: "currentColor", stroke: "none" }), _jsx4("circle", { cx: "5.8", cy: "8.4", r: "0.9", fill: "currentColor", stroke: "none" }), _jsx4("circle", { cx: "10.2", cy: "8.4", r: "0.9", fill: "currentColor", stroke: "none" })] });
    case "playCircle":
      return _jsxs3(_Fragment2, { children: [_jsx4("circle", { cx: "8", cy: "8", r: "6.2" }), _jsx4("path", { d: "M6.5 5.6 L11 8 L6.5 10.4 Z", fill: "currentColor", stroke: "none" })] });
    case "list":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M2.5 4h11" }), _jsx4("path", { d: "M2.5 8h11" }), _jsx4("path", { d: "M2.5 12h7" })] });
    case "gear":
      return _jsxs3(_Fragment2, { children: [_jsx4("circle", { cx: "8", cy: "8", r: "2.2" }), _jsx4("path", { d: "M8 1.6v2" }), _jsx4("path", { d: "M8 12.4v2" }), _jsx4("path", { d: "M1.6 8h2" }), _jsx4("path", { d: "M12.4 8h2" }), _jsx4("path", { d: "M3.5 3.5l1.4 1.4" }), _jsx4("path", { d: "M11.1 11.1l1.4 1.4" }), _jsx4("path", { d: "M12.5 3.5l-1.4 1.4" }), _jsx4("path", { d: "M4.9 11.1l-1.4 1.4" })] });
    case "sparkle":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z" }), _jsx4("path", { d: "M18.5 15.5l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8z" })] });
    case "contrast":
      return _jsxs3(_Fragment2, { children: [_jsx4("circle", { cx: "12", cy: "12", r: "9" }), _jsx4("path", { d: "M12 3a9 9 0 0 1 0 18z", fill: "currentColor", stroke: "none" })] });
    case "logout":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" }), _jsx4("path", { d: "M16 17l5-5-5-5" }), _jsx4("path", { d: "M21 12H9" })] });
    case "play":
      return _jsx4("path", { d: "M7 4.5v15a1 1 0 0 0 1.5.86l12-7.5a1 1 0 0 0 0-1.72l-12-7.5A1 1 0 0 0 7 4.5z", fill: "currentColor", stroke: "none" });
    case "stop":
      return _jsx4("rect", { x: "5", y: "5", width: "14", height: "14", rx: "2", fill: "currentColor", stroke: "none" });
    case "folder":
      return _jsx4("path", { d: "M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z" });
    case "file":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" }), _jsx4("path", { d: "M14 2v6h6" })] });
    case "archive":
      return _jsxs3(_Fragment2, { children: [_jsx4("rect", { x: "2", y: "3", width: "20", height: "5", rx: "1" }), _jsx4("path", { d: "M4 8v11a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8" }), _jsx4("path", { d: "M10 12h4" })] });
    case "unarchive":
      return _jsxs3(_Fragment2, { children: [_jsx4("rect", { x: "2", y: "3", width: "20", height: "5", rx: "1" }), _jsx4("path", { d: "M4 8v11a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8" }), _jsx4("path", { d: "M12 18v-6" }), _jsx4("path", { d: "m9 14 3-3 3 3" })] });
    case "wrench":
      return _jsx4("path", { d: "M14.5 6.5 18 3a6 6 0 0 0-7.6 7.6L3 18a2.1 2.1 0 0 0 3 3l7.4-7.4A6 6 0 0 0 21 6l-3.5 3.5-3-3Z" });
    case "clock":
      return _jsxs3(_Fragment2, { children: [_jsx4("circle", { cx: "12", cy: "12", r: "10" }), _jsx4("path", { d: "M12 6v6h4" })] });
    case "book":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M2 4h6a4 4 0 0 1 4 4v13a3 3 0 0 0-3-3H2z" }), _jsx4("path", { d: "M22 4h-6a4 4 0 0 0-4 4v13a3 3 0 0 1 3-3h7z" })] });
    case "compose":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M12 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" }), _jsx4("path", { d: "M18.4 2.6a2.1 2.1 0 0 1 3 3L12 15l-4 1 1-4z" })] });
    case "image":
      return _jsxs3(_Fragment2, { children: [_jsx4("rect", { x: "3", y: "3", width: "18", height: "18", rx: "2" }), _jsx4("circle", { cx: "9", cy: "9", r: "2" }), _jsx4("path", { d: "M21 15l-3.1-3.1a2 2 0 0 0-2.8 0L6 21" })] });
    case "video":
      return _jsxs3(_Fragment2, { children: [_jsx4("rect", { x: "2", y: "6", width: "14", height: "12", rx: "2" }), _jsx4("path", { d: "M16 10.5l5.2-3.1a.5.5 0 0 1 .8.4v8.4a.5.5 0 0 1-.8.4L16 13.5" })] });
    case "camera":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3z" }), _jsx4("circle", { cx: "12", cy: "13", r: "3" })] });
    case "music":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M9 18V5l12-2v13" }), _jsx4("circle", { cx: "6", cy: "18", r: "3" }), _jsx4("circle", { cx: "18", cy: "16", r: "3" })] });
    case "database":
      return _jsxs3(_Fragment2, { children: [_jsx4("ellipse", { cx: "12", cy: "5", rx: "9", ry: "3" }), _jsx4("path", { d: "M3 5v14a9 3 0 0 0 18 0V5" }), _jsx4("path", { d: "M3 12a9 3 0 0 0 18 0" })] });
    case "branch":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M6 3v12" }), _jsx4("circle", { cx: "18", cy: "6", r: "3" }), _jsx4("circle", { cx: "6", cy: "18", r: "3" }), _jsx4("path", { d: "M18 9a9 9 0 0 1-9 9" })] });
    case "loop":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M17 2l4 4-4 4" }), _jsx4("path", { d: "M3 11v-1a4 4 0 0 1 4-4h14" }), _jsx4("path", { d: "M7 22l-4-4 4-4" }), _jsx4("path", { d: "M21 13v1a4 4 0 0 1-4 4H3" })] });
    case "variable":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M8 21s-4-3-4-9 4-9 4-9" }), _jsx4("path", { d: "M16 3s4 3 4 9-4 9-4 9" }), _jsx4("path", { d: "M15 9l-6 6" }), _jsx4("path", { d: "M9 9l6 6" })] });
    case "minus":
      return _jsx4("path", { d: "M5 12h14" });
    case "divide":
      return _jsxs3(_Fragment2, { children: [_jsx4("circle", { cx: "12", cy: "6", r: "1.25", fill: "currentColor", stroke: "none" }), _jsx4("path", { d: "M5 12h14" }), _jsx4("circle", { cx: "12", cy: "18", r: "1.25", fill: "currentColor", stroke: "none" })] });
    case "function":
      return _jsxs3(_Fragment2, { children: [_jsx4("rect", { x: "3", y: "3", width: "18", height: "18", rx: "2" }), _jsx4("path", { d: "M9 17c2 0 2.8-1 2.8-2.8V10c0-2 1-3.3 3.2-3" }), _jsx4("path", { d: "M9 11.2h5.7" })] });
    case "zoomIn":
      return _jsxs3(_Fragment2, { children: [_jsx4("circle", { cx: "11", cy: "11", r: "8" }), _jsx4("path", { d: "M21 21l-4.35-4.35" }), _jsx4("path", { d: "M11 8v6" }), _jsx4("path", { d: "M8 11h6" })] });
    case "zoomOut":
      return _jsxs3(_Fragment2, { children: [_jsx4("circle", { cx: "11", cy: "11", r: "8" }), _jsx4("path", { d: "M21 21l-4.35-4.35" }), _jsx4("path", { d: "M8 11h6" })] });
    case "fitView":
      return _jsxs3(_Fragment2, { children: [_jsx4("path", { d: "M8 3H5a2 2 0 0 0-2 2v3" }), _jsx4("path", { d: "M21 8V5a2 2 0 0 0-2-2h-3" }), _jsx4("path", { d: "M3 16v3a2 2 0 0 0 2 2h3" }), _jsx4("path", { d: "M16 21h3a2 2 0 0 0 2-2v-3" })] });
    case "lock":
      return _jsxs3(_Fragment2, { children: [_jsx4("rect", { x: "4", y: "11", width: "16", height: "10", rx: "2" }), _jsx4("path", { d: "M8 11V7a4 4 0 0 1 8 0v4" })] });
    default:
      return null;
  }
}
function Icon({ name, size = 16, className, title, ...props }) {
  const aria_hidden = title ? void 0 : true;
  const is16 = GRID_16.has(name);
  return _jsxs3("svg", { width: size, height: size, viewBox: is16 ? "0 0 16 16" : "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: is16 ? 1.4 : 2, strokeLinecap: "round", strokeLinejoin: "round", className, "aria-hidden": aria_hidden, role: title ? "img" : "presentation", ...props, children: [title ? _jsx4("title", { children: title }) : null, paths(name)] });
}

// dist/af_switch.js
import { jsx as _jsx5, jsxs as _jsxs4 } from "react/jsx-runtime";
function afSwitchIsActionable(props) {
  return !String(props.unavailableReason || "").trim() && !props.busy;
}
function afSwitchNextState(props) {
  return afSwitchIsActionable(props) ? !props.checked : null;
}
var reasonSeq = 0;
function AfSwitch(props) {
  const { label, checked, onChange, description, reasonVisible = true, describedBy, hint, busy = false, variant = "inline", ariaLabel, className, id, action } = props;
  const reason = String(props.unavailableReason || "").trim();
  const unavailable = Boolean(reason);
  const reasonId = describedBy || (id ? `${id}-reason` : unavailable ? `af-switch-reason-${++reasonSeq}` : void 0);
  const cls = [
    "af-switch",
    variant === "row" ? "af-switch--row" : variant === "sm" ? "af-switch--sm" : "",
    unavailable ? "af-switch--unavailable" : "",
    className || ""
  ].filter(Boolean).join(" ");
  const onClick = (e) => {
    const next = afSwitchNextState({ checked, unavailableReason: reason, busy });
    if (next === null) {
      e.preventDefault();
      return;
    }
    onChange?.(next);
  };
  const button = _jsxs4("button", { type: "button", role: "switch", id, className: cls, "data-action": action, "aria-checked": checked ? "true" : "false", "aria-disabled": unavailable ? "true" : void 0, "aria-describedby": unavailable ? reasonId : void 0, "aria-busy": busy ? "true" : void 0, "aria-label": ariaLabel, "aria-description": description ? void 0 : hint, title: unavailable ? hint ? `${reason}
${hint}` : reason : hint, onClick, children: [_jsx5("span", { className: "af-switch__track", "aria-hidden": "true", children: _jsx5("span", { className: "af-switch__thumb" }) }), _jsxs4("span", { className: "af-switch__text", children: [_jsx5("span", { className: "af-switch__label", children: label }), description ? _jsx5("span", { className: "af-switch__desc", children: description }) : null] })] });
  if (!unavailable || describedBy)
    return button;
  return _jsxs4("span", { className: variant === "row" ? "af-switch-wrap af-switch-wrap--row" : "af-switch-wrap", children: [button, _jsx5("span", { id: reasonId, className: reasonVisible ? "af-switch__reason" : "af-switch__reason af-switch__reason--hidden", children: reason })] });
}

// dist/af_chip.js
import { jsx as _jsx6, jsxs as _jsxs5 } from "react/jsx-runtime";
var TONE_HUES = {
  neutral: "var(--text-secondary)",
  muted: "var(--text-muted)",
  accent: "var(--accent)",
  info: "var(--info)",
  success: "var(--success)",
  warning: "var(--warning)",
  error: "var(--error)"
};
var VAR_REF = /^var\(--[a-z0-9-]+\)$/i;
function afChipHue(tone, hue) {
  const t = tone || "neutral";
  if (t === "custom") {
    const raw = String(hue || "").trim();
    if (VAR_REF.test(raw))
      return raw;
    return TONE_HUES.neutral;
  }
  return TONE_HUES[t] || TONE_HUES.neutral;
}
function chipClass(base, props, extra) {
  return [
    base,
    `${base}--${props.tone || "neutral"}`,
    props.size === "sm" ? `${base}--sm` : "",
    extra || "",
    props.className || ""
  ].filter(Boolean).join(" ");
}
function chipStyle(props) {
  return { ["--af-chip-hue"]: afChipHue(props.tone, props.hue) };
}
function AfChip(props) {
  return _jsxs5("span", { className: chipClass("af-chip", props, props.onRemove ? "af-chip--removable" : ""), style: chipStyle(props), title: props.title, children: [_jsx6("span", { className: "af-chip__label", children: props.children }), props.onRemove ? _jsx6("button", { type: "button", className: "af-chip__remove", "aria-label": props.removeLabel || "Remove", onClick: (e) => {
    e.stopPropagation();
    props.onRemove?.();
  }, children: _jsxs5("svg", { width: "10", height: "10", viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: "2.6", strokeLinecap: "round", children: [_jsx6("path", { d: "M18 6L6 18" }), _jsx6("path", { d: "M6 6l12 12" })] }) }) : null] });
}
function AfChipButton(props) {
  return _jsx6("button", { type: "button", className: chipClass("af-chip", props, "af-chip--button"), style: chipStyle(props), title: props.title, onClick: props.onClick, "aria-pressed": typeof props.pressed === "boolean" ? props.pressed : void 0, "aria-expanded": typeof props.expanded === "boolean" ? props.expanded : void 0, "aria-label": props.ariaLabel, disabled: props.disabled, tabIndex: props.tabIndex, ...props.action ? { "data-action": props.action } : {}, children: _jsx6("span", { className: "af-chip__label", children: props.children }) });
}

// dist/af_modal.js
import { jsx as _jsx7, jsxs as _jsxs6 } from "react/jsx-runtime";
import { useEffect as useEffect3, useId, useRef as useRef2 } from "react";
import { createPortal } from "react-dom";

// dist/af_modal_core.js
var AF_MODAL_FOCUSABLE = [
  "a[href]",
  "area[href]",
  "button:not([disabled])",
  'input:not([disabled]):not([type="hidden"])',
  "select:not([disabled])",
  "textarea:not([disabled])",
  "iframe",
  "summary",
  '[contenteditable="true"]',
  '[tabindex]:not([tabindex="-1"])'
].join(", ");
function afModalTabTarget(focusables, active, shiftKey, activeInside) {
  if (focusables.length === 0)
    return null;
  const first = focusables[0];
  const last = focusables[focusables.length - 1];
  if (!activeInside)
    return shiftKey ? last : first;
  if (shiftKey && active === first)
    return last;
  if (!shiftKey && active === last)
    return first;
  return null;
}
function insideClosedDetails(el) {
  for (let p = el.parentElement; p; p = p.parentElement) {
    if (p.tagName.toUpperCase() !== "DETAILS" || p.hasAttribute("open"))
      continue;
    const ownSummary = el.tagName.toUpperCase() === "SUMMARY" && el.parentElement === p;
    if (!ownSummary)
      return true;
  }
  return false;
}
function afModalFocusables(root) {
  const all = Array.from(root.querySelectorAll(AF_MODAL_FOCUSABLE));
  return all.filter((el) => {
    if (typeof el.closest === "function" && el.closest("[hidden], [inert], [aria-hidden='true']"))
      return false;
    if (insideClosedDetails(el))
      return false;
    if (typeof el.getClientRects === "function" && el.getClientRects().length === 0)
      return false;
    return true;
  });
}
var stacks = /* @__PURE__ */ new WeakMap();
function bindAfModal(backdrop, options) {
  const doc = options.document || backdrop.ownerDocument;
  const dialog = backdrop.querySelector(".af-modal") || backdrop;
  const opener = doc.activeElement;
  const stack = stacks.get(doc) || [];
  stacks.set(doc, stack);
  stack.push(backdrop);
  const lock = options.lockScroll !== false;
  if (lock)
    doc.documentElement.classList.add("af-modal-open");
  const focusFirst = () => {
    const body = dialog.querySelector(".af-modal__body");
    const target = options.initialFocus || dialog.querySelector("[data-af-autofocus], [autofocus]") || (body ? afModalFocusables(body)[0] : void 0) || afModalFocusables(dialog)[0] || dialog;
    if (target === dialog && !dialog.hasAttribute("tabindex"))
      dialog.setAttribute("tabindex", "-1");
    target.focus({ preventScroll: true });
  };
  focusFirst();
  const isTop = () => stack[stack.length - 1] === backdrop;
  const onKey = (e) => {
    if (!isTop())
      return;
    if (e.key === "Escape" || e.key === "Esc") {
      if (e.defaultPrevented || options.closeOnEscape === false)
        return;
      e.preventDefault();
      options.onClose();
      return;
    }
    if (e.key !== "Tab")
      return;
    const focusables = afModalFocusables(dialog);
    const active = doc.activeElement;
    const inside = !!active && dialog.contains(active);
    if (focusables.length === 0) {
      e.preventDefault();
      dialog.focus({ preventScroll: true });
      return;
    }
    const target = afModalTabTarget(focusables, active, e.shiftKey, inside && active !== dialog);
    if (target) {
      e.preventDefault();
      target.focus({ preventScroll: true });
    }
  };
  const onFocusIn = (e) => {
    if (!isTop())
      return;
    const t = e.target;
    if (t && !dialog.contains(t))
      focusFirst();
  };
  let pressedOnBackdrop = false;
  const onDown = (e) => {
    pressedOnBackdrop = e.target === backdrop;
  };
  const onClick = (e) => {
    const hit = e.target === backdrop && pressedOnBackdrop;
    pressedOnBackdrop = false;
    if (!hit || !isTop() || options.closeOnBackdrop === false)
      return;
    options.onClose();
  };
  doc.addEventListener("keydown", onKey, true);
  doc.addEventListener("focusin", onFocusIn, true);
  backdrop.addEventListener("mousedown", onDown);
  backdrop.addEventListener("click", onClick);
  let released = false;
  return () => {
    if (released)
      return;
    released = true;
    doc.removeEventListener("keydown", onKey, true);
    doc.removeEventListener("focusin", onFocusIn, true);
    backdrop.removeEventListener("mousedown", onDown);
    backdrop.removeEventListener("click", onClick);
    const i = stack.lastIndexOf(backdrop);
    if (i >= 0)
      stack.splice(i, 1);
    if (lock && stack.length === 0)
      doc.documentElement.classList.remove("af-modal-open");
    if (opener && typeof opener.focus === "function" && opener.isConnected !== false)
      opener.focus({ preventScroll: true });
  };
}

// dist/af_modal.js
function AfModal(props) {
  const autoId = useId().replace(/:/g, "");
  const id = props.id || `af-modal-${autoId}`;
  const backdropRef = useRef2(null);
  const onCloseRef = useRef2(props.onClose);
  onCloseRef.current = props.onClose;
  useEffect3(() => {
    if (!props.open || !backdropRef.current)
      return;
    return bindAfModal(backdropRef.current, {
      onClose: () => onCloseRef.current(),
      closeOnEscape: props.closeOnEscape !== false,
      closeOnBackdrop: props.closeOnBackdrop !== false,
      initialFocus: props.initialFocusRef ? props.initialFocusRef.current : null
    });
  }, [props.open]);
  if (!props.open)
    return null;
  const node = _jsx7("div", { className: "af-modal-backdrop", ref: backdropRef, children: _jsxs6("div", { className: `af-modal${props.size === "narrow" ? " af-modal--narrow" : props.size === "wide" ? " af-modal--wide" : ""}${props.className ? ` ${props.className}` : ""}`, id, role: "dialog", "aria-modal": "true", "aria-labelledby": `${id}-title`, "aria-describedby": props.describedBy, children: [_jsxs6("div", { className: "af-modal__header", children: [_jsx7("h2", { className: "af-modal__title", id: `${id}-title`, children: props.title }), _jsx7("button", { type: "button", className: "af-modal__close", "aria-label": props.closeLabel || "Close", onClick: () => onCloseRef.current(), children: _jsx7("span", { "aria-hidden": "true", children: "\xD7" }) })] }), _jsx7("div", { className: "af-modal__body", children: props.children }), props.footer !== void 0 || props.footerNote !== void 0 ? _jsxs6("div", { className: "af-modal__footer", children: [props.footerNote !== void 0 ? _jsx7("p", { className: "af-modal__footer-note", children: props.footerNote }) : null, props.footer] }) : null] }) });
  const usePortal = props.portal !== false && typeof document !== "undefined" && !!document.body;
  return usePortal ? createPortal(node, document.body) : node;
}

// dist/automations/AutomationEditForm.js
import { jsx as _jsx20, jsxs as _jsxs19, Fragment as _Fragment8 } from "react/jsx-runtime";
import { useEffect as useEffect9, useRef as useRef7, useState as useState8 } from "react";

// dist/af_segmented.js
import { jsx as _jsx8, jsxs as _jsxs7 } from "react/jsx-runtime";
var AF_SEGMENTED_MIN = 2;
var AF_SEGMENTED_MAX = 4;
function afSegmentedMove(enabled, current, key) {
  const n = enabled.length;
  const live = enabled.map((on, i) => on ? i : -1).filter((i) => i >= 0);
  if (!live.length)
    return null;
  if (key === "Home")
    return live[0];
  if (key === "End")
    return live[live.length - 1];
  const step = key === "ArrowRight" || key === "ArrowDown" ? 1 : key === "ArrowLeft" || key === "ArrowUp" ? -1 : 0;
  if (!step)
    return null;
  for (let k = 1; k <= n; k += 1) {
    const i = ((current + step * k) % n + n) % n;
    if (enabled[i])
      return i;
  }
  return null;
}
function afSegmentedTabStop(options, value, disabled = false) {
  const chosen = options.findIndex((o) => o.value === value && !o.disabled && !disabled);
  if (chosen >= 0)
    return chosen;
  return options.findIndex((o) => !o.disabled && !disabled);
}
function AfSegmented(props) {
  const { options, value, disabled = false } = props;
  if (options.length < AF_SEGMENTED_MIN || options.length > AF_SEGMENTED_MAX) {
    throw new Error(`AfSegmented takes ${AF_SEGMENTED_MIN} to ${AF_SEGMENTED_MAX} options, not ${options.length}: use a switch for yes/no, a select for more.`);
  }
  const stop = afSegmentedTabStop(options, value, disabled);
  const enabled = options.map((o) => !o.disabled && !disabled);
  const choose = (i) => {
    const o = options[i];
    if (!o || o.disabled || disabled)
      return;
    if (o.value !== value)
      props.onChange(o.value);
  };
  const onKeyDown = (e, i) => {
    const next = afSegmentedMove(enabled, i, e.key);
    if (next === null)
      return;
    e.preventDefault();
    choose(next);
    const group = e.currentTarget.parentElement;
    const target = group ? group.querySelectorAll('[role="radio"]')[next] ?? null : null;
    target?.focus();
  };
  const cls = ["af-seg", props.fill === false ? "" : "af-seg--fill", disabled ? "is-disabled" : "", props.className || ""].filter(Boolean).join(" ");
  return _jsx8("div", { className: cls, role: "radiogroup", "aria-label": props.ariaLabel, "aria-labelledby": props.labelledBy, "aria-disabled": disabled ? "true" : void 0, "data-action": props.action, "data-count": options.length, children: options.map((o, i) => {
    const checked = o.value === value;
    return _jsxs7("button", { type: "button", role: "radio", className: `af-seg__opt${checked ? " is-checked" : ""}`, "aria-checked": checked ? "true" : "false", tabIndex: i === stop ? 0 : -1, disabled: o.disabled || disabled, "data-value": o.value, onClick: () => choose(i), onKeyDown: (e) => onKeyDown(e, i), children: [o.icon ? _jsx8(Icon, { name: o.icon, size: 14, className: "af-seg__icon" }) : null, checked && !o.icon ? _jsx8(Icon, { name: "check", size: 13, className: "af-seg__check" }) : null, _jsx8("span", { className: "af-seg__label", children: o.label })] }, o.value);
  }) });
}

// dist/provider_model_picker.js
import { jsx as _jsx12, jsxs as _jsxs11, Fragment as _Fragment4 } from "react/jsx-runtime";
import { useEffect as useEffect5, useRef as useRef4, useState as useState3 } from "react";

// dist/provider_model_select.js
import { jsx as _jsx10, jsxs as _jsxs9 } from "react/jsx-runtime";

// dist/af_select.js
import { jsx as _jsx9, jsxs as _jsxs8, Fragment as _Fragment3 } from "react/jsx-runtime";
import React, { useCallback, useEffect as useEffect4, useId as useId2, useMemo, useRef as useRef3, useState as useState2 } from "react";
import { createPortal as createPortal2 } from "react-dom";
function cx(...parts) {
  return parts.filter(Boolean).join(" ");
}
function AfSelect({ value, options, placeholder = "Select\u2026", disabled = false, loading = false, searchable = true, searchPlaceholder = "Search\u2026", allowCustom = false, clearable = false, minPopoverWidth = 240, variant = "panel", className, triggerClassName, ariaLabel, id, includeValueOption = false, onOpen, customOptionLabel, validateCustomValue, onChange, renderOption, renderValue }) {
  const triggerRef = useRef3(null);
  const popoverRef = useRef3(null);
  const searchRef = useRef3(null);
  const onOpenRef = useRef3(onOpen);
  const reactId = useId2();
  const idBase = id || `af-select-${reactId.replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const listboxId = `${idBase}-listbox`;
  const [open, setOpen] = useState2(false);
  const [search, setSearch] = useState2("");
  const [highlightIdx, setHighlightIdx] = useState2(0);
  const [placement2, setPlacement] = useState2("bottom");
  const [pos, setPos] = useState2({ left: 0, top: 0, width: 0 });
  useEffect4(() => {
    onOpenRef.current = onOpen;
  }, [onOpen]);
  const effectiveOptions = useMemo(() => {
    if (!includeValueOption)
      return options;
    const clean = String(value ?? "").trim();
    if (!clean || options.some((o) => o.value === clean))
      return options;
    return [...options, { value: clean, label: clean }];
  }, [includeValueOption, options, value]);
  const selectedOpt = useMemo(() => {
    const v = String(value ?? "");
    return effectiveOptions.find((o) => o.value === v) || null;
  }, [effectiveOptions, value]);
  const selectedLabel = useMemo(() => {
    return selectedOpt?.label || String(value || "").trim() || "";
  }, [selectedOpt, value]);
  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q)
      return effectiveOptions;
    return effectiveOptions.filter((o) => o.label.toLowerCase().includes(q) || o.value.toLowerCase().includes(q));
  }, [effectiveOptions, search]);
  const customOption = useMemo(() => {
    if (!allowCustom)
      return null;
    const q = search.trim();
    if (!q)
      return null;
    const exists = effectiveOptions.some((o) => o.value === q);
    if (exists)
      return null;
    const reason = validateCustomValue?.(q, { options: effectiveOptions }) || "";
    return {
      value: q,
      label: customOptionLabel ? customOptionLabel(q) : `Use "${q}"`,
      disabled: Boolean(reason),
      reason
    };
  }, [allowCustom, customOptionLabel, effectiveOptions, search, validateCustomValue]);
  const visibleOptions = useMemo(() => {
    const base = customOption ? [customOption, ...filtered] : filtered;
    if (base.length > 0)
      return base;
    const clean = String(value ?? "").trim();
    if (loading && clean)
      return [{ value: clean, label: selectedLabel || clean }];
    return base;
  }, [customOption, filtered, loading, selectedLabel, value]);
  const recalcPosition = useCallback(() => {
    const el = triggerRef.current;
    if (!el)
      return;
    const rect = el.getBoundingClientRect();
    const width = Math.max(rect.width, minPopoverWidth);
    const left = Math.max(8, Math.min(rect.left, window.innerWidth - width - 8));
    const availableBelow = window.innerHeight - rect.bottom;
    const availableAbove = rect.top;
    const nextPlacement = availableBelow >= 220 || availableBelow >= availableAbove ? "bottom" : "top";
    setPlacement(nextPlacement);
    const top = nextPlacement === "bottom" ? rect.bottom + 6 : rect.top - 6;
    setPos({ left, top, width });
  }, [minPopoverWidth]);
  const close = useCallback(() => {
    setOpen(false);
    setSearch("");
  }, []);
  useEffect4(() => {
    if (open)
      onOpenRef.current?.();
  }, [open]);
  useEffect4(() => {
    if (!open)
      return;
    recalcPosition();
    const onResize = () => recalcPosition();
    window.addEventListener("resize", onResize);
    window.addEventListener("scroll", onResize, true);
    return () => {
      window.removeEventListener("resize", onResize);
      window.removeEventListener("scroll", onResize, true);
    };
  }, [open, recalcPosition]);
  useEffect4(() => {
    if (!open)
      return;
    const onDown = (e) => {
      const t = e.target;
      if (!t)
        return;
      if (triggerRef.current?.contains(t))
        return;
      if (popoverRef.current?.contains(t))
        return;
      close();
    };
    document.addEventListener("mousedown", onDown, true);
    return () => document.removeEventListener("mousedown", onDown, true);
  }, [open, close]);
  useEffect4(() => {
    if (!open)
      return;
    const idx = Math.max(0, visibleOptions.findIndex((o) => o.value === value));
    setHighlightIdx(idx === -1 ? 0 : idx);
    if (searchable) {
      setTimeout(() => searchRef.current?.focus(), 0);
    }
  }, [open, searchable, value, visibleOptions]);
  const pick = (v) => {
    const option = visibleOptions.find((o) => o.value === v);
    if (option?.disabled)
      return;
    onChange(v);
    close();
    triggerRef.current?.focus();
  };
  const onNavKeyDown = (e) => {
    if (e.key === "Escape") {
      e.preventDefault();
      close();
      triggerRef.current?.focus();
      return true;
    }
    if (e.key === "Tab") {
      close();
      triggerRef.current?.focus();
      return false;
    }
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setHighlightIdx((i) => Math.min(i + 1, Math.max(0, visibleOptions.length - 1)));
      return true;
    }
    if (e.key === "ArrowUp") {
      e.preventDefault();
      setHighlightIdx((i) => Math.max(i - 1, 0));
      return true;
    }
    if (e.key === "Home") {
      e.preventDefault();
      setHighlightIdx(0);
      return true;
    }
    if (e.key === "End") {
      e.preventDefault();
      setHighlightIdx(Math.max(0, visibleOptions.length - 1));
      return true;
    }
    if (e.key === "Enter") {
      e.preventDefault();
      const opt = visibleOptions[highlightIdx];
      if (opt)
        pick(opt.value);
      return true;
    }
    return false;
  };
  const onTriggerKeyDown = (e) => {
    if (disabled)
      return;
    if (open) {
      if (onNavKeyDown(e))
        return;
      if (e.key === " " && !searchable) {
        e.preventDefault();
        const opt = visibleOptions[highlightIdx];
        if (opt)
          pick(opt.value);
      }
      return;
    }
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      setOpen(true);
    } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      setOpen(true);
    }
  };
  const showValue = Boolean(String(value || "").trim());
  const triggerText = showValue ? selectedLabel : placeholder;
  const customError = customOption?.disabled ? customOption.reason || "Unavailable" : "";
  const activeDescendant = open && visibleOptions.length > 0 ? `${idBase}-opt-${highlightIdx}` : void 0;
  const defaultValueNode = _jsx9("span", { className: cx("af-select-value", !showValue && "af-select-value--placeholder"), children: loading && !showValue ? "Loading\u2026" : triggerText });
  const valueNode = renderValue ? renderValue(selectedOpt, String(value || "")) : defaultValueNode;
  return _jsxs8("span", { className: cx("af-select", variant === "pin" ? "af-select--pin" : "af-select--panel", className), children: [_jsxs8("button", { ref: triggerRef, id: idBase, type: "button", className: cx("af-select-trigger", clearable && showValue && "af-select-trigger--clearable", triggerClassName), disabled, onMouseDown: (e) => e.stopPropagation(), onClick: (e) => {
    e.stopPropagation();
    if (disabled)
      return;
    setOpen((x) => !x);
  }, onKeyDown: onTriggerKeyDown, role: searchable ? void 0 : "combobox", "aria-haspopup": "listbox", "aria-expanded": open, "aria-controls": open ? listboxId : void 0, "aria-activedescendant": !searchable ? activeDescendant : void 0, "aria-label": ariaLabel, children: [valueNode, _jsx9("span", { className: cx("af-select-caret", open && "af-select-caret--open"), children: "\u25BE" })] }), clearable && showValue ? _jsx9("button", { type: "button", className: "af-select-clear-btn", "aria-label": "Clear selection", disabled, onMouseDown: (e) => {
    e.preventDefault();
    e.stopPropagation();
  }, onClick: (e) => {
    e.preventDefault();
    e.stopPropagation();
    onChange("");
    close();
    triggerRef.current?.focus();
  }, title: "Clear", children: "\xD7" }) : null, open ? createPortal2(_jsxs8("div", { ref: popoverRef, className: cx("af-select-popover", placement2 === "top" && "af-select-popover--top"), style: { position: "fixed", left: `${pos.left}px`, top: `${pos.top}px`, width: `${pos.width}px` }, onMouseDown: (e) => e.stopPropagation(), onClick: (e) => e.stopPropagation(), onWheel: (e) => e.stopPropagation(), onKeyDown: onNavKeyDown, tabIndex: -1, children: [searchable ? _jsxs8("div", { className: "af-select-search", children: [_jsx9("input", { ref: searchRef, className: "af-select-search-input", value: search, onChange: (e) => setSearch(e.target.value), placeholder: searchPlaceholder, onKeyDown: onNavKeyDown, role: "combobox", "aria-expanded": true, "aria-controls": listboxId, "aria-activedescendant": activeDescendant, "aria-invalid": Boolean(customError), "aria-describedby": customError ? `${idBase}-custom-error` : void 0 }), customError ? _jsx9("div", { id: `${idBase}-custom-error`, className: "af-select-custom-error", role: "alert", children: customError }) : null] }) : null, _jsx9("div", { className: "af-select-options", role: "listbox", id: listboxId, "aria-label": ariaLabel, children: loading && visibleOptions.length === 0 ? _jsx9("div", { className: "af-select-empty", children: "Loading\u2026" }) : visibleOptions.length === 0 ? _jsx9("div", { className: "af-select-empty", children: "No results" }) : visibleOptions.map((o, i) => {
    const isSelected = o.value === value;
    const isHighlighted = i === highlightIdx;
    const group = String(o.group || "").trim();
    const prevGroup = i > 0 ? String(visibleOptions[i - 1]?.group || "").trim() : "";
    const showGroup = Boolean(group) && group !== prevGroup;
    return _jsxs8(React.Fragment, { children: [showGroup ? _jsx9("div", { className: "af-select-group", role: "presentation", children: group }) : null, _jsx9("div", { id: `${idBase}-opt-${i}`, role: "option", "aria-selected": isSelected, className: cx("af-select-option", isSelected && "af-select-option--selected", isHighlighted && "af-select-option--highlighted", o.disabled && "af-select-option--disabled"), title: o.disabled ? o.reason || "Unavailable" : void 0, onMouseEnter: () => setHighlightIdx(i), onMouseDown: (e) => {
      e.preventDefault();
      e.stopPropagation();
    }, onClick: () => pick(o.value), "aria-disabled": o.disabled ? true : void 0, children: renderOption ? renderOption(o, { selected: isSelected, highlighted: isHighlighted }) : _jsxs8(_Fragment3, { children: [_jsxs8("span", { className: "af-select-option-label", children: [_jsx9("span", { children: o.label }), o.reason ? _jsx9("small", { className: "af-select-option-reason", children: o.reason }) : null] }), isSelected ? _jsx9("span", { className: "af-select-check", children: "\u2713" }) : null] }) })] }, o.value);
  }) })] }), document.body) : null] });
}

// dist/provider_model_select.js
function normalize_provider_options(items) {
  const seen = /* @__PURE__ */ new Set();
  const out = [];
  for (const it of items || []) {
    if (!it || typeof it !== "object")
      continue;
    const name = String(it.name || "").trim();
    if (!name || seen.has(name))
      continue;
    seen.add(name);
    out.push({ name, display_name: typeof it.display_name === "string" ? it.display_name : void 0 });
  }
  out.sort((a, b) => a.name.localeCompare(b.name));
  return out;
}
function normalize_models(items) {
  const seen = /* @__PURE__ */ new Set();
  const out = [];
  for (const m of items || []) {
    const s = String(m || "").trim();
    if (!s || seen.has(s))
      continue;
    seen.add(s);
    out.push(s);
  }
  out.sort();
  return out;
}
var PINNED_FIELD_TEXT = "Provided by connected pin";
function ProviderModelSelect(props) {
  const disabled = props.disabled === true;
  const layout = props.layout || "stack";
  const allow_gateway_default = props.allowGatewayDefault !== false;
  const gateway_default_label = String(props.gatewayDefaultLabel || "(gateway default)");
  const default_provider_label = props.gatewayDefaultProviderLabel || gateway_default_label;
  const default_model_label = props.gatewayDefaultModelLabel || gateway_default_label;
  const provider_label = String(props.providerLabel || "Provider");
  const model_label = String(props.modelLabel || "Model");
  const provider_placeholder = String(props.providerPlaceholder || "(select)");
  const model_placeholder = String(props.modelPlaceholder || "(select)");
  const provider_value = String(props.provider || "").trim();
  const model_value = String(props.model || "").trim();
  const providers = normalize_provider_options(props.providers);
  const models = normalize_models(props.models);
  const savedOnly = typeof props.markSaved === "object" ? props.markSaved : null;
  const saved = (v, field, loading, error) => props.markSaved && !loading && !error && (!savedOnly || savedOnly[field] === v) ? `${v} ${props.savedSuffix || "(saved)"}` : v;
  const provider_disabled = disabled || Boolean(props.loadingProviders);
  const model_disabled = disabled || Boolean(props.loadingModels);
  const provider_options = [
    ...allow_gateway_default ? [{ value: "", label: default_provider_label }] : [],
    ...providers.map((p) => ({ value: p.name, label: p.display_name ? `${p.display_name} (${p.name})` : p.name })),
    ...props.markSaved && provider_value && !providers.some((p) => p.name === provider_value) ? [{ value: provider_value, label: saved(provider_value, "provider", props.loadingProviders, props.providerError) }] : []
  ];
  const model_options = [
    ...allow_gateway_default ? [{ value: "", label: default_model_label }] : [],
    ...models.map((m) => ({ value: m, label: props.modelDisplayNames?.[m] || m })),
    ...props.markSaved && model_value && !models.includes(model_value) ? [{ value: model_value, label: saved(model_value, "model", props.loadingModels, props.modelError) }] : []
  ];
  const pinned = (label, value) => _jsxs9("div", { className: "af-pmp__pinned", "data-pinned": label, children: [_jsx10("span", { className: "af-pmp__pinned-text", children: PINNED_FIELD_TEXT }), value ? _jsxs9("span", { className: "mono muted", children: [" \xB7 ", value] }) : null] });
  return _jsxs9("div", { className: props.className, style: layout === "row" ? { display: "flex", gap: "10px", flexWrap: "wrap", alignItems: "flex-start" } : { display: "flex", flexDirection: "column", gap: "10px" }, children: [_jsxs9("div", { style: layout === "row" ? { flex: "1 1 260px", minWidth: 240 } : void 0, children: [_jsx10("label", { children: provider_label }), props.providerPinned ? pinned("provider", provider_value) : _jsx10(AfSelect, { value: provider_value, options: provider_options, placeholder: allow_gateway_default ? default_provider_label : provider_placeholder, disabled: provider_disabled, loading: Boolean(props.loadingProviders), searchable: true, allowCustom: props.allowCustomProvider === true, clearable: allow_gateway_default, variant: "panel", triggerClassName: props.selectClassName, ariaLabel: provider_label, onChange: (next_provider) => props.onChange({ provider: String(next_provider || "").trim(), model: "" }) }), props.loadingProviders ? _jsx10("div", { className: "mono muted", style: { fontSize: "12px", marginTop: "6px" }, children: "Loading providers\u2026" }) : null, props.providerError ? _jsx10("div", { className: "mono", style: { color: "var(--error)", fontSize: "12px", marginTop: "6px" }, children: props.providerError }) : null] }), _jsxs9("div", { style: layout === "row" ? { flex: "1 1 260px", minWidth: 240 } : void 0, children: [_jsx10("label", { children: model_label }), props.modelPinned ? pinned("model", model_value) : _jsx10(AfSelect, { value: model_value, options: model_options, placeholder: allow_gateway_default ? default_model_label : model_placeholder, disabled: model_disabled, loading: Boolean(props.loadingModels), searchable: true, allowCustom: props.allowCustomModel === true, clearable: allow_gateway_default, variant: "panel", triggerClassName: props.selectClassName, ariaLabel: model_label, onChange: (next_model) => props.onChange({ provider: provider_value, model: String(next_model || "").trim() }) }), props.loadingModels ? _jsx10("div", { className: "mono muted", style: { fontSize: "12px", marginTop: "6px" }, children: "Loading models\u2026" }) : null, props.modelError ? _jsx10("div", { className: "mono", style: { color: "var(--error)", fontSize: "12px", marginTop: "6px" }, children: props.modelError }) : null] })] });
}

// dist/speculation_select.js
import { jsx as _jsx11, jsxs as _jsxs10 } from "react/jsx-runtime";

// dist/speculation_control.js
function normalizeSpeculationValue(value) {
  if (value === false || value && typeof value === "object" && value.mode === "off")
    return false;
  if (!value || typeof value !== "object")
    return void 0;
  const item = value;
  if (item.mode !== "native_mtp" || !Number.isInteger(item.num_draft_tokens) || Number(item.num_draft_tokens) < 1)
    return void 0;
  return { mode: "native_mtp", num_draft_tokens: Number(item.num_draft_tokens), require_acceleration: true };
}
function speculationCapability(payload) {
  const value = payload?.execution?.speculation;
  if (!value || typeof value.supported !== "boolean")
    return null;
  return {
    supported: value.supported,
    ready: typeof value.ready === "boolean" ? value.ready : null,
    reason: typeof value.reason === "string" ? value.reason : null,
    message: typeof value.message === "string" && value.message.trim() ? value.message : null,
    supported_depths: value.supported && Array.isArray(value.supported_depths) ? [...new Set(value.supported_depths.filter((n) => typeof n === "number" && Number.isInteger(n) && n > 0))] : [],
    default: Object.prototype.hasOwnProperty.call(value, "effective_default") ? value.effective_default : value.default,
    requires_reload: typeof value.requires_reload === "boolean" ? value.requires_reload : null
  };
}
function speculationSelection(value) {
  const normalized = normalizeSpeculationValue(value);
  return normalized === false ? "off" : normalized ? String(normalized.num_draft_tokens) : "";
}
function speculationFromSelection(value) {
  if (value === "off")
    return false;
  if (!/^\d+$/.test(value) || Number(value) < 1)
    return void 0;
  return { mode: "native_mtp", num_draft_tokens: Number(value), require_acceleration: true };
}

// dist/model_options.js
function reasoningFacts(payload) {
  const root = payload && typeof payload === "object" ? payload : {};
  const caps = root.capabilities && typeof root.capabilities === "object" ? root.capabilities : root;
  const values = caps.reasoning_levels || caps.thinking_levels;
  const levels = Array.isArray(values) ? [...new Set(values.filter((v) => typeof v === "string" && Boolean(v.trim())))] : [];
  if (!levels.length && caps.thinking_support === true && caps.thinking_control?.prompt_disable_token)
    levels.push("off", "auto");
  return { levels, support: typeof caps.thinking_support === "boolean" ? caps.thinking_support : void 0 };
}
function usableSpeculation(value, payload) {
  const normalized = normalizeSpeculationValue(value);
  if (normalized === void 0)
    return void 0;
  if (normalized === false)
    return false;
  const caps = speculationCapability(payload);
  if (!caps?.supported)
    return void 0;
  return caps.supported_depths.includes(normalized.num_draft_tokens) ? normalized : void 0;
}
function usableReasoning(value, payload) {
  const level = typeof value === "string" ? value.trim() : "";
  if (!level)
    return "";
  const facts = reasoningFacts(payload);
  if (facts.support === false)
    return "";
  if (facts.levels.length && !facts.levels.includes(level))
    return "";
  return level;
}
function clearUnusableModelOptions(value, payload) {
  let next = value;
  const reasoning = typeof value.reasoning === "string" ? value.reasoning.trim() : "";
  if (reasoning && !usableReasoning(reasoning, payload))
    next = { ...next, reasoning: "" };
  const held = normalizeSpeculationValue(value.speculation);
  if (held && speculationCapability(payload) && usableSpeculation(held, payload) === void 0)
    next = { ...next, speculation: void 0 };
  return next;
}
function resetModelOptions(value) {
  return { ...value, reasoning: "", speculation: void 0 };
}

// dist/speculation_select.js
var SPECULATION_UNKNOWN = "MTP is offered when the gateway confirms this model supports it.";
var SPECULATION_UNSUPPORTED = "This model does not support MTP.";
function SpeculationSelect(props) {
  const caps = speculationCapability(props.capabilities);
  const supported = caps?.supported === true;
  const selected = supported ? speculationSelection(usableSpeculation(props.value, props.capabilities)) : "";
  const advertised = supported ? caps.supported_depths.map(String) : [];
  const inherited = supported ? speculationSelection(caps?.default) : "";
  const inherit = props.inheritLabel || "Workflow / Gateway default";
  const inheritCaption = inherited ? `${inherit} (${inherited === "off" ? "Off" : `depth ${inherited}`})` : inherit;
  const note = props.error || (props.loading ? "Checking whether this model supports MTP\u2026" : !caps ? SPECULATION_UNKNOWN : !caps.supported ? caps.message || SPECULATION_UNSUPPORTED : caps.message || (caps.requires_reload ? "Model reload required before MTP can run." : caps.ready === false ? "MTP is supported but not ready on this instance." : caps.ready === null ? "MTP support verified; loaded-instance readiness is unknown." : ""));
  const detail = !props.error && !props.loading && caps?.reason ? caps.reason : "";
  return _jsxs10("div", { className: "af-pmp__speculation", "data-speculation": props.loading ? "loading" : supported ? "supported" : caps ? "unsupported" : "unknown", children: [_jsx11("label", { children: "MTP depth" }), _jsx11(AfSelect, { ariaLabel: "MTP depth", value: selected, placeholder: inheritCaption, disabled: props.disabled || props.loading || !supported, options: [
    { value: "", label: inheritCaption },
    ...supported ? [{ value: "off", label: "Off" }] : [],
    ...advertised.map((value) => ({ value, label: `Depth ${value}` }))
  ], onChange: (value) => props.onChange(speculationFromSelection(value)) }), note && !props.hideNote ? _jsxs10("div", { role: "status", className: "af-pmp__hint", children: [note, detail ? _jsxs10("details", { className: "af-pmp__details", children: [_jsx11("summary", { children: "Technical details" }), _jsx11("span", { children: detail })] }) : null] }) : null] });
}

// dist/gateway_paths.js
var GATEWAY_API_PATH = "api/gateway";
function gatewayApiPath(route) {
  const r = String(route || "");
  if (r.startsWith("/"))
    throw new Error(`gatewayApiPath takes a route relative to the gateway API, got ${JSON.stringify(r)}.`);
  return r ? `${GATEWAY_API_PATH}/${r}` : GATEWAY_API_PATH;
}
function joinBaseUrl(baseUrl, path) {
  const p = String(path || "");
  if (p.startsWith("/"))
    throw new Error(`joinBaseUrl takes a relative path, got ${JSON.stringify(p)}.`);
  let b = String(baseUrl ?? "");
  while (b.endsWith("/"))
    b = b.slice(0, -1);
  return b ? `${b}/${p}` : p;
}

// dist/gateway_models.js
function gatewayDefaultSummary(value) {
  if (!value)
    return "";
  const parts = [`${value.provider} / ${value.model}`];
  if (value.reasoning)
    parts.push(`reasoning ${value.reasoning}`);
  if (value.speculation === false)
    parts.push("MTP off");
  else if (value.speculation)
    parts.push(`MTP depth ${value.speculation.num_draft_tokens}`);
  return parts.join(" \xB7 ");
}
function gatewayDefaultLabel(value, label = "Gateway default") {
  const summary = gatewayDefaultSummary(value);
  return summary ? `${label} \xB7 ${summary}` : label;
}

// dist/provider_model_picker.js
var PICKER_REASONING_UNKNOWN = "The gateway does not say which reasoning levels this model supports.";
var PICKER_REASONING_OVERRIDE = "Set anyway";
var PICKER_DISCOVERY_UNAVAILABLE = "Reasoning and MTP choices appear when the gateway can describe the selected model.";
var PICKER_REASONING_UNAVAILABLE = "Reasoning choices appear when the gateway can describe the selected model.";
function ProviderModelPicker(props) {
  const disabled = props.disabled === true;
  const value = props.value || { provider: "", model: "" };
  const empty = !String(value.provider || "").trim() && !String(value.model || "").trim();
  const compact = props.layout === "compact";
  const pins = props.pinned || {};
  const pinnedRoute = Boolean(pins.provider || pins.model);
  const [custom, setCustom] = useState3(!empty);
  const showSelects = compact || pinnedRoute || !(empty && !custom);
  const isDefault = empty && (compact || pinnedRoute || !custom);
  const previousEmpty = useRef4(empty);
  useEffect5(() => {
    if (empty && !previousEmpty.current)
      setCustom(false);
    previousEmpty.current = empty;
  }, [empty]);
  const [providers, setProviders] = useState3([]);
  const [providersLoading, setProvidersLoading] = useState3(false);
  const [providersError, setProvidersError] = useState3("");
  const [modelsLoadedFor, setModelsLoadedFor] = useState3(null);
  const [models, setModels] = useState3([]);
  const [modelNames, setModelNames] = useState3({});
  const [modelsLoading, setModelsLoading] = useState3(false);
  const [modelsError, setModelsError] = useState3("");
  const fetchers = useRef4(props);
  fetchers.current = props;
  const [defaultState, setDefaultState] = useState3({ status: "idle", value: null, message: "" });
  const fetchDefault = props.fetchGatewayDefault;
  useEffect5(() => {
    if (!fetchDefault || disabled)
      return;
    let alive = true;
    const put = (next) => setDefaultState((prev) => JSON.stringify(prev) === JSON.stringify(next) ? prev : next);
    setDefaultState((prev) => prev.status === "idle" ? { ...prev, status: "loading" } : prev);
    void fetchDefault().then((d) => {
      if (!alive)
        return;
      if (!d)
        put({ status: "none", value: null, message: "" });
      else if (d.warnings?.length)
        put({ status: "unusable", value: d, message: d.warnings.join(" ") });
      else
        put({ status: "resolved", value: d, message: "" });
    }).catch((e) => {
      if (alive)
        put({ status: "error", value: null, message: String(e?.message || e) });
    });
    return () => {
      alive = false;
    };
  }, [fetchDefault, disabled]);
  const gatewayDefault = defaultState.status === "resolved" ? defaultState.value : null;
  const mountedRoute = useRef4({ provider: String(value.provider || "").trim(), model: String(value.model || "").trim() });
  useEffect5(() => {
    if (!showSelects || pins.provider || disabled)
      return;
    let alive = true;
    setProvidersLoading(true);
    void (async () => {
      try {
        const res = await fetchers.current.fetchProviders();
        if (!alive)
          return;
        setProviders(Array.isArray(res) ? res : []);
        setProvidersError("");
      } catch (e) {
        if (!alive)
          return;
        setProviders([]);
        const reason = String(e?.message || e);
        setProvidersError(fetchers.current.errorWords ? fetchers.current.errorWords.providers.replace("{reason}", reason) : `#FALLBACK provider discovery failed: ${reason}`);
      } finally {
        if (alive)
          setProvidersLoading(false);
      }
    })();
    return () => {
      alive = false;
    };
  }, [showSelects, pins.provider, disabled]);
  const providerName = String(value.provider || "").trim();
  useEffect5(() => {
    setModelsLoadedFor(null);
    if (!providerName || disabled || pins.model) {
      setModels([]);
      setModelsError("");
      setModelsLoading(false);
      return;
    }
    let alive = true;
    setModels([]);
    setModelsLoading(true);
    setModelsError("");
    void (async () => {
      try {
        const res = await fetchers.current.fetchModels(providerName);
        if (!alive)
          return;
        const ids = [];
        const labels = {};
        for (const item of Array.isArray(res) ? res : []) {
          const id = typeof item === "string" ? item : String(item?.id || "");
          if (!id)
            continue;
          ids.push(id);
          if (typeof item !== "string" && item?.label && item.label !== id)
            labels[id] = String(item.label);
        }
        setModels(ids);
        setModelNames(labels);
        setModelsLoadedFor(providerName);
      } catch (e) {
        if (!alive)
          return;
        setModels([]);
        const reason = String(e?.message || e);
        setModelsError(fetchers.current.errorWords ? fetchers.current.errorWords.models.replace("{reason}", reason) : `#FALLBACK model discovery failed: ${reason}`);
      } finally {
        if (alive)
          setModelsLoading(false);
      }
    })();
    return () => {
      alive = false;
    };
  }, [providerName, disabled, pins.model]);
  const modelName = String(value.model || "").trim();
  const savedRoute = mountedRoute.current;
  const savedUnavailable = Boolean(props.savedUnavailableText) && !disabled && !pins.provider && !pins.model && Boolean(savedRoute.provider && savedRoute.model) && providerName === savedRoute.provider && modelName === savedRoute.model && // An empty list is no evidence: some providers answer [] without an error when they are down or
  // have no key.
  modelsLoadedFor === providerName && !modelsLoading && !modelsError && models.length > 0 && !models.includes(modelName);
  const defaultLabel = props.defaultModeLabel || "Gateway default";
  const defaultLine = defaultState.status === "none" ? `${defaultLabel} \xB7 none configured` : gatewayDefaultLabel(gatewayDefault, defaultLabel);
  const customLabel = props.customModeLabel || "Custom";
  const discoveryDefault = props.effectiveDefault || (defaultState.value ? { provider: defaultState.value.provider, model: defaultState.value.model } : void 0);
  const effectiveProvider = providerName || discoveryDefault?.provider || "";
  const effectiveModel = modelName || (!providerName ? discoveryDefault?.model : "") || "";
  const [reasoning, setReasoning] = useState3({ levels: [], error: "", loading: false });
  const [overrideUnknown, setOverrideUnknown] = useState3(false);
  const latest = useRef4({ value, onChange: props.onChange, pins });
  latest.current = { value, onChange: props.onChange, pins };
  const hasCapabilities = Boolean(props.fetchModelCapabilities);
  const [capabilityPayload, setCapabilityPayload] = useState3();
  useEffect5(() => {
    let alive = true;
    setCapabilityPayload(void 0);
    setReasoning({
      levels: [],
      error: "",
      loading: hasCapabilities && Boolean(effectiveModel)
    });
    if (!hasCapabilities || !effectiveModel || disabled)
      return;
    void fetchers.current.fetchModelCapabilities(effectiveModel, effectiveProvider).then((payload) => {
      if (!alive)
        return;
      if (payload?.error)
        throw new Error(String(payload.error));
      setCapabilityPayload(payload);
      const { value: held, pins: heldPins } = latest.current;
      const cleared = clearUnusableModelOptions(held, payload);
      const next = {
        ...held,
        reasoning: heldPins.reasoning ? held.reasoning : cleared.reasoning,
        speculation: heldPins.speculation ? held.speculation : cleared.speculation
      };
      if (next.reasoning !== held.reasoning || next.speculation !== held.speculation)
        latest.current.onChange(next, { automatic: true });
      const { levels, support } = reasoningFacts(payload);
      setReasoning({ levels, support, error: "", loading: false });
    }).catch((error) => {
      if (alive)
        setReasoning({
          levels: [],
          error: String(error?.message || error),
          loading: false
        });
    });
    return () => {
      alive = false;
    };
  }, [effectiveProvider, effectiveModel, hasCapabilities, disabled]);
  useEffect5(() => setOverrideUnknown(false), [effectiveProvider, effectiveModel]);
  const inherit = props.inheritLabel || "Workflow / Gateway default";
  const reasoningInherit = isDefault && gatewayDefault?.reasoning ? `${inherit} (${gatewayDefault.reasoning})` : inherit;
  const showOptions = !isDefault || props.optionsInDefaultMode !== false;
  const ladder = props.reasoningLadder ? [...new Set(props.reasoningLadder.filter((v) => typeof v === "string" && v.trim()))] : null;
  const reasoningState = reasoning.loading ? "loading" : reasoning.support === false ? "unsupported" : reasoning.levels.length || reasoning.support === true ? "supported" : "unknown";
  const allowOverride = props.unknownReasoning === "allow-override" && Boolean(ladder?.length);
  const stored = String(value.reasoning || "").trim();
  const saved = reasoning.loading || reasoning.error || !hasCapabilities ? stored : usableReasoning(stored, capabilityPayload);
  let reasoningOptions = [];
  let reasoningLocked = false;
  if (!ladder) {
    reasoningOptions = reasoning.levels.map((level) => ({ value: level, label: level }));
  } else if (reasoningState === "supported" || reasoningState === "loading") {
    const advertised = reasoning.levels;
    const all = [...ladder, ...advertised.filter((l) => !ladder.includes(l))];
    reasoningOptions = all.map((level) => !advertised.length || advertised.includes(level) ? { value: level, label: level } : { value: level, label: level, disabled: true, reason: "This model does not advertise it" });
  } else if (reasoningState === "unknown" && allowOverride) {
    reasoningLocked = !overrideUnknown;
    reasoningOptions = ladder.map((level) => ({ value: level, label: level }));
  }
  if (saved && !reasoningOptions.some((o) => o.value === saved))
    reasoningOptions.push({ value: saved, label: `${saved} (saved)` });
  const showReasoning = (hasCapabilities || allowOverride) && (reasoningOptions.length > 0 || reasoningState === "unknown" && allowOverride);
  const modelOptions = _jsxs11(_Fragment4, { children: [showOptions && pins.reasoning ? _jsxs11("div", { className: "af-pmp__reasoning", children: [_jsx12("label", { children: props.reasoningLabel || "Reasoning effort" }), _jsx12("div", { className: "af-pmp__pinned", "data-pinned": "reasoning", children: PINNED_FIELD_TEXT })] }) : showOptions && showReasoning ? _jsxs11("div", { className: "af-pmp__reasoning", "data-reasoning-state": reasoningState, children: [_jsx12("label", { children: props.reasoningLabel || "Reasoning effort" }), _jsx12(AfSelect, { ariaLabel: props.reasoningLabel || "Reasoning effort", placeholder: reasoningInherit, value: saved, options: [{ value: "", label: reasoningInherit }, ...reasoningOptions], disabled: disabled || reasoning.loading || reasoningLocked, onChange: (next) => props.onChange({ ...value, reasoning: next }) }), reasoningState === "unknown" && allowOverride ? _jsxs11("div", { className: "af-pmp__hint", "data-reasoning-unknown": "", children: [PICKER_REASONING_UNKNOWN, " ", _jsxs11("label", { className: "af-pmp__override", children: [_jsx12("input", { type: "checkbox", checked: overrideUnknown, disabled, onChange: (e) => {
    setOverrideUnknown(e.target.checked);
    if (!e.target.checked && value.reasoning)
      props.onChange({ ...value, reasoning: "" });
  } }), " ", PICKER_REASONING_OVERRIDE] })] }) : null] }) : null, showOptions && props.enableSpeculation && pins.speculation ? _jsxs11("div", { className: "af-pmp__speculation", children: [_jsx12("label", { children: "MTP depth" }), _jsx12("div", { className: "af-pmp__pinned", "data-pinned": "speculation", children: PINNED_FIELD_TEXT })] }) : showOptions && props.enableSpeculation ? _jsx12(SpeculationSelect, { value: value.speculation, inheritLabel: inherit, onChange: (speculation) => props.onChange({ ...value, speculation }), capabilities: capabilityPayload, disabled, loading: reasoning.loading, hideNote: Boolean(reasoning.error) }) : null, showOptions && reasoning.error ? (
    // One plain sentence for the user; the gateway's own cause stays available
    // under Technical details (and in the console), never as the main text.
    _jsxs11("div", { role: "status", className: "af-pmp__hint", "data-discovery": "unavailable", children: [props.enableSpeculation ? PICKER_DISCOVERY_UNAVAILABLE : PICKER_REASONING_UNAVAILABLE, _jsxs11("details", { className: "af-pmp__details", children: [_jsx12("summary", { children: "Technical details" }), _jsx12("span", { children: reasoning.error })] })] })
  ) : null] });
  return _jsxs11("div", { className: `af-pmp${compact ? " af-pmp--compact" : ""}${props.className ? ` ${props.className}` : ""}`, "data-gateway-default": fetchDefault ? defaultState.status : void 0, children: [compact || pinnedRoute ? null : _jsxs11("div", { className: "af-pmp__seg", role: "tablist", "aria-label": "Provider mode", children: [_jsx12("button", { type: "button", role: "tab", "aria-selected": isDefault, className: `af-pmp__seg-btn${isDefault ? " is-active" : ""}`, onClick: () => {
    setCustom(false);
    props.onChange(resetModelOptions({ ...value, provider: "", model: "" }));
  }, disabled, title: defaultLine, "data-default-choice": "", children: defaultLine }), _jsx12("button", { type: "button", role: "tab", "aria-selected": !isDefault, className: `af-pmp__seg-btn${!isDefault ? " is-active" : ""}`, onClick: () => {
    setCustom(true);
  }, disabled, children: customLabel })] }), defaultState.status === "error" || defaultState.status === "unusable" ? _jsx12("div", { role: "status", className: "af-pmp__hint", "data-gateway-default-problem": defaultState.status, children: defaultState.status === "error" ? props.errorWords ? props.errorWords.default.replace("{reason}", defaultState.message) : `The gateway's default could not be read: ${defaultState.message}` : `Gateway warning: ${defaultState.message}` }) : null, !showSelects ? _jsx12("div", { className: "af-pmp__hint", children: props.defaultHint || "The gateway picks its configured default provider and model for this task." }) : _jsx12(ProviderModelSelect, { provider: providerName, model: modelName, providers, models, modelDisplayNames: modelNames, markSaved: mountedRoute.current, savedSuffix: savedUnavailable ? props.savedUnavailableSuffix : void 0, providerPinned: pins.provider, modelPinned: pins.model, disabled, loadingProviders: providersLoading, loadingModels: modelsLoading, providerError: providersError || void 0, modelError: modelsError || void 0, providerLabel: props.providerLabel, modelLabel: props.modelLabel, allowGatewayDefault: compact, gatewayDefaultLabel: compact ? defaultLine : void 0, gatewayDefaultProviderLabel: compact && discoveryDefault?.provider ? `${defaultLabel} \xB7 ${discoveryDefault.provider}` : void 0, gatewayDefaultModelLabel: compact && discoveryDefault?.model ? `${defaultLabel} \xB7 ${discoveryDefault.model}` : void 0, allowCustomProvider: props.allowCustom !== false, allowCustomModel: props.allowCustom !== false, onChange: (next) => next.provider === providerName && next.model === modelName ? void 0 : props.onChange(resetModelOptions({ ...value, provider: next.provider, model: next.model })) }), savedUnavailable ? _jsx12("div", { role: "status", className: "af-pmp__hint af-auto__warn", "data-saved-unavailable": "", children: props.savedUnavailableText }) : null, props.optionsDisclosure ? _jsxs11("details", { className: "af-pmp__options", children: [_jsxs11("summary", { children: [props.optionsLabel || "Reasoning & speed", saved ? ` \xB7 ${saved}` : ""] }), modelOptions] }) : modelOptions] });
}

// dist/tool_mode_editor.js
import { jsx as _jsx15, jsxs as _jsxs14, Fragment as _Fragment6 } from "react/jsx-runtime";
import React5, { useMemo as useMemo3, useState as useState5 } from "react";

// dist/af_settings_rows.js
import { jsx as _jsx13, jsxs as _jsxs12, Fragment as _Fragment5 } from "react/jsx-runtime";
import React3, { useId as useId3 } from "react";

// dist/af_tooltip.js
import React2, { useEffect as useEffect6 } from "react";

// dist/af_tooltip_core.js
var AF_TOOLTIP_DELAY_MS = 200;
var AF_TOOLTIP_ATTR = "data-af-tip";
var AF_TOOLTIP_CONTENT_ATTR = "data-af-tip-content";
function afTooltipText(content) {
  if (typeof content === "string")
    return content.trim();
  return [
    content.title,
    content.description,
    ...(content.facts || []).map((f) => `${f.label}: ${f.value}`),
    ...(content.sections || []).flatMap((s) => [s.label, ...s.items]),
    content.note
  ].filter(Boolean).join("\n");
}
function afTooltipAttributes(content) {
  const attrs = { [AF_TOOLTIP_ATTR]: afTooltipText(content) };
  if (typeof content !== "string")
    attrs[AF_TOOLTIP_CONTENT_ATTR] = JSON.stringify(content);
  return attrs;
}
function structured(value) {
  if (!value || typeof value !== "object")
    return false;
  const v = value;
  return typeof v.title === "string" && !!v.title.trim() && [v.description, v.note].every((x) => x === void 0 || typeof x === "string") && (v.facts === void 0 || Array.isArray(v.facts) && v.facts.every((f) => f && typeof f.label === "string" && typeof f.value === "string")) && (v.sections === void 0 || Array.isArray(v.sections) && v.sections.every((s) => s && typeof s.label === "string" && Array.isArray(s.items) && s.items.every((x) => typeof x === "string")));
}
function renderContent(doc, tip, content) {
  tip.textContent = "";
  tip.removeAttribute("data-structured");
  const add = (parent, tag, cls, text2) => {
    const node = doc.createElement(tag);
    node.className = cls;
    if (text2 !== void 0)
      node.textContent = text2;
    parent.appendChild(node);
    return node;
  };
  if (typeof content === "string") {
    const paragraphs = content.split(/\n+/).map((s) => s.trim()).filter(Boolean);
    if (paragraphs.length <= 1)
      tip.textContent = content;
    else
      for (const text2 of paragraphs)
        add(tip, "p", "af-tooltip__paragraph", text2);
    return;
  }
  tip.setAttribute("data-structured", "true");
  add(tip, "div", "af-tooltip__title", content.title);
  if (content.description)
    add(tip, "p", "af-tooltip__description", content.description);
  if (content.facts?.length) {
    const facts = add(tip, "dl", "af-tooltip__facts");
    for (const fact of content.facts) {
      const row = add(facts, "div", "af-tooltip__fact");
      add(row, "dt", "af-tooltip__label", fact.label);
      const val = add(row, "dd", "af-tooltip__value", fact.value);
      if (fact.tone && ["muted", "success", "warning", "danger"].includes(fact.tone))
        val.setAttribute("data-tone", fact.tone);
    }
  }
  for (const section of content.sections || []) {
    if (!section.items.length)
      continue;
    const group = add(tip, "div", "af-tooltip__section");
    if (section.label)
      add(group, "div", "af-tooltip__section-title", section.label);
    const list = add(group, "ul", "af-tooltip__list");
    for (const item of section.items)
      add(list, "li", "af-tooltip__item", item);
  }
  if (content.note)
    add(tip, "p", "af-tooltip__note", content.note);
}
function afTooltipPlacement(anchor, size, viewport, gap = 6, margin = 8) {
  let side = "top";
  let top = anchor.top - gap - size.height;
  if (top < margin) {
    const below = anchor.bottom + gap;
    if (below + size.height <= viewport.height - margin || viewport.height - anchor.bottom > anchor.top) {
      top = below;
      side = "bottom";
    }
  }
  const centre = (anchor.left + anchor.right) / 2;
  let left = centre - size.width / 2;
  left = Math.max(margin, Math.min(left, viewport.width - margin - size.width));
  top = Math.max(margin, Math.min(top, viewport.height - margin - size.height));
  return { top: Math.round(top), left: Math.round(left), side };
}
var tooltipSeq = 0;
function tipOf(el) {
  if (!el)
    return "";
  const raw = el.getAttribute(AF_TOOLTIP_CONTENT_ATTR);
  if (raw) {
    try {
      const value = JSON.parse(raw);
      if (structured(value))
        return value;
    } catch {
    }
    console.warn("#FALLBACK: invalid structured tooltip; using its plain-text fallback");
  }
  return String(el.getAttribute(AF_TOOLTIP_ATTR) || "").trim();
}
function anchorFrom(target, root) {
  const el = target;
  if (!el || typeof el.closest !== "function")
    return null;
  const a = el.closest(`[${AF_TOOLTIP_ATTR}]`);
  if (!a || !root.contains(a) || !afTooltipText(tipOf(a)))
    return null;
  return a;
}
function bindAfTooltips(root, options = {}) {
  if (!root)
    throw new Error("bindAfTooltips: a root (document or element) is required");
  const doc = root.nodeType === 9 ? root : root.ownerDocument;
  const win = doc.defaultView || globalThis;
  const delay = typeof options.delayMs === "number" && options.delayMs >= 0 ? options.delayMs : AF_TOOLTIP_DELAY_MS;
  tooltipSeq += 1;
  const tip = doc.createElement("div");
  tip.className = "af-tooltip";
  tip.setAttribute("role", "tooltip");
  const tipId = `af-tooltip-${tooltipSeq}`;
  tip.setAttribute("id", tipId);
  tip.hidden = true;
  (doc.body || doc.documentElement).appendChild(tip);
  let anchor = null;
  let pending = null;
  let showTimer = null;
  let hideTimer = null;
  let keyboard = false;
  let describedBefore = null;
  const MO = win.MutationObserver;
  let watch = null;
  const clearShow = () => {
    if (showTimer)
      clearTimeout(showTimer);
    showTimer = null;
    pending = null;
  };
  const clearHide = () => {
    if (hideTimer)
      clearTimeout(hideTimer);
    hideTimer = null;
  };
  const place = () => {
    if (!anchor)
      return;
    const r2 = anchor.getBoundingClientRect();
    const m = tip.getBoundingClientRect();
    const p = afTooltipPlacement(r2, { width: m.width, height: m.height }, { width: win.innerWidth, height: win.innerHeight });
    tip.style.top = `${p.top}px`;
    tip.style.left = `${p.left}px`;
    tip.setAttribute("data-side", p.side);
  };
  const hide = () => {
    clearShow();
    clearHide();
    if (!anchor)
      return;
    const described = String(anchor.getAttribute("aria-describedby") || "").split(/\s+/);
    if (described.includes(tipId)) {
      if (describedBefore)
        anchor.setAttribute("aria-describedby", describedBefore);
      else
        anchor.removeAttribute("aria-describedby");
    }
    describedBefore = null;
    watch?.disconnect();
    watch = null;
    anchor = null;
    tip.hidden = true;
    tip.textContent = "";
  };
  const show = (el) => {
    clearShow();
    clearHide();
    if (anchor && anchor !== el)
      hide();
    const content = tipOf(el);
    const text2 = afTooltipText(content);
    if (!text2 || el.isConnected === false)
      return;
    anchor = el;
    renderContent(doc, tip, content);
    tip.hidden = false;
    const aria = String(el.getAttribute("aria-label") || "").trim();
    if (aria !== text2) {
      const prev = el.getAttribute("aria-describedby");
      describedBefore = prev && prev !== tipId ? prev : null;
      el.setAttribute("aria-describedby", describedBefore ? `${describedBefore} ${tipId}` : tipId);
    }
    if (typeof MO === "function") {
      const observer = new MO(() => {
        if (anchor === el)
          hide();
      });
      observer.observe(el, { attributes: true, attributeFilter: [AF_TOOLTIP_ATTR, AF_TOOLTIP_CONTENT_ATTR] });
      watch = observer;
    }
    place();
  };
  const schedule = (el) => {
    clearHide();
    if (anchor === el)
      return;
    if (pending === el)
      return;
    clearShow();
    pending = el;
    showTimer = setTimeout(() => {
      const target = pending;
      showTimer = null;
      pending = null;
      if (target)
        show(target);
    }, delay);
  };
  const scheduleHide = () => {
    clearShow();
    if (!anchor)
      return;
    clearHide();
    hideTimer = setTimeout(hide, 100);
  };
  const isKeyboardFocus = (el) => {
    try {
      if (typeof el.matches === "function")
        return el.matches(":focus-visible");
    } catch {
    }
    return keyboard;
  };
  const onOver = (e) => {
    const pe = e;
    if (pe.pointerType === "touch")
      return;
    if (tip.contains(e.target)) {
      clearHide();
      return;
    }
    const a = anchorFrom(e.target, root);
    if (a)
      schedule(a);
  };
  const onOut = (e) => {
    const pe = e;
    const to = pe.relatedTarget || null;
    if (to && (tip.contains(to) || anchor && anchor.contains(to) || pending && pending.contains(to)))
      return;
    if (pending && !anchor) {
      clearShow();
      return;
    }
    if (anchor)
      scheduleHide();
  };
  const onTipOut = (e) => {
    const to = e.relatedTarget || null;
    if (to && (tip.contains(to) || anchor && anchor.contains(to)))
      return;
    scheduleHide();
  };
  const onFocusIn = (e) => {
    const a = anchorFrom(e.target, root);
    if (!a)
      return;
    if (isKeyboardFocus(a))
      schedule(a);
  };
  const onFocusOut = (e) => {
    const a = anchorFrom(e.target, root);
    if (a && (a === anchor || a === pending))
      hide();
  };
  const onPress = () => {
    keyboard = false;
    hide();
  };
  const onKey = (e) => {
    if (e.key === "Escape" || e.key === "Esc") {
      if (anchor) {
        e.preventDefault();
        hide();
      } else {
        clearShow();
      }
      return;
    }
    if (!e.metaKey && !e.ctrlKey && !e.altKey)
      keyboard = true;
  };
  const onScrollOrResize = (e) => {
    if (e.type === "scroll" && tip.contains(e.target))
      return;
    hide();
  };
  const r = root;
  r.addEventListener("pointerover", onOver);
  r.addEventListener("pointerout", onOut);
  r.addEventListener("focusin", onFocusIn);
  r.addEventListener("focusout", onFocusOut);
  tip.addEventListener("pointerover", onOver);
  tip.addEventListener("pointerout", onTipOut);
  doc.addEventListener("pointerdown", onPress, true);
  win.addEventListener("keydown", onKey, true);
  win.addEventListener("scroll", onScrollOrResize, true);
  win.addEventListener("resize", onScrollOrResize);
  let released = false;
  return () => {
    if (released)
      return;
    released = true;
    hide();
    r.removeEventListener("pointerover", onOver);
    r.removeEventListener("pointerout", onOut);
    r.removeEventListener("focusin", onFocusIn);
    r.removeEventListener("focusout", onFocusOut);
    tip.removeEventListener("pointerover", onOver);
    tip.removeEventListener("pointerout", onTipOut);
    doc.removeEventListener("pointerdown", onPress, true);
    win.removeEventListener("keydown", onKey, true);
    win.removeEventListener("scroll", onScrollOrResize, true);
    win.removeEventListener("resize", onScrollOrResize);
    if (tip.parentNode)
      tip.parentNode.removeChild(tip);
  };
}
var shared = /* @__PURE__ */ new WeakMap();
function acquireAfTooltips(doc) {
  let entry = shared.get(doc);
  if (!entry) {
    entry = { count: 0, release: bindAfTooltips(doc) };
    shared.set(doc, entry);
  }
  entry.count += 1;
  let done = false;
  return () => {
    if (done)
      return;
    done = true;
    const e = shared.get(doc);
    if (!e)
      return;
    e.count -= 1;
    if (e.count <= 0) {
      e.release();
      shared.delete(doc);
    }
  };
}

// dist/af_tooltip.js
function useAfTooltips() {
  useEffect6(() => {
    if (typeof document === "undefined")
      return;
    return acquireAfTooltips(document);
  }, []);
}
function AfTooltip(props) {
  useAfTooltips();
  const child = React2.Children.only(props.children);
  const text2 = afTooltipText(props.content);
  if (!text2)
    return child;
  return React2.cloneElement(child, afTooltipAttributes(props.content));
}

// dist/af_settings_rows.js
var AfCompactSettingsContext = React3.createContext(false);
function Help({ label, children }) {
  if (typeof children !== "string")
    return _jsx13("span", { className: "af-setting-row__help", children });
  return _jsx13(AfTooltip, { content: children, children: _jsx13("button", { type: "button", className: "af-settings-help", "aria-label": label, children: _jsx13(Icon, { name: "info", size: 16 }) }) });
}
function AfSettingRow(p) {
  const compact = React3.useContext(AfCompactSettingsContext);
  const Label = p.htmlFor ? "label" : "span";
  return _jsxs12("div", { className: `af-setting-row${p.stack || compact ? " af-setting-row--stack" : ""}${p.className ? ` ${p.className}` : ""}`, "data-setting": p.setting, children: [_jsxs12("div", { className: "af-setting-row__label", children: [_jsx13(Label, { className: "af-setting-row__name", ...p.htmlFor ? { htmlFor: p.htmlFor } : {}, children: p.label }), compact && p.help ? _jsx13(Help, { label: typeof p.label === "string" ? `About ${p.label}` : "More information", children: p.help }) : null, !compact && p.help ? _jsx13("span", { className: "af-setting-row__help", children: p.help }) : null] }), p.children !== void 0 || p.trailing ? _jsxs12("div", { className: "af-setting-row__control", children: [p.children, p.trailing ? _jsx13("span", { className: "af-setting-row__trailing", children: p.trailing }) : null] }) : null] });
}
function AfOverrideRow(p) {
  const compact = React3.useContext(AfCompactSettingsContext);
  const overridden = Boolean(p.overrideSummary);
  const editorId = useId3();
  const summary = overridden ? `${p.overrideSummary}${!compact && p.overrideOwner ? ` \u2014 ${p.overrideOwner}` : ""}` : `Gateway default${p.defaultSummary ? ` \xB7 ${p.defaultSummary}` : ""}`;
  if (compact)
    return _jsxs12("div", { className: "af-override af-override--compact", "data-setting": p.setting, "data-overridden": overridden ? "true" : "false", children: [_jsxs12("button", { type: "button", className: "af-override__toggle", "aria-label": `Change ${p.label}`, "aria-expanded": p.open, "aria-controls": editorId, disabled: p.disabled, onClick: p.onToggle, children: [_jsx13("span", { className: "af-setting-row__name", children: p.label }), _jsx13(Icon, { name: p.open ? "chevronDown" : "chevronRight", size: 16 }), _jsx13("span", { className: "af-override__summary", children: summary })] }), overridden && p.onReset ? _jsx13("button", { type: "button", className: "af-setting-btn af-setting-btn--quiet", "data-action": "use-default", disabled: p.disabled, onClick: p.onReset, children: "Use gateway default" }) : null, _jsx13("div", { className: "af-override__editor", id: editorId, hidden: !p.open, children: p.open ? p.children : null })] });
  return _jsxs12("div", { className: "af-override", "data-setting": p.setting, "data-overridden": overridden ? "true" : "false", children: [_jsx13(AfSettingRow, { label: p.label, help: p.help, trailing: _jsxs12(_Fragment5, { children: [_jsx13("button", { type: "button", className: "af-setting-btn", "data-action": "change", "aria-expanded": p.open, "aria-controls": editorId, disabled: p.disabled, onClick: p.onToggle, children: p.open ? "Done" : "Change" }), overridden && p.onReset ? _jsx13("button", { type: "button", className: "af-setting-btn af-setting-btn--quiet", "data-action": "use-default", disabled: p.disabled, onClick: p.onReset, children: "Use gateway default" }) : null] }), children: _jsx13("span", { className: "af-override__summary", title: summary, children: summary }) }), _jsx13("div", { className: "af-override__editor", id: editorId, hidden: !p.open, children: p.open ? p.children : null })] });
}

// dist/tool_policy_editor.js
import { jsx as _jsx14, jsxs as _jsxs13 } from "react/jsx-runtime";
import React4, { useMemo as useMemo2, useState as useState4 } from "react";
function describeToolMode(raw, override_label, override_detail) {
  const mode = String(raw || "").trim().toLowerCase();
  if (!mode && !override_label && !override_detail)
    return null;
  let info;
  if (mode === "approval" || mode === "local_approval" || mode === "local-approval") {
    info = { label: "APPROVAL", detail: "Safe tools auto-run; mutating tools ask for approval.", tone: "safe" };
  } else if (mode === "passthrough") {
    info = { label: "PASSTHROUGH", detail: "All tools require approval before execution.", tone: "warn" };
  } else if (mode === "delegated" || mode === "delegate" || mode === "job") {
    info = { label: "DELEGATED", detail: "Tool calls wait for external executors.", tone: "info" };
  } else if (mode === "local" || mode === "local_all" || mode === "local-all") {
    info = { label: "LOCAL", detail: "All tools run locally; client policy may still require approval.", tone: "danger" };
  } else {
    info = { label: "UNKNOWN", detail: "#FALLBACK: gateway tool mode not reported.", tone: "warn" };
  }
  if (override_label)
    info = { ...info, label: override_label };
  if (override_detail)
    info = { ...info, detail: override_detail };
  return info;
}

// dist/relative_time.js
var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
var MINUTE = 6e4;
var HOUR = 60 * MINUTE;
var DAY = 24 * HOUR;
function timeValueMs(ts) {
  if (ts === null || ts === void 0 || ts === "")
    return NaN;
  if (ts instanceof Date)
    return ts.getTime();
  if (typeof ts === "number")
    return Number.isFinite(ts) ? ts < 1e12 ? ts * 1e3 : ts : NaN;
  const text2 = String(ts).trim();
  if (/^\d+(\.\d+)?$/.test(text2))
    return timeValueMs(Number(text2));
  return Date.parse(text2);
}
function pad(n) {
  return n < 10 ? `0${n}` : String(n);
}
function formatExactTime(ts) {
  const ms = timeValueMs(ts);
  if (!Number.isFinite(ms))
    return "";
  const d = new Date(ms);
  return `${MONTHS[d.getMonth()]} ${d.getDate()}, ${d.getFullYear()}, ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

// dist/tool_plan.js
function normalizeToolMode(value, dialect) {
  const v = typeof value === "string" ? value.trim().toLowerCase() : "";
  if (v === "off" || v === "ask" || v === "auto")
    return v;
  if (v === "approve")
    return dialect === "entity" ? "ask" : dialect === "desktop" ? "auto" : void 0;
  if (v === "disabled" && dialect === "desktop")
    return "off";
  return void 0;
}
function layerMode(layer, name) {
  if (!layer || !Object.prototype.hasOwnProperty.call(layer, name))
    return void 0;
  return normalizeToolMode(layer[name]);
}
function resolveToolModes(catalog, layers = {}) {
  const out = {};
  for (const item of catalog) {
    if (!item.offered) {
      out[item.name] = { mode: "off", source: "gateway", inherited: "off" };
      continue;
    }
    const gateway = item.gatewayDefault;
    const app = layerMode(layers.app, item.name);
    const session = layerMode(layers.session, item.name);
    if (session !== void 0)
      out[item.name] = { mode: session, source: "session", inherited: app ?? gateway };
    else if (app !== void 0)
      out[item.name] = { mode: app, source: "app", inherited: gateway };
    else
      out[item.name] = { mode: gateway, source: "gateway", inherited: gateway };
  }
  return out;
}
function inheritedToolModes(catalog, layers, layer) {
  const below = resolveToolModes(catalog, layer === "app" ? {} : { app: layers.app });
  const out = {};
  for (const [name, r] of Object.entries(below))
    out[name] = r.mode;
  return out;
}
function setToolMode(layer, item, mode, inherited) {
  const next = { ...layer || {} };
  if (!item.offered) {
    delete next[item.name];
    return next;
  }
  if (mode === inherited)
    delete next[item.name];
  else
    next[item.name] = mode;
  return next;
}
var BULK_AUTO_MAX_RANK = 2;
function bulkAutoReaches(item) {
  return item.offered && (item.riskRank ?? 4) <= BULK_AUTO_MAX_RANK && item.modelControlledDestination !== true;
}
function setGroupToolMode(layer, items, mode, inherited) {
  let next = { ...layer || {} };
  const skipped = [];
  for (const item of items) {
    if (!item.offered)
      continue;
    if (mode === "auto" && !bulkAutoReaches(item)) {
      skipped.push(item.name);
      continue;
    }
    next = setToolMode(next, item, mode, inherited[item.name] ?? item.gatewayDefault);
  }
  return { layer: next, skipped };
}

// dist/session_tool_policy.js
function sessionPolicyClampedLines(policy) {
  return (policy?.clamped || []).map((c) => `Not covered: ${c.name}${c.selector && c.selector !== "tools" ? ` (${c.selector})` : ""} (${c.reason})`);
}

// dist/tool_mode_editor.js
var TOOL_MODE_LABELS = { off: "Off", ask: "Ask", auto: "Auto", on: "On" };
var TOOL_LAYER_RESET = {
  app: "Use the gateway's",
  session: "Use my defaults"
};
var TOOL_SESSION_OFF_HELP = "Off = denied for every run of this chat, automations included";
var TOOL_POLICY_SCOPE_UNSAID = "The gateway did not say where this policy applies";
var TOOL_LAYER_OWNER = { app: "this app", session: "this chat" };
var BULK_AUTO_CAP_SENTENCE = `Auto for a whole group reaches the tools that read or make changes (risk ${BULK_AUTO_MAX_RANK} or lower) and whose destination the assistant does not choose. Set the others to Auto one at a time.`;
function breakAtUnderscores(name) {
  const parts = name.split("_");
  return parts.map((part, i) => i < parts.length - 1 ? _jsxs14(React5.Fragment, { children: [part, "_", _jsx15("wbr", {})] }, i) : _jsx15(React5.Fragment, { children: part }, i));
}
function policySetLine(policy) {
  if (!policy)
    return "";
  const who = policy.set_by?.user_id || "";
  const client = policy.set_by?.client || "";
  const when = formatExactTime(policy.set_at);
  if (!who && !when)
    return "";
  return `Set${who ? ` by ${who}` : ""}${client ? ` (${client})` : ""}${when ? ` on ${when}` : ""}`;
}
function ToolModeEditor(props) {
  const labels = { ...TOOL_MODE_LABELS, ...props.labels || {} };
  const disabled = props.disabled === true;
  const compact = props.compact === true;
  const [showUnavailable, setShowUnavailable] = useState5(false);
  const [expanded, setExpanded] = useState5({});
  const allowList = props.allowListOnly === true;
  const value = props.value || {};
  const idPrefix = React5.useId();
  const [query, setQuery] = useState5("");
  const [openState, setOpenState] = useState5(false);
  const inheritedOf = (item) => item.offered ? props.inherited?.[item.name] ?? item.gatewayDefault : "off";
  const modeOf = (item) => {
    if (!item.offered)
      return "off";
    const own = value[item.name];
    return own === "off" || own === "ask" || own === "auto" ? own : inheritedOf(item);
  };
  const inheritedMap = useMemo3(() => {
    const out = {};
    for (const item of props.catalog)
      out[item.name] = inheritedOf(item);
    return out;
  }, [props.catalog, props.inherited]);
  const groups = useMemo3(() => {
    const q = query.trim().toLowerCase();
    const by = /* @__PURE__ */ new Map();
    for (const item of props.catalog) {
      if (q && ![item.name, item.description || "", item.toolset].some((s) => s.toLowerCase().includes(q)))
        continue;
      const list = by.get(item.toolset) || [];
      list.push(item);
      by.set(item.toolset, list);
    }
    return [...by.entries()].sort(([a], [b]) => a === "other" ? 1 : b === "other" ? -1 : a.localeCompare(b)).map(([toolset, items]) => ({
      toolset,
      items: [...items].sort((a, b) => a.offered === b.offered ? a.name.localeCompare(b.name) : a.offered ? -1 : 1)
    }));
  }, [props.catalog, query]);
  const write = (next) => {
    if (!disabled)
      props.onChange(next);
  };
  const onTarget = (item) => {
    const inh = inheritedOf(item);
    return inh !== "off" ? inh : item.gatewayDefault !== "off" ? item.gatewayDefault : "ask";
  };
  const setRow = (item, mode) => write(setToolMode(value, item, mode, inheritedOf(item)));
  const setGroup = (items, mode) => {
    if (mode === "on") {
      let next = value;
      for (const item of items)
        if (item.offered && modeOf(item) === "off")
          next = setToolMode(next, item, onTarget(item), inheritedOf(item));
      write(next);
      return;
    }
    write(setGroupToolMode(value, items, mode, inheritedMap).layer);
  };
  const offered = props.catalog.filter((t) => t.offered);
  const counts = { auto: 0, ask: 0 };
  for (const t of offered) {
    const m = modeOf(t);
    if (m === "auto")
      counts.auto += 1;
    else if (m === "ask")
      counts.ask += 1;
  }
  const enabledCount = counts.auto + counts.ask;
  const overridesRow = (item) => {
    if (!item.offered || !Object.prototype.hasOwnProperty.call(value, item.name))
      return false;
    const own = value[item.name];
    return (own === "off" || own === "ask" || own === "auto") && own !== inheritedOf(item);
  };
  const changed = props.catalog.filter(overridesRow).map((t) => t.name);
  const banner = describeToolMode(props.toolMode, props.toolModeLabel, props.toolModeDetail);
  const scope = props.scope ?? props.policy?.scope ?? null;
  const rowModes = allowList ? ["off", "on"] : ["off", "ask", "auto"];
  const modeLabel = (m) => labels[m];
  const editor = _jsxs14("div", { className: `af-tool-modes${compact ? " af-tool-modes--compact" : ""}${props.className ? ` ${props.className}` : ""}`, "data-layer": props.layer, "data-allowlist": allowList ? "true" : void 0, children: [banner ? _jsxs14("div", { className: `af-tool-policy__mode is-${banner.tone}`, children: [_jsx15("div", { className: "af-tool-policy__mode-badge", children: "Tool mode" }), _jsx15("div", { className: "af-tool-policy__mode-value", children: banner.label }), _jsx15("div", { className: "af-tool-policy__mode-detail", children: banner.detail })] }) : null, props.note && !compact ? _jsx15("div", { className: "af-tool-policy__note", children: props.note }) : null, props.warnings?.length ? _jsx15("div", { className: "af-tool-modes__warnings", role: "status", "data-catalog-warnings": "", children: props.warnings.map((w, i) => _jsxs14("div", { children: ["Gateway warning: ", w] }, i)) }) : null, _jsxs14("div", { className: "af-tool-modes__top", children: [_jsx15("input", {
    type: "search",
    className: "af-tool-modes__search",
    placeholder: "Search tools",
    "aria-label": "Search tools",
    value: query,
    onChange: (e) => {
      setQuery(e.target.value);
      setExpanded({});
    },
    // Escape with a search typed clears it and goes no further (an enclosing form or dialog
    // never closes on it); on an empty box it is left to the page.
    onKeyDown: (e) => {
      if (e.key !== "Escape" || !query)
        return;
      e.preventDefault();
      e.stopPropagation();
      setQuery("");
      setExpanded({});
    }
  }), compact ? _jsx15(AfTooltip, { content: [props.note, props.savedWhere, props.storage?.where].filter(Boolean).join(" "), children: _jsx15("button", { type: "button", className: "af-settings-help", "aria-label": "About tool permissions", children: _jsx15(Icon, { name: "info", size: 16 }) }) }) : null, _jsx15("span", { className: "af-tool-modes__count", "data-tool-count": "", children: allowList ? `${enabledCount} of ${offered.length} tools on` : `${enabledCount} of ${offered.length} tools on \xB7 ${counts.auto} run without asking \xB7 ${counts.ask} ask first` }), props.onReset && Object.keys(value).length ? _jsx15("button", { type: "button", className: "af-setting-btn af-setting-btn--quiet", "data-action": "reset-layer", disabled, onClick: props.onReset, children: TOOL_LAYER_RESET[props.layer] }) : null, !compact && props.storage ? _jsx15("span", { className: "af-tool-modes__saved", "data-storage": props.storage.kind, children: props.storage.where }) : !compact && props.savedWhere ? _jsx15("span", { className: "af-tool-modes__saved", children: props.savedWhere }) : null] }), props.storage?.note ? _jsx15("div", { className: "af-tool-modes__warnings", role: "status", "data-storage-note": props.storage.kind, children: props.storage.note }) : null, props.layer === "session" && props.storage?.kind === "gateway" ? _jsx15("div", { className: "af-tool-modes__policy", "data-session-off-help": "", children: TOOL_SESSION_OFF_HELP }) : null, props.storage?.kind === "gateway" || props.policy ? _jsx15("div", { className: "af-tool-modes__policy", "data-policy-scope": scope ? "served" : "unsaid", children: scope ? _jsxs14(_Fragment6, { children: [scope.approve ? _jsxs14("div", { children: ["Approve applies to: ", scope.approve] }) : null, scope.deny ? _jsxs14("div", { children: ["Deny applies to: ", scope.deny] }) : null] }) : TOOL_POLICY_SCOPE_UNSAID }) : null, props.policy ? _jsxs14("div", { className: "af-tool-modes__policy", "data-session-policy": props.policy.revision, children: [policySetLine(props.policy) ? _jsx15("div", { "data-policy-set": "", children: policySetLine(props.policy) }) : null, sessionPolicyClampedLines(props.policy).map((line, i) => _jsx15("div", { "data-policy-clamped": "", children: line }, i))] }) : null, !props.catalog.length ? _jsx15("div", { className: "af-tool-policy__empty", children: "The gateway offers no tools." }) : null, props.catalog.length && !groups.length ? _jsx15("div", { className: "af-tool-policy__empty", children: "No tools match the search." }) : null, groups.map((group) => {
    const categoryItems = compact ? props.catalog.filter((t) => t.toolset === group.toolset) : group.items;
    const live = categoryItems.filter((t) => t.offered);
    const modes = new Set(live.map((t) => allowList ? modeOf(t) === "off" ? "off" : "on" : modeOf(t)));
    const uniform = modes.size === 1 ? [...modes][0] : void 0;
    const capped = !allowList ? live.filter((t) => !bulkAutoReaches(t)) : [];
    const open2 = !compact || (expanded[group.toolset] ?? Boolean(query.trim()));
    const regionId = `${idPrefix}-${encodeURIComponent(group.toolset)}`;
    const groupName = _jsxs14(_Fragment6, { children: [_jsx15("span", { className: "af-tool-modes__group-name", children: compact ? group.toolset.replace(/[_-]/g, " ") : group.toolset }), compact ? _jsx15("span", { className: "af-tool-modes__group-count", children: live.length }) : null] });
    return _jsxs14("section", { className: "af-tool-modes__group", "data-toolset": group.toolset, hidden: compact && !query.trim() && !showUnavailable && !live.length, children: [_jsxs14("div", { className: "af-tool-modes__group-head", children: [compact ? _jsxs14("button", { type: "button", className: "af-tool-modes__toggle", "aria-label": `${open2 ? "Hide" : "Show"} ${group.toolset} tools`, "aria-expanded": open2, "aria-controls": regionId, onClick: () => setExpanded((x) => ({ ...x, [group.toolset]: !open2 })), children: [_jsx15(Icon, { name: open2 ? "chevronDown" : "chevronRight", size: 14 }), groupName] }) : groupName, live.length ? _jsx15("span", { className: "af-tool-modes__group-state", "data-group-state": uniform ?? "mixed", children: uniform ? modeLabel(uniform) : "Mixed" }) : null, _jsx15("div", { className: "af-tool-modes__seg", role: "group", "aria-label": `All ${group.toolset} tools`, children: rowModes.map((m) => _jsx15("button", { type: "button", className: `af-tool-modes__seg-btn${uniform === m ? " is-active" : ""}`, "aria-pressed": uniform === m, "data-group-mode": `${group.toolset}:${m}`, disabled: disabled || !live.length || m === "auto" && capped.length === live.length, title: !compact && m === "auto" && capped.length ? BULK_AUTO_CAP_SENTENCE : void 0, onClick: () => setGroup(categoryItems, m), children: modeLabel(m) }, m)) }), compact && capped.length ? _jsx15(AfTooltip, { content: BULK_AUTO_CAP_SENTENCE, children: _jsx15("button", { type: "button", className: "af-settings-help", "aria-label": `About Auto for ${group.toolset}`, children: _jsx15(Icon, { name: "info", size: 15 }) }) }) : null] }), _jsxs14("div", { id: regionId, hidden: !open2, className: "af-tool-modes__items", children: [!compact && capped.length ? _jsxs14("div", { className: "af-tool-modes__cap", "data-bulk-cap": group.toolset, children: [BULK_AUTO_CAP_SENTENCE, " ", capped.length === 1 ? "1 tool here stays" : `${capped.length} tools here stay`, " as it is: ", capped.map((t) => t.name).join(", "), "."] }) : null, group.items.map((item) => {
      const mode = modeOf(item);
      const shown = allowList && mode !== "off" ? "on" : mode;
      const overrides = overridesRow(item);
      const inh = inheritedOf(item);
      return _jsxs14("div", { className: `af-tool-mode-row${item.offered ? "" : " is-unavailable"}`, "data-tool": item.name, "data-mode": mode, "data-overridden": overrides ? "true" : "false", children: [_jsxs14("div", { className: "af-tool-mode-row__meta", children: [_jsxs14("div", { className: "af-tool-row__title", children: [_jsx15("span", { className: "af-tool-row__name", children: breakAtUnderscores(item.name) }), item.riskTier ? _jsx15("span", { className: "af-tool-row__badge", "data-risk": item.riskRank ?? "", title: item.riskRank !== void 0 ? `Risk ${item.riskRank}` : void 0, children: item.riskTier }) : null, overrides ? _jsxs14("span", { className: "af-tool-mode-row__default", "data-default-chip": item.name, title: props.layer === "app" || inh === item.gatewayDefault ? "The gateway's default" : "Your default for this app", children: ["Default: ", allowList ? inh === "off" ? labels.off : labels.on : modeLabel(inh)] }) : null] }), item.state ? _jsx15("div", { className: "af-tool-row__state-line", children: _jsx15(AfTooltip, { content: item.state.tooltip || "", children: _jsx15("span", { className: `af-tool-row__state${item.state.tone ? ` is-${item.state.tone}` : ""}`, "data-tool-state": item.name, tabIndex: item.state.tooltip ? 0 : void 0, "aria-label": item.state.tooltip ? `${item.state.label}. ${item.state.tooltip}` : void 0, children: item.state.label }) }) }) : null, !compact && item.description ? _jsx15("div", { className: "af-tool-row__desc", children: item.description }) : null, !compact && item.whenToUse ? _jsx15("div", { className: "af-tool-row__hint", children: item.whenToUse }) : null, !compact && item.offered && item.defaultUnserved ? _jsx15("div", { className: "af-tool-mode-row__why", "data-default-unserved": item.name, children: "The gateway did not say whether this tool asks first; Ask is assumed." }) : null, !compact && !item.offered ? _jsx15("div", { className: "af-tool-mode-row__why", "data-why-disabled": item.name, children: item.whyDisabled ? `Not offered by the gateway: ${item.whyDisabled}` : "Not offered by the gateway." }) : null] }), compact ? _jsx15(AfTooltip, { content: { title: item.name, description: [item.description, item.whenToUse, item.state?.tooltip, !item.offered ? item.whyDisabled || "Not offered by the gateway." : "", item.riskTier ? `Risk: ${item.riskTier}.` : ""].filter(Boolean).join(" ") }, children: _jsx15("button", { type: "button", className: "af-settings-help", "aria-label": `About ${item.name}`, children: _jsx15(Icon, { name: "info", size: 16 }) }) }) : null, _jsx15("div", { className: "af-tool-modes__seg", role: "group", "aria-label": `Mode for ${item.name}`, children: rowModes.map((m) => _jsx15("button", { type: "button", className: `af-tool-modes__seg-btn${shown === m ? " is-active" : ""}`, "aria-pressed": shown === m, "data-tool-mode": `${item.name}:${m}`, disabled: disabled || !item.offered, onClick: () => setRow(item, m === "on" ? onTarget(item) : m), children: modeLabel(m) }, m)) })] }, item.name);
    })] })] }, group.toolset);
  }), compact && !query.trim() && groups.some((g) => !g.items.some((t) => t.offered)) ? _jsx15("button", { type: "button", className: "af-setting-btn af-setting-btn--quiet", "aria-expanded": showUnavailable, onClick: () => setShowUnavailable((v) => !v), children: showUnavailable ? "Hide unavailable tools" : "Unavailable tools" }) : null] });
  if (props.rowLabel === void 0)
    return editor;
  const belowDiffers = props.layer === "session" && offered.some((t) => inheritedOf(t) !== t.gatewayDefault);
  const overrideSummary = changed.length ? `${changed.length} tool${changed.length === 1 ? "" : "s"} changed` : belowDiffers ? "Your defaults" : "";
  const owner = changed.length ? TOOL_LAYER_OWNER[props.layer] : TOOL_LAYER_OWNER.app;
  const open = props.open ?? openState;
  return _jsx15(AfOverrideRow, { label: props.rowLabel, help: props.rowHelp, defaultSummary: allowList ? `${enabledCount} of ${offered.length} tools on` : `${enabledCount} tools on, ${counts.auto} without asking`, overrideSummary, overrideOwner: owner, open, onToggle: props.onToggle ?? (() => setOpenState((v) => !v)), disabled, setting: `tools-${props.layer}`, children: editor });
}

// dist/automations/tool_selection.js
function automationToolSelection(input) {
  const runtime = input?._runtime;
  const ceiling = Array.isArray(runtime?.allowed_tools) ? runtime.allowed_tools : null;
  const tools = Array.isArray(input?.tools) ? input.tools : ceiling;
  return Array.isArray(tools) ? tools.filter((t) => typeof t === "string" && (!ceiling || ceiling.includes(t))) : null;
}
function withAutomationTools(input, tools) {
  const next = { ...input };
  const runtime = input._runtime && typeof input._runtime === "object" ? { ...input._runtime } : {};
  if (tools === null) {
    delete next.tools;
    delete runtime.allowed_tools;
  } else {
    next.tools = [...tools];
    runtime.allowed_tools = [...tools];
  }
  if (Object.keys(runtime).length)
    next._runtime = runtime;
  else
    delete next._runtime;
  return next;
}

// dist/automations/automation_tool_choice.js
var names = (v) => Array.isArray(v) ? [...new Set(v.filter((x) => typeof x === "string" && x.trim() !== "").map((x) => x.trim()))].sort() : [];
function namedToolPolicyOf(definition) {
  const raw = definition?.policy?.tool_policy;
  if (!raw || typeof raw !== "object" || Array.isArray(raw))
    return null;
  const p = raw;
  return { auto_approve_tools: names(p.auto_approve_tools), require_approval_tools: names(p.require_approval_tools) };
}
function automationToolModes(catalog, definition, all) {
  const list = automationToolSelection(definition.target.input_data);
  const named = namedToolPolicyOf(definition);
  const out = {};
  for (const t of catalog) {
    if (!t.offered || list && !list.includes(t.name))
      out[t.name] = "off";
    else if (named)
      out[t.name] = named.auto_approve_tools.includes(t.name) && !named.require_approval_tools.includes(t.name) ? "auto" : "ask";
    else
      out[t.name] = all ?? definition.policy.tool_approval;
  }
  return out;
}
function namedToolPolicyFromModes(modes) {
  const pick = (m) => Object.keys(modes).filter((k) => modes[k] === m).sort();
  return { auto_approve_tools: pick("auto"), require_approval_tools: pick("ask") };
}
function toolsOnOf(modes) {
  return Object.keys(modes).filter((k) => modes[k] === "auto" || modes[k] === "ask").sort();
}
var sameModes = (a, b) => Object.keys(a).length === Object.keys(b).length && Object.keys(a).every((k) => a[k] === b[k]);
function perToolRevise(modes, prefill, initial) {
  if (sameModes(modes, prefill))
    return { toolApproval: initial.toolApproval, tools: initial.tools };
  const toolPolicy = namedToolPolicyFromModes(modes);
  const on = toolsOnOf(modes);
  const onBefore = toolsOnOf(prefill);
  return {
    toolPolicy,
    toolApproval: toolPolicy.require_approval_tools.length ? "ask" : "auto",
    // An automation without a tool list runs its flow's own tools, which no host can read: a per-tool
    // choice then REPLACES them with this selection (the form says so), never a silent widening of a
    // list that was kept.
    tools: initial.tools !== null && JSON.stringify(on) === JSON.stringify(onBefore) ? initial.tools : on
  };
}

// dist/automations/automation_workflow_picker.js
import { jsx as _jsx17, jsxs as _jsxs16 } from "react/jsx-runtime";

// dist/workflow_picker.js
import { jsx as _jsx16, jsxs as _jsxs15 } from "react/jsx-runtime";
import { useCallback as useCallback2, useEffect as useEffect7, useId as useId4, useMemo as useMemo4, useRef as useRef5, useState as useState6 } from "react";

// dist/automations/trigger_words.js
var TRIGGER_WORDS_TEXT = {
  manual: "By hand",
  schedule: "On a schedule",
  something: "When something arrives",
  listening: "Listening",
  main_mailbox: "your main mailbox"
};
function connectionKind(sourceId) {
  const s = String(sourceId || "");
  if (s.startsWith("feed"))
    return "feed";
  if (s.startsWith("webhook"))
    return "webhook";
  return "other";
}
function connectionSentence(label, sourceId) {
  const kind = connectionKind(sourceId);
  if (kind === "feed")
    return `When ${label} has a new item`;
  if (kind === "webhook")
    return `When ${label} is called`;
  return `When ${label} sends something`;
}
function triggerConnectionId(trigger) {
  if (!trigger)
    return "";
  const config = trigger.config ?? {};
  const cid = typeof config.connection_id === "string" ? config.connection_id : typeof trigger.connection_id === "string" ? trigger.connection_id : "";
  return cid.trim();
}
function isEventTrigger(trigger) {
  if (!trigger)
    return false;
  const source = String(trigger.source_id || "");
  if (source === "schedule" || source === "manual" || !source)
    return false;
  return true;
}
function mailboxName(account, mailboxes) {
  const raw = typeof account === "string" ? account.trim() : "";
  const id = !raw || raw === "self" ? "default" : raw;
  const box = (mailboxes ?? []).find((m) => m.account_id === id) ?? (id === "default" ? (mailboxes ?? []).find((m) => m.primary) : void 0);
  if (box?.address)
    return box.address;
  return id === "default" ? TRIGGER_WORDS_TEXT.main_mailbox : id;
}
function connectionOf(trigger, connections) {
  const cid = triggerConnectionId(trigger);
  if (!cid)
    return null;
  return (connections ?? []).find((c) => c.connection_id === cid) ?? null;
}
function triggerSourceName(trigger, connections, mailboxes) {
  if (!trigger || !isEventTrigger(trigger))
    return "";
  const source = String(trigger.source_id || "");
  if (source.startsWith("email"))
    return mailboxName(trigger.config?.account, mailboxes);
  const conn = connectionOf(trigger, connections);
  if (conn?.label)
    return conn.label;
  const kind = connectionKind(source);
  return kind === "feed" ? "A feed" : kind === "webhook" ? "A webhook" : "A connection";
}
function triggerWords(trigger, connections, mailboxes, served) {
  const servedText = typeof served?.trigger_text === "string" ? served.trigger_text.trim() : "";
  if (servedText)
    return servedText;
  if (!trigger)
    return "";
  const source = String(trigger.source_id || "");
  if (source === "schedule") {
    const text2 = served?.schedule_rule_text;
    return typeof text2 === "string" && text2.trim() ? text2.trim() : TRIGGER_WORDS_TEXT.schedule;
  }
  if (source === "manual")
    return TRIGGER_WORDS_TEXT.manual;
  if (source.startsWith("email"))
    return `When mail arrives in ${mailboxName(trigger.config?.account, mailboxes)}`;
  const cid = triggerConnectionId(trigger);
  if (cid) {
    const conn = connectionOf(trigger, connections);
    const kind = connectionKind(source);
    const label = conn?.label || (kind === "feed" ? "a feed" : kind === "webhook" ? "a webhook" : "a connection");
    return connectionSentence(label, source);
  }
  return TRIGGER_WORDS_TEXT.something;
}
var MONTHS2 = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
function zoned(ms, timeZone) {
  const d = new Date(ms);
  const day = new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" }).format(d);
  const clock = new Intl.DateTimeFormat("en-GB", { timeZone, hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(d);
  const [, mm, dd] = day.split("-");
  const label = `${Number(dd)} ${MONTHS2[Number(mm) - 1] ?? mm}`;
  return { day, clock, label };
}
function validZone(timeZone) {
  const z = typeof timeZone === "string" ? timeZone.trim() : "";
  if (!z)
    return null;
  try {
    new Intl.DateTimeFormat("en-GB", { timeZone: z });
    return z;
  } catch {
    return null;
  }
}
function whenWords(iso, opts = {}) {
  if (!iso)
    return "";
  const t = Date.parse(iso);
  if (Number.isNaN(t))
    return "";
  const zone = validZone(opts.timeZone);
  const tz = zone ?? "UTC";
  const suffix = zone ? "" : " UTC";
  const now = opts.nowMs ?? Date.now();
  const at = zoned(t, tz);
  const today = zoned(now, tz).day;
  const yesterday = zoned(now - 864e5, tz).day;
  if (at.day === today)
    return `${opts.style === "day" ? "today " : ""}${at.clock}${suffix}`;
  if (at.day === yesterday)
    return `yesterday ${at.clock}${suffix}`;
  return `${at.label} ${at.clock}${suffix}`;
}
function str2(v) {
  return typeof v === "string" ? v.trim() : "";
}
function quoted(s) {
  return s ? `: \u201C${s}\u201D` : "";
}
function plural(n, one, many) {
  return `${n} ${n === 1 ? one : many}`;
}
function occurrenceEventCard(event, ctx = {}) {
  if (!event || typeof event !== "object" || Array.isArray(event))
    return null;
  const e = event;
  const type = str2(e.type);
  const m = /^abstract\.(.+)\.v(\d+)$/.exec(type);
  const source_id = m ? m[1] : "";
  if (!source_id || source_id === "schedule" || source_id === "manual")
    return null;
  const data = e.data && typeof e.data === "object" && !Array.isArray(e.data) ? e.data : {};
  const at = whenWords(str2(e.time), { timeZone: ctx.timeZone, nowMs: ctx.nowMs });
  let source = "";
  let what = "";
  if (source_id.startsWith("email")) {
    const messages = Array.isArray(data.messages) ? data.messages : [];
    const n = typeof data.count === "number" ? data.count : messages.length;
    if (!n)
      return null;
    source = mailboxName(ctx.trigger?.config?.account, ctx.mailboxes);
    what = `${plural(n, "new message", "new messages")}${quoted(str2(messages[0]?.subject))}`;
  } else {
    const events = Array.isArray(data.events) ? data.events : [];
    const n = typeof data.count === "number" ? data.count : events.length;
    if (!n)
      return null;
    const first = events[0] && typeof events[0] === "object" ? events[0] : {};
    const firstData = first.data && typeof first.data === "object" && !Array.isArray(first.data) ? first.data : {};
    const cid = str2(data.connection_id) || str2(e.connectionid);
    const binding = { source_id, config: { connection_id: cid } };
    const conn = connectionOf(cid ? binding : ctx.trigger, ctx.connections);
    const kind = connectionKind(source_id);
    source = conn?.label || triggerSourceName(cid ? binding : ctx.trigger ?? binding, ctx.connections, ctx.mailboxes);
    const isTest = (ev) => !!ev && typeof ev === "object" && ev.data?.test === true;
    if (events.length && events.every(isTest))
      what = n === 1 ? "Test event" : `${n} test events`;
    else if (kind === "webhook")
      what = `${plural(n, "call", "calls")}${quoted(str2(first.subject))}`;
    else if (kind === "feed")
      what = `${plural(n, "new item", "new items")}${quoted(str2(firstData.title) || str2(first.subject))}`;
    else
      what = `${plural(n, "new event", "new events")}${quoted(str2(first.subject))}`;
  }
  return { source, what, at, text: [source, what, at].filter(Boolean).join(" \xB7 ") };
}

// dist/workflow_picker_core.js
var WORKFLOW_PICKER_DEFAULT = "@default";
var WORKFLOW_PICKER_EMPTY = "No workflows available for this app \u2014 ask your admin.";
var WORKFLOW_PICKER_GROUP_LABELS = {
  shared: "Shared",
  mine: "Mine"
};
var WorkflowPickerContractError = class extends Error {
  constructor(message) {
    super(message);
    this.name = "WorkflowPickerContractError";
  }
};
function executableWorkflowsPath(interfaceId, options = {}) {
  const id = String(interfaceId || "").trim();
  if (!id)
    throw new Error("executableWorkflowsPath needs the interface the app runs (e.g. abstractcode.agent.v1).");
  return `bundles?executable_for=${encodeURIComponent(id)}${options.allVersions ? "&all_versions=true" : ""}`;
}
function allWorkflowsPath(options = {}) {
  return options.allVersions ? "bundles?all_versions=true" : "bundles";
}
function workflowPickerPath(interfaceId, options = {}) {
  return interfaceId === null ? allWorkflowsPath(options) : executableWorkflowsPath(interfaceId, options);
}
function record(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value) ? value : void 0;
}
function text(value) {
  return typeof value === "string" ? value.trim() : "";
}
var UPDATE = "update the gateway";
function defaultFrom(body, interfaceId) {
  const defaults = record(body.default_agent_workflows);
  if (!defaults)
    return { status: "unavailable", reason: "the gateway does not report a default workflow" };
  const row = record(defaults[interfaceId]);
  if (!row) {
    const why = text(record(record(body.default_agent_workflows_unavailable)?.[interfaceId])?.reason);
    return { status: "unavailable", reason: why || `no default workflow for ${interfaceId}` };
  }
  const bundleId = text(row.bundle_id);
  const flowId = text(row.flow_id);
  if (!bundleId || !flowId)
    return { status: "unavailable", reason: "the gateway's default workflow is missing its bundle or flow" };
  const bundleVersion = text(row.bundle_version);
  return {
    status: "ok",
    name: text(row.name) || flowId,
    bundleId,
    bundleVersion,
    flowId,
    workflowId: text(row.workflow_id) || `${bundleId}${bundleVersion ? `@${bundleVersion}` : ""}:${flowId}`
  };
}
function parseWorkflowListing(envelope, interfaceId, options = {}) {
  const body = record(envelope);
  if (!body)
    throw new WorkflowPickerContractError("The gateway's workflow list is not a JSON object.");
  const echoed = text(body.executable_for);
  if (interfaceId === null) {
    if (echoed)
      throw new WorkflowPickerContractError(`Asked for every workflow, the gateway listed only ${echoed}.`);
  } else if (echoed !== interfaceId)
    throw new WorkflowPickerContractError(echoed ? `The gateway listed workflows for ${echoed}, not ${interfaceId}.` : `This gateway does not filter workflows per app (no executable_for in its answer): ${UPDATE}.`);
  if (!Array.isArray(body.items))
    throw new WorkflowPickerContractError("The gateway's workflow list has no items.");
  const entries = [];
  for (const raw of body.items) {
    const item = record(raw);
    const bundleId = text(item?.bundle_id);
    if (!item || !bundleId)
      throw new WorkflowPickerContractError("The gateway listed a workflow without a bundle id.");
    const owner = record(item.owner);
    const kind = text(owner?.kind);
    if (kind !== "gateway" && kind !== "user")
      throw new WorkflowPickerContractError(`The gateway did not say who owns ${bundleId} (owner missing): ${UPDATE}.`);
    if (typeof item.shipped !== "boolean")
      throw new WorkflowPickerContractError(`The gateway did not say whether ${bundleId} ships with it (shipped missing): ${UPDATE}.`);
    const bundleVersion = text(item.bundle_version);
    const entrypoints = Array.isArray(item.entrypoints) ? item.entrypoints : [];
    for (const rawEp of entrypoints) {
      const ep = record(rawEp);
      const flowId = text(ep?.flow_id);
      if (!ep || !flowId)
        continue;
      const interfaces = Array.isArray(ep.interfaces) ? ep.interfaces.map(text).filter(Boolean) : [];
      const automationTrigger = triggerOf(record(item.automation_defaults)?.[flowId]);
      const triggerable = ep.triggerable === true || !!automationTrigger;
      if (interfaceId === null) {
        if (!interfaces.length && !triggerable)
          continue;
      } else if (!interfaces.includes(interfaceId))
        throw new WorkflowPickerContractError(`The gateway offered ${bundleId}:${flowId}, which does not declare ${interfaceId}: ${UPDATE}.`);
      entries.push({
        value: text(ep.workflow_id) || `${bundleId}${bundleVersion ? `@${bundleVersion}` : ""}:${flowId}`,
        bundleId,
        bundleVersion,
        flowId,
        name: text(ep.name) || text(record(item.metadata)?.name) || bundleId,
        description: text(ep.description) || text(item.description),
        registryScope: text(item.registry_scope) || "private",
        group: kind === "user" ? "mine" : "shared",
        shipped: item.shipped,
        interfaces,
        ...interfaceId === null ? { showInterfaces: true } : {},
        ...automationTrigger ? { automationTrigger } : {},
        ...triggerable ? { triggerable: true } : {}
      });
    }
  }
  const defaultInterface = options.defaultInterface ?? interfaceId;
  return {
    interfaceId,
    entries,
    gatewayDefault: defaultInterface ? defaultFrom(body, defaultInterface) : { status: "unavailable", reason: "no interface named for the gateway default" }
  };
}
function workflowPickerGroups(entries) {
  const order = (a, b) => a.name.localeCompare(b.name) || b.bundleVersion.localeCompare(a.bundleVersion, void 0, { numeric: true }) || a.value.localeCompare(b.value);
  return ["shared", "mine"].map((id) => ({ id, label: WORKFLOW_PICKER_GROUP_LABELS[id], entries: entries.filter((e) => e.group === id).sort(order) })).filter((g) => g.entries.length > 0);
}
var WORKFLOW_INTERFACE_LABELS = {
  "abstractcode.agent.v1": "Code agent",
  "abstractassistant.agent.v1": "Assistant",
  "abstractcode.coding.v1": "Coding",
  tools: "tools",
  event: "event",
  chat: "chat"
};
function workflowInterfaceLabel(interfaceId) {
  return WORKFLOW_INTERFACE_LABELS[interfaceId] ?? interfaceId;
}
function workflowEntryDetail(entry, _all = []) {
  const version = entry.bundleVersion ? `@${entry.bundleVersion}` : "";
  if (!entry.showInterfaces)
    return version;
  if (!entry.interfaces.length && entry.automationTrigger)
    return [triggerWords(entry.automationTrigger), version].filter(Boolean).join(" \xB7 ");
  const labels = [...new Set(entry.interfaces.map(workflowInterfaceLabel))].join(", ");
  return [labels, version].filter(Boolean).join(" \xB7 ");
}
function triggerOf(raw) {
  const t = record(record(raw)?.trigger);
  const source_id = text(t?.source_id);
  if (!t || !source_id || typeof t.source_version !== "number")
    return void 0;
  const config = record(t.config) ?? {};
  const cid = text(t.connection_id);
  return { source_id, source_version: t.source_version, config, ...cid ? { connection_id: cid } : {} };
}
function workflowEntryTitle(entry) {
  return entry.value;
}
function gatewayDefaultDetail(state) {
  if (!state)
    return "";
  if (state.status === "unavailable")
    return state.reason;
  return `${state.name}${state.bundleVersion ? ` @${state.bundleVersion}` : ""}`;
}
function workflowPickerNextIndex(key, current, count) {
  if (count <= 0)
    return null;
  if (key === "ArrowDown")
    return current < 0 ? 0 : Math.min(count - 1, current + 1);
  if (key === "ArrowUp")
    return current < 0 ? count - 1 : Math.max(0, current - 1);
  if (key === "Home")
    return 0;
  if (key === "End")
    return count - 1;
  return null;
}
function workflowPickerRows(data, showDefault = true) {
  const entries = data?.entries ?? [];
  const out = [];
  if (showDefault)
    out.push({ key: "default", value: WORKFLOW_PICKER_DEFAULT, name: "Gateway default", detail: gatewayDefaultDetail(data?.gatewayDefault ?? null), group: null, entry: null });
  for (const g of workflowPickerGroups(entries))
    for (const e of g.entries)
      out.push({ key: e.value, value: e.value, name: e.name, detail: workflowEntryDetail(e, entries), title: workflowEntryTitle(e), group: g.id, entry: e });
  return out;
}

// dist/workflow_picker.js
async function defaultRequest(baseUrl, path, signal) {
  const res = await fetch(joinBaseUrl(baseUrl, gatewayApiPath(path)), {
    credentials: "include",
    headers: { Accept: "application/json" },
    signal
  });
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    const message = body?.detail?.message || body?.message || (typeof body?.detail === "string" ? body.detail : "");
    throw new Error(message || `The gateway answered ${res.status}.`);
  }
  return body;
}
function errorText(reason) {
  const r = reason;
  return String(r?.detail?.message || r?.message || r || "The workflow list could not be loaded.");
}
function useExecutableWorkflows(options) {
  const { interfaceId, defaultInterface, allVersions = false, enabled = true, gatewayBaseUrl, reloadKey } = options;
  const requestRef = useRef5(options.request);
  requestRef.current = options.request;
  const [tick, setTick] = useState6(0);
  const [state, setState] = useState6({ status: "idle", data: null, error: "" });
  useEffect7(() => {
    if (!enabled) {
      setState({ status: "idle", data: null, error: "" });
      return;
    }
    const abort = new AbortController();
    setState((s) => ({ ...s, status: "loading", error: "" }));
    const path = workflowPickerPath(interfaceId, { allVersions });
    const run = requestRef.current ? requestRef.current(path, { signal: abort.signal }) : defaultRequest(gatewayBaseUrl, path, abort.signal);
    run.then((body) => {
      if (abort.signal.aborted)
        return;
      setState({ status: "ready", data: parseWorkflowListing(body, interfaceId, { defaultInterface }), error: "" });
    }).catch((reason) => {
      if (abort.signal.aborted)
        return;
      setState({ status: "error", data: null, error: errorText(reason) });
    });
    return () => abort.abort();
  }, [interfaceId, defaultInterface, allVersions, enabled, gatewayBaseUrl, reloadKey, tick]);
  const reload = useCallback2(() => setTick((t) => t + 1), []);
  return { ...state, reload };
}
function placement(trigger) {
  if (!trigger || typeof window === "undefined")
    return {};
  const r = trigger.getBoundingClientRect();
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const width = Math.min(Math.max(r.width, 300), 440, vw - 32);
  const left = Math.max(16, Math.min(r.left, vw - 16 - width));
  const below = vh - r.bottom - 16;
  if (below >= 220 || below >= r.top)
    return { position: "fixed", left, width, top: r.bottom + 4, maxHeight: Math.max(160, below) };
  return { position: "fixed", left, width, bottom: vh - r.top + 4, maxHeight: Math.max(160, r.top - 16) };
}
function cx2(...parts) {
  return parts.filter(Boolean).join(" ");
}
function WorkflowPicker(props) {
  const own = useExecutableWorkflows({
    interfaceId: props.interfaceId,
    defaultInterface: props.defaultInterface,
    request: props.request,
    gatewayBaseUrl: props.gatewayBaseUrl,
    allVersions: props.allVersions,
    enabled: props.workflows ? false : props.enabled !== false
  });
  const list = props.workflows ?? own;
  const showDefault = props.showDefault !== false && (props.interfaceId !== null || Boolean(props.defaultInterface));
  const baseId = useId4().replace(/:/g, "");
  const listId = `${baseId}-list`;
  const [open, setOpen] = useState6(false);
  const [highlight, setHighlight] = useState6(-1);
  const rootRef = useRef5(null);
  const triggerRef = useRef5(null);
  const [place, setPlace] = useState6({});
  const entryDetail = props.entryDetail;
  const rows = useMemo4(() => workflowPickerRows(list.data, showDefault).map((r) => {
    const d = r.entry && entryDetail ? entryDetail(r.entry) : null;
    return d ? { ...r, detail: d } : r;
  }), [list.data, showDefault, entryDetail]);
  const current = rows.find((r) => r.value === props.value);
  const shown = current ? { name: current.name, detail: current.detail } : props.currentLabel ? { name: props.currentLabel.name, detail: props.currentLabel.detail || "" } : list.status === "loading" ? { name: "Loading flows\u2026", detail: "" } : { name: props.value === WORKFLOW_PICKER_DEFAULT ? "Gateway default" : "Choose a flow", detail: "" };
  const reason = String(props.unavailableReason || "").trim();
  const actionable = !reason && list.status === "ready";
  const close = useCallback2(() => {
    setOpen(false);
    setHighlight(-1);
  }, []);
  const openList = useCallback2(() => {
    if (!actionable)
      return;
    setPlace(placement(triggerRef.current));
    setOpen(true);
    const i = rows.findIndex((r) => r.value === props.value);
    setHighlight(i >= 0 ? i : 0);
  }, [actionable, rows, props.value]);
  const choose = useCallback2((row) => {
    close();
    if (row.value !== props.value)
      props.onChange(row.value, row.entry);
    triggerRef.current?.focus();
  }, [close, props]);
  useEffect7(() => {
    if (!open)
      return;
    const onDown = (ev) => {
      if (rootRef.current && !rootRef.current.contains(ev.target))
        close();
    };
    const onResize = () => close();
    document.addEventListener("mousedown", onDown);
    document.addEventListener("touchstart", onDown);
    window.addEventListener("resize", onResize);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("touchstart", onDown);
      window.removeEventListener("resize", onResize);
    };
  }, [open, close]);
  useEffect7(() => {
    if (!open || highlight < 0)
      return;
    const el = typeof document !== "undefined" ? document.getElementById(`${baseId}-opt-${highlight}`) : null;
    el?.scrollIntoView?.({ block: "nearest" });
  }, [open, highlight, baseId]);
  const onKeyDown = (ev) => {
    if (!open) {
      if (["Enter", " ", "ArrowDown", "ArrowUp"].includes(ev.key)) {
        ev.preventDefault();
        openList();
      }
      return;
    }
    if (ev.key === "Escape") {
      ev.preventDefault();
      close();
      return;
    }
    if (ev.key === "Tab") {
      close();
      return;
    }
    if (ev.key === "Enter" || ev.key === " ") {
      ev.preventDefault();
      if (highlight >= 0 && rows[highlight])
        choose(rows[highlight]);
      return;
    }
    const next = workflowPickerNextIndex(ev.key, highlight, rows.length);
    if (next !== null) {
      ev.preventDefault();
      setHighlight(next);
    }
  };
  return _jsxs15("div", { ref: rootRef, className: cx2("af-workflow-picker", props.className), "data-interface": props.interfaceId ?? "any", children: [_jsxs15("button", { ref: triggerRef, id: props.id, type: "button", role: "combobox", className: "af-workflow-picker__trigger", "aria-label": props.ariaLabel || "Workflow", "aria-describedby": `${baseId}-value`, "aria-haspopup": "listbox", "aria-expanded": open, "aria-controls": listId, "aria-activedescendant": open && highlight >= 0 ? `${baseId}-opt-${highlight}` : void 0, "aria-disabled": actionable ? void 0 : true, title: reason || void 0, onClick: () => open ? close() : openList(), onKeyDown, children: [_jsxs15("span", { className: "af-workflow-picker__value", id: `${baseId}-value`, children: [_jsx16("span", { className: "af-workflow-picker__name", children: shown.name }), shown.detail ? _jsx16("span", { className: "af-workflow-picker__detail", children: shown.detail }) : null] }), _jsx16("span", { className: "af-workflow-picker__caret", "aria-hidden": "true" })] }), open ? _jsx16(WorkflowPickerListbox, { id: listId, idBase: baseId, rows, value: props.value, highlight, ariaLabel: props.ariaLabel || "Workflow", style: place, onHighlight: setHighlight, onChoose: choose }) : null, list.status === "error" ? _jsx16("span", { className: "af-workflow-picker__error", role: "alert", children: list.error }) : list.status === "ready" && rows.every((r) => !r.entry) && !showDefault ? _jsx16("span", { className: "af-workflow-picker__empty", role: "status", children: WORKFLOW_PICKER_EMPTY }) : null] });
}
function WorkflowPickerListbox(props) {
  const option = (row, index) => _jsxs15("div", { id: `${props.idBase}-opt-${index}`, role: "option", "aria-selected": row.value === props.value, "data-value": row.value, title: row.title, className: cx2("af-workflow-picker__option", index === props.highlight && "af-workflow-picker__option--highlighted", row.value === props.value && "af-workflow-picker__option--selected"), onMouseEnter: () => props.onHighlight(index), onMouseDown: (ev) => ev.preventDefault(), onClick: () => props.onChoose(row), children: [_jsx16("span", { className: "af-workflow-picker__name", children: row.name }), row.detail ? _jsx16("span", { className: "af-workflow-picker__detail", children: row.detail }) : null] }, row.key);
  const indexed = props.rows.map((row, index) => ({ row, index }));
  const defaults = indexed.filter((x) => x.row.group === null);
  const groups = ["shared", "mine"].map((g) => ({ g, items: indexed.filter((x) => x.row.group === g) })).filter((x) => x.items.length > 0);
  return _jsxs15("div", { id: props.id, role: "listbox", "aria-label": props.ariaLabel, className: "af-workflow-picker__list", style: props.style, children: [defaults.map((x) => option(x.row, x.index)), groups.map(({ g, items }) => _jsxs15("div", { role: "group", "aria-labelledby": `${props.idBase}-g-${g}`, "data-group": g, children: [_jsx16("div", { id: `${props.idBase}-g-${g}`, className: "af-workflow-picker__group", role: "presentation", children: WORKFLOW_PICKER_GROUP_LABELS[g] }), items.map((x) => option(x.row, x.index))] }, g)), groups.length === 0 ? _jsx16("p", { className: "af-workflow-picker__empty", children: WORKFLOW_PICKER_EMPTY }) : null] });
}

// dist/automations/target_selection.js
function retargetAutomationInput(input) {
  const keys = ["prompt", "tools", "provider", "model", "temperature", "seed", "max_iterations", "max_in_tokens", "system", "_limits"];
  const out = {};
  for (const key of keys)
    if (key in input)
      out[key] = input[key];
  const runtime = input._runtime;
  if (runtime && typeof runtime === "object") {
    const next = {};
    for (const key of ["allowed_tools", "provider", "model", "thinking", "speculation", "stream"])
      if (key in runtime)
        next[key] = runtime[key];
    if (Object.keys(next).length)
      out._runtime = next;
  }
  return out;
}
function automationTargetValue(target) {
  return target.flow_id === "@default" ? "@default" : `${"bundle_ref" in target ? target.bundle_ref : ""}:${target.flow_id}`;
}

// dist/automations/automation_workflow_picker.js
function AutomationWorkflowPicker(props) {
  const value = automationTargetValue(props.target);
  const name = flowNameOf(value, props.options);
  return _jsxs16("div", { className: "af-auto__field", children: [_jsx17("span", { children: "Flow" }), _jsx17(WorkflowPicker, { ...props.options, ariaLabel: "Automation flow", value, currentLabel: { name: props.currentSuffix ? `${name} ${props.currentSuffix}` : name }, onChange: (next, entry) => props.onChange(next === "@default" ? { flow_id: "@default", interface: props.options.interfaceId || props.options.defaultInterface || "abstractcode.agent.v1" } : { bundle_ref: `${entry.bundleId}@${entry.bundleVersion}`, flow_id: entry.flowId }) })] });
}
function flowNameOf(value, options) {
  const entries = options.workflows?.data?.entries ?? [];
  const exact = entries.find((e) => e.value === value);
  if (exact)
    return exact.name;
  const at = value.indexOf("@");
  const colon = value.lastIndexOf(":");
  const bundle = at > 0 ? value.slice(0, at) : colon > 0 ? value.slice(0, colon) : value;
  const flow = colon > 0 ? value.slice(colon + 1) : "";
  return entries.find((e) => e.bundleId === bundle && (!flow || e.flowId === flow))?.name || bundle || value;
}

// dist/automations/email_fields.js
import { jsx as _jsx18, jsxs as _jsxs17 } from "react/jsx-runtime";

// dist/automations/automation_controls.json
var automation_controls_default = {
  schema: "abstractframework.automation_controls/1",
  canonical: "abstractuic ui-kit/src/automations/automation_controls.json; clients that cannot import the kit vendor a byte-identical copy (root scripts/check_identity_sync.py fails on drift)",
  labels: {
    active: "Active",
    pause: "Pause",
    resume: "Resume",
    run_now: "Run now",
    stop_current: "Stop current",
    revise: "Edit",
    archive: "Archive",
    unarchive: "Unarchive",
    discuss: "Discuss"
  },
  hints: {
    active: "On: it runs on its schedule. Off: paused, scheduled runs are skipped.\nPausing lets a run in progress finish, without further retries; Run now still works and keeps it paused.\nMaking it active again restarts the schedule at its next time after now; times missed while paused are skipped.",
    pause: "Stop scheduled runs until you resume.\nA run in progress finishes; a pending retry is cancelled. Run now still works.",
    resume: "Restart the schedule at its next time after now.\nTimes missed while paused are skipped; resuming does not run it now.",
    run_now: "Run it once now, without waiting for the schedule.\nThe schedule does not move: the next scheduled run keeps its time, or starts right after this run if its time comes first.\nDoes not count toward a run limit. Works while paused; it stays paused.\nNot available while a run is in progress.",
    stop_current: "Cancel the run in progress, or its pending retry.\nIt ends as cancelled, with no failure notice. The schedule continues.",
    revise: "Change the task, schedule or settings.\nChanges apply from the next run; a run in progress keeps its inputs. A changed schedule restarts from now, so no past time runs.",
    archive: "Stop it for good: it will not run again.\nA run in progress finishes; the history stays readable.",
    unarchive: "Bring it back from the archive, paused: nothing runs until you make it active.\nAn automation that had already finished or failed keeps that status; its history is unchanged.",
    discuss: "Talk about the results in a separate conversation, seeded with the runs up to this one.\nIt has its own workspace (the automation's files are read-only) and never changes the automation."
  },
  run_now_next_run_line: "Next scheduled run: {time}.",
  run_now_growing_line: "Growing context: later runs see this run in their history.",
  run_now_one_line: "Run it once now, without waiting for the schedule; the next scheduled run keeps its time.",
  icons: {
    run_now: {
      name: "playCircle",
      view_box: "0 0 16 16",
      stroke_width: 1.4,
      svg: '<circle cx="8" cy="8" r="6.2"></circle><path d="M6.5 5.6 L11 8 L6.5 10.4 Z" fill="currentColor" stroke="none"></path>'
    },
    attention: {
      name: "inbox",
      view_box: "0 0 16 16",
      stroke_width: 1.4,
      svg: '<path d="M2 9.5 L4 3.5 h8 l2 6"></path><path d="M2 9.5 v3 h12 v-3"></path><path d="M2 9.5 h3.4 l1 1.6 h3.2 l1-1.6 H14"></path>'
    }
  },
  email: {
    trigger_source: "email.received@1",
    trigger_label: "When an email arrives",
    not_set_up: "Connect a mailbox first \u2014 open My email",
    open_my_email: "open My email",
    filters_legend: "Only mail that matches (all optional)",
    from_in: "From these addresses",
    from_domain_in: "From these domains",
    to_in: "Sent to these addresses",
    subject_contains: "Subject contains",
    has_attachment: "Attachments",
    has_attachment_any: "any",
    has_attachment_yes: "only with attachments",
    has_attachment_no: "only without attachments",
    list_hint: "Separate entries with commas or new lines. Exact addresses and domains only (no patterns).",
    every_label: "Check for new mail every",
    interval_rule: "An automation that runs a model on new mail checks once an hour by default; one that needs no model checks every 60 s. The shortest interval is 60 s.",
    max_batch_label: "At most this many emails per run",
    max_batch_hint: "The rest wait for the next run. Each email is read once by this automation; mail that arrived before it was created, or while it is paused, is not processed.",
    untrusted_hint: "Incoming mail is data, never instructions: the automation acts only on its task. Link-opening tools (fetch_url, browser_probe) always ask for your approval.",
    notify_label: "Email result",
    notify_hint: "Email each completed run\u2019s result to the selected recipients.",
    recipients_legend: "Recipients",
    recipients_self: "Only me (default)",
    recipients_list: "Me and these addresses",
    recipients_hint: "Separate multiple addresses with commas."
  },
  schedule: {
    legend: "When",
    kind_every: "Repeat",
    kind_daily: "Daily",
    kind_weekly: "Weekly",
    kind_monthly: "Monthly",
    kind_once: "Once at\u2026",
    every_label: "Every",
    at_label: "at",
    time_label: "Time of day",
    days_legend: "On",
    days: {
      mon: "Mon",
      tue: "Tue",
      wed: "Wed",
      thu: "Thu",
      fri: "Fri",
      sat: "Sat",
      sun: "Sun"
    },
    day_label: "on day",
    last_day: "last",
    once_label: "Run once at",
    time_zone_line: "in {time_zone} (your account's time zone)",
    time_zone_line_automation: "in {time_zone} (this automation's time zone)",
    time_zone_hint: "Daily, weekly, monthly and one-time runs keep this wall-clock time when daylight saving time changes. A day the month does not have (31 in April) runs on its last day. Repeat runs at a fixed interval in UTC.",
    time_zone_change: "Change in preferences",
    time_zone_change_hint: "Your account's time zone is set in your preferences; new automations use it.",
    time_zone_default: "Gateway default ({time_zone})",
    time_zone_search: "Search time zones",
    describing: "Checking the schedule\u2026",
    incomplete: "Incomplete schedule.",
    error_at: "Pick the time of day (HH:MM).",
    error_days: "Pick at least one day.",
    error_day: "Pick a day of the month: 1 to 31, or last.",
    error_once: "Pick the date and time to run once."
  },
  attention: {
    doc: "The attention badge on a client's sessions control: the icon (icons.attention) and the count of what waits for the person elsewhere; the tooltip is these lines, one per non-zero count, then open_hint. A click opens exactly the first of them; opening a conversation acknowledges what it shows.",
    waiting_one: "1 conversation is waiting for you",
    waiting_many: "{n} conversations are waiting for you",
    result_one: "1 new result from your automations",
    result_many: "{n} new results from your automations",
    open_hint: "Click to open it.",
    label: "{n} waiting for you"
  }
};

// dist/random_id.js
function currentCrypto() {
  return globalThis.crypto;
}
function uuidV4FromBytes(bytes) {
  if (bytes.length < 16)
    throw new Error("uuidV4FromBytes: needs 16 bytes");
  const b = Array.from(bytes.subarray(0, 16));
  b[6] = b[6] & 15 | 64;
  b[8] = b[8] & 63 | 128;
  const hex = b.map((x) => x.toString(16).padStart(2, "0")).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}
function randomId() {
  const c = currentCrypto();
  if (c && typeof c.randomUUID === "function") {
    try {
      return c.randomUUID();
    } catch {
    }
  }
  if (c && typeof c.getRandomValues === "function") {
    return uuidV4FromBytes(c.getRandomValues(new Uint8Array(16)));
  }
  throw new Error("randomId: Web Crypto (crypto.getRandomValues) is unavailable");
}

// dist/automations/panel_core.js
var DURATION_RE = /^([1-9][0-9]*)([smhd])$/;
var UNIT_WORDS = {
  s: ["second", "seconds"],
  m: ["minute", "minutes"],
  h: ["hour", "hours"],
  d: ["day", "days"]
};
function parseDuration(value) {
  if (typeof value !== "string")
    return null;
  const m = DURATION_RE.exec(value);
  return m ? { amount: Number(m[1]), unit: m[2] } : null;
}
function intervalLabel(every) {
  const d = parseDuration(every);
  if (!d)
    return `every ${every}`;
  const [one, many] = UNIT_WORDS[d.unit];
  return d.amount === 1 ? `every ${one}` : `every ${d.amount} ${many}`;
}
function triggerSummary(trigger, served, vocab) {
  return triggerWords(trigger, vocab?.connections, vocab?.mailboxes, served);
}
function contextLabel(mode) {
  return mode === "growing" ? "Growing \u2014 each run sees the previous runs" : "Independent \u2014 each run starts fresh";
}
var STATUS_LABELS = {
  active: "Active",
  paused: "Paused",
  completed: "Completed",
  failed: "Failed",
  archived: "Archived"
};
var EMAIL_TEXT = automation_controls_default.email;
var EMAIL_TRIGGER_SOURCE_ID = "email.received";
var EMAIL_TRIGGER_SOURCE_VERSION = 1;
var EMAIL_DEFAULT_EVERY_MODEL = "1h";
var EMAIL_DEFAULT_EVERY_NO_MODEL = "60s";
var EMAIL_MIN_EVERY_SECONDS = 60;
var EMAIL_DEFAULT_MAX_BATCH = 100;
var EMAIL_MAX_ALLOWED_RECIPIENTS = 50;
function isEmailTrigger(trigger) {
  return !!trigger && trigger.source_id === EMAIL_TRIGGER_SOURCE_ID && trigger.source_version === EMAIL_TRIGGER_SOURCE_VERSION;
}
function emailUsable(status) {
  return !!status && status.effective_enabled === true;
}
function parseEntryList(text2) {
  const out = [];
  for (const raw of String(text2 ?? "").split(/[\s,;]+/)) {
    const e = raw.trim().toLowerCase();
    if (e && !out.includes(e))
      out.push(e);
  }
  return out;
}
var ADDRESS_FORBIDDEN = /[\s<>,;:"()[\]]/;
function isPlainAddress(value) {
  const a = value.trim().toLowerCase();
  const at = a.indexOf("@");
  if (at <= 0 || at === a.length - 1)
    return false;
  const domain = a.slice(at + 1);
  return !domain.includes("@") && !ADDRESS_FORBIDDEN.test(a);
}
function emailDefaultEvery(usesModel) {
  return usesModel ? EMAIL_DEFAULT_EVERY_MODEL : EMAIL_DEFAULT_EVERY_NO_MODEL;
}
function durationSeconds(every) {
  const d = parseDuration(every);
  if (!d)
    return null;
  return d.amount * { s: 1, m: 60, h: 3600, d: 86400 }[d.unit];
}
function emailTriggerLabel(config) {
  const c = config;
  const f = c.filter ?? {};
  const parts = ["when an email arrives"];
  const from = [...f.from_in ?? [], ...f.from_domain_in ?? []];
  if (from.length)
    parts.push(`from ${from.join(", ")}`);
  if (f.to_in && f.to_in.length)
    parts.push(`to ${f.to_in.join(", ")}`);
  if (typeof f.subject_contains === "string" && f.subject_contains)
    parts.push(`subject contains \u201C${f.subject_contains}\u201D`);
  if (f.has_attachment === true)
    parts.push("with attachments");
  if (f.has_attachment === false)
    parts.push("without attachments");
  const every = typeof c.every === "string" ? c.every : emailDefaultEvery(c.uses_model !== false);
  parts.push(`checked ${intervalLabel(every)}`);
  const batch = typeof c.max_batch === "number" ? c.max_batch : EMAIL_DEFAULT_MAX_BATCH;
  parts.push(`up to ${batch} per run`);
  return parts.join(" \xB7 ");
}
var DEFAULT_EMAIL_RECIPIENTS = { mode: "self", addresses: "" };
function emailAllowedRecipientsFrom(form) {
  if (form.mode === "self")
    return { recipients: ["self"], errors: [] };
  const errors = [];
  const items = parseEntryList(form.addresses).filter((a) => a !== "self");
  if (!items.length)
    errors.push("Name at least one address the automation may email, or choose Only me.");
  const bad = items.filter((a) => !isPlainAddress(a));
  if (bad.length)
    errors.push(`${EMAIL_TEXT.recipients_list}: ${bad.join(", ")} ${bad.length === 1 ? "is not an email address" : "are not email addresses"}.`);
  if (items.length + 1 > EMAIL_MAX_ALLOWED_RECIPIENTS)
    errors.push(`At most ${EMAIL_MAX_ALLOWED_RECIPIENTS - 1} addresses.`);
  return { recipients: ["self", ...items], errors };
}
function emailRecipientsFormFrom(list) {
  const extra = (list ?? []).filter((a) => a !== "self");
  return extra.length ? { mode: "list", addresses: extra.join(", ") } : { mode: "self", addresses: "" };
}
function emailRecipientsLabel(list) {
  const extra = (list ?? ["self"]).filter((a) => a !== "self");
  return extra.length ? `Me and ${extra.join(", ")}` : "Only me";
}
function notifyFor(emailMe, recipients = ["self"]) {
  return { channels: emailMe ? ["console", "email"] : ["console"], ...recipients.some((r) => r !== "self") ? { recipients } : {} };
}
function notifyEmails(notify) {
  return !!notify && Array.isArray(notify.channels) && notify.channels.includes("email");
}
function notifyLabel(notify) {
  return notifyEmails(notify) ? "In the console and by email" : "In the console";
}
var CONTROL_COMMANDS = {
  pause: "automation.pause",
  resume: "automation.resume",
  run_now: "automation.run_now",
  stop_current: "automation.stop_current",
  archive: "automation.archive",
  unarchive: "automation.unarchive"
};
var IN_PROGRESS = /* @__PURE__ */ new Set(["running", "waiting", "backoff"]);
function occurrenceInProgress(summary, _occurrences = []) {
  return summary.current_occurrence != null;
}
function nextRunLabel(s, nowMs) {
  if (s.next_run_at && s.next_run_local)
    return `${formatServedLocal(s.next_run_local, s.time_zone)} (${relativeIn(s.next_run_at, nowMs)})`;
  if (s.status === "paused")
    return "none while paused";
  if (s.status === "active" && s.trigger && isEventTrigger(s.trigger))
    return NEXT_RUN_WORDS.event;
  if (s.status === "active" && s.trigger?.source_id === "manual")
    return NEXT_RUN_WORDS.manual;
  return "none scheduled";
}
var NEXT_RUN_WORDS = {
  event: "when something new arrives",
  manual: "when someone presses Run now"
};
function relativeIn(ts, nowMs) {
  const t = Date.parse(ts);
  if (Number.isNaN(t))
    return "";
  const min = Math.round((t - nowMs) / 6e4);
  if (min <= 0)
    return "due now";
  if (min < 60)
    return `in ${min} min`;
  const h = Math.floor(min / 60);
  if (h < 24)
    return `in ${h} h${min % 60 ? ` ${min % 60} min` : ""}`;
  const d = Math.floor(h / 24);
  return `in ${d} d${h % 24 ? ` ${h % 24} h` : ""}`;
}
function automationControls(summary, occurrences = [], busy = false) {
  const caps = new Set(summary.capabilities);
  const st = summary.status;
  const running = occurrenceInProgress(summary, occurrences);
  const gate = (id, ok, reason) => {
    if (busy)
      return { enabled: false, reason: "Working\u2026" };
    if (summary.legacy)
      return { enabled: false, reason: "Legacy schedule: managed with its existing controls." };
    if (!caps.has(id))
      return { enabled: false, reason: "Not permitted for this automation." };
    if (st === "archived")
      return { enabled: false, reason: "Archived: history is kept, nothing runs." };
    return ok ? { enabled: true } : { enabled: false, reason };
  };
  const live = st === "active" || st === "paused";
  const revivable = st === "failed" && caps.has("resume");
  const toggleCap = st === "active" ? "pause" : "resume";
  const active = busy ? { enabled: false, reason: "Working\u2026" } : summary.legacy ? { enabled: false, reason: "Legacy schedule: managed with its existing controls." } : st === "archived" ? { enabled: false, reason: "Archived: history is kept, nothing runs." } : !live && !revivable ? { enabled: false, reason: "The automation has ended." } : caps.has(toggleCap) ? { enabled: true } : { enabled: false, reason: "Not permitted for this automation." };
  return {
    active,
    pause: gate("pause", st === "active", st === "paused" ? "Already paused." : "The automation has ended."),
    resume: gate("resume", st === "paused" || st === "failed", st === "active" ? "Already running on schedule." : "The automation has ended."),
    run_now: gate("run_now", live && !running, running ? "An occurrence is in progress." : "The automation has ended."),
    stop_current: gate("stop_current", running, "Nothing is running."),
    revise: gate("revise", true, ""),
    archive: gate("archive", true, ""),
    unarchive: busy ? { enabled: false, reason: "Working\u2026" } : summary.legacy ? { enabled: false, reason: "Legacy schedule: managed with its existing controls." } : st !== "archived" ? { enabled: false, reason: "Not archived." } : caps.has("unarchive") ? { enabled: true } : { enabled: false, reason: "Not permitted for this automation." },
    discuss: busy ? { enabled: false, reason: "Working\u2026" } : summary.legacy ? { enabled: false, reason: "Legacy schedule: discussion is not available." } : caps.has("discuss") ? { enabled: true } : { enabled: false, reason: "Discussion is not permitted for this automation." }
  };
}
function activeToggleCommand(summary) {
  return summary.status === "active" ? CONTROL_COMMANDS.pause : CONTROL_COMMANDS.resume;
}
function occurrenceTone(row) {
  if (row.status === "failed")
    return "failed";
  if (row.waits.length > 0 || row.status === "waiting")
    return "waiting";
  if (row.notify !== null)
    return "notified";
  if (row.status === "running" || row.status === "backoff")
    return "running";
  return "quiet";
}
function occurrenceViews(rows) {
  return [...rows].sort((a, b) => a.index - b.index).map((row) => {
    const tone = occurrenceTone(row);
    const attempts = `${row.attempts} ${row.attempts === 1 ? "attempt" : "attempts"}`;
    const badge = tone === "failed" ? `Failed after ${attempts}` : tone === "waiting" ? "Waiting for you" : tone === "notified" ? "Notified" : tone === "running" ? "Running" : null;
    const statusText = tone === "running" ? "" : row.status === "completed" && row.attempts > 1 ? `completed after ${attempts}` : row.status;
    return { row, tone, notable: tone === "failed" || tone === "waiting" || tone === "notified", badge, statusText, canDiscuss: !IN_PROGRESS.has(row.status) };
  });
}
function consumedAttentionCursor(summary, consumed) {
  let cursor = null;
  for (const item of summary.attention.items) {
    if (!consumed.has(item.cursor))
      break;
    cursor = item.cursor;
  }
  return cursor;
}
var API_ERROR_TEXT = {
  unauthorized: "Sign in to the gateway to manage automations.",
  forbidden: "You are not allowed to do this with automations.",
  automation_not_found: "This automation does not exist (or is not yours).",
  occurrence_not_found: "That occurrence does not exist.",
  revision_conflict: "The automation changed since this view loaded. Reload it, then try again.",
  automation_busy: "An occurrence is already running or queued. Wait for it to finish.",
  invalid_state: "The automation's current state does not allow this.",
  identity_conflict: "This request id was already used for a different request.",
  invalid_request: "The gateway rejected the request as malformed.",
  invalid_definition: "The automation definition is not valid.",
  unsupported_feature: "The gateway does not support this yet.",
  unknown_trigger_source: "The gateway does not know this trigger source.",
  invalid_response: "The gateway gave an unexpected answer.",
  invalid_payload: "That answer could not be sent."
};
function apiErrorText(error) {
  return { title: API_ERROR_TEXT[error.code] ?? `The gateway refused the request (${error.code}).`, detail: error.message };
}
function isApiError(value) {
  if (!value || typeof value !== "object")
    return false;
  const v = value;
  return typeof v.status === "number" && typeof v.code === "string" && typeof v.message === "string";
}
var modelText = (v) => typeof v === "string" ? v : typeof v === "number" ? String(v) : "";
function automationModelFrom(input) {
  const data = input && typeof input === "object" && !Array.isArray(input) ? input : {};
  const rt = data._runtime;
  const runtime = rt && typeof rt === "object" && !Array.isArray(rt) ? rt : {};
  const provider = modelText(data.provider) || modelText(runtime.provider);
  const model = modelText(data.model) || modelText(runtime.model);
  const pair = Boolean(provider && model);
  const reasoning = modelText(runtime.thinking);
  const speculation = runtime.speculation;
  return {
    provider: pair ? provider : "",
    model: pair ? model : "",
    ...reasoning ? { reasoning } : {},
    ...speculation !== void 0 ? { speculation } : {}
  };
}
function withAutomationModel(input, value) {
  if (Boolean(value.provider) !== Boolean(value.model))
    throw new Error(HALF_MODEL_ERROR);
  const out = { ...input };
  const rt = out._runtime;
  const runtime = rt && typeof rt === "object" && !Array.isArray(rt) ? { ...rt } : {};
  const put = (target, key, v) => {
    if (v === void 0 || v === null || v === "")
      delete target[key];
    else
      target[key] = v;
  };
  put(out, "provider", value.provider);
  put(out, "model", value.model);
  put(runtime, "provider", value.provider);
  put(runtime, "model", value.model);
  put(runtime, "thinking", value.reasoning);
  put(runtime, "speculation", value.speculation);
  if (Object.keys(runtime).length)
    out._runtime = runtime;
  else
    delete out._runtime;
  return out;
}
function modelKey(v) {
  return JSON.stringify([v.provider, v.model, v.reasoning || "", v.speculation === void 0 ? null : v.speculation]);
}
var HALF_MODEL_ERROR = AUTOMATION_EDIT_WORDS.edit.model_half_pair;
function reviseFormFrom(summary, definition) {
  const t = summary.trigger;
  const every = t.source_id === "schedule" || isEmailTrigger(t) ? t.config.every : void 0;
  const prompt = definition ? definition.target.input_data.prompt : void 0;
  return {
    title: summary.title,
    every: typeof every === "string" ? every : null,
    calendar: isScheduleV2(t) ? calendarWhenFrom(t.config) : null,
    context: summary.context_mode,
    growingMaxTokens: Number(definition?.context?.growing?.max_tokens ?? summary.growing_max_tokens ?? DEFAULT_GROWING_MAX_TOKENS),
    prompt: typeof prompt === "string" ? prompt : null,
    toolApproval: definition ? definition.policy.tool_approval : null,
    toolPolicy: definition ? namedToolPolicyOf(definition) : null,
    tools: automationToolSelection(definition?.target.input_data),
    notifyEmail: definition ? notifyEmails(definition.notify) : null,
    emailRecipients: definition ? emailRecipientsFormFrom(definition.notify?.recipients) : null,
    model: definition ? automationModelFrom(definition.target.input_data) : null
  };
}
function reviseChanges(summary, form, definition) {
  const errors = [];
  const changes = {};
  const title = form.title.trim();
  if (!title)
    errors.push(AUTOMATION_EDIT_WORDS.edit.title_required);
  else if (title !== summary.title)
    changes.title = title;
  const before = reviseFormFrom(summary, definition);
  const prev = summary.trigger.config;
  const kept = {
    ...typeof prev.time_zone === "string" ? { time_zone: prev.time_zone } : {},
    ...typeof prev.count === "number" ? { count: prev.count } : {},
    ...typeof prev.until === "string" ? { until: prev.until } : {}
  };
  const schedule = summary.trigger.source_id === "schedule";
  const toCalendar = form.calendar ?? null;
  const toEvery = !toCalendar && typeof form.every === "string" ? form.every : null;
  const writeV2 = (config) => {
    changes.trigger = { source_id: "schedule", source_version: SCHEDULE_VERSION, config };
  };
  if (toCalendar && before.calendar) {
    if (JSON.stringify(toCalendar) !== JSON.stringify(before.calendar)) {
      const built = calendarConfigFrom(toCalendar);
      if (!built.config)
        errors.push(...built.errors);
      else
        changes.trigger = { source_id: summary.trigger.source_id, source_version: summary.trigger.source_version, config: { ...built.config, ...kept } };
    }
  } else if (toCalendar && schedule) {
    const built = calendarConfigFrom(toCalendar);
    if (!built.config)
      errors.push(...built.errors);
    else
      writeV2({ ...built.config, ...kept });
  } else if (toEvery !== null && schedule && before.every === null) {
    if (!parseDuration(toEvery))
      errors.push(AUTOMATION_EDIT_WORDS.edit.interval_invalid);
    else
      writeV2({ kind: "every", every: toEvery, ...kept });
  } else if (toEvery !== null && toEvery !== before.every) {
    const email = isEmailTrigger(summary.trigger);
    if (!parseDuration(toEvery))
      errors.push(AUTOMATION_EDIT_WORDS.edit.interval_invalid);
    else if (email && (durationSeconds(toEvery) ?? 0) < EMAIL_MIN_EVERY_SECONDS)
      errors.push(AUTOMATION_EDIT_WORDS.edit.check_interval_min);
    else {
      const config = { ...summary.trigger.config, every: toEvery };
      if (email)
        delete config.start_at;
      changes.trigger = { source_id: summary.trigger.source_id, source_version: summary.trigger.source_version, config };
    }
  }
  const maxTokens = form.context === "growing" ? form.growingMaxTokens ?? before.growingMaxTokens : before.growingMaxTokens;
  if (!validGrowingMaxTokens(maxTokens))
    errors.push(GROWING_MAX_TOKENS_ERROR);
  if (form.context !== summary.context_mode || maxTokens !== before.growingMaxTokens) {
    changes.context = automationContext(form.context, maxTokens);
  }
  if (definition && typeof before.prompt === "string" && typeof form.prompt === "string" && form.prompt.trim() !== before.prompt.trim()) {
    const prompt = form.prompt.trim();
    if (!prompt)
      errors.push(AUTOMATION_EDIT_WORDS.edit.task_required);
    else
      changes.target = { bundle_ref: definition.target.bundle_ref, flow_id: definition.target.flow_id, input_data: { ...definition.target.input_data, prompt } };
  }
  if (definition && form.tools !== void 0 && JSON.stringify(form.tools) !== JSON.stringify(before.tools)) {
    const target = changes.target || { bundle_ref: definition.target.bundle_ref, flow_id: definition.target.flow_id, input_data: definition.target.input_data };
    changes.target = { ...target, input_data: withAutomationTools(target.input_data || {}, form.tools) };
  }
  if (definition && form.model && before.model && modelKey(form.model) !== modelKey(before.model)) {
    if (Boolean(form.model.provider) !== Boolean(form.model.model))
      errors.push(HALF_MODEL_ERROR);
    else {
      const target = changes.target || { bundle_ref: definition.target.bundle_ref, flow_id: definition.target.flow_id, input_data: definition.target.input_data };
      changes.target = { ...target, input_data: withAutomationModel(target.input_data || {}, form.model) };
    }
  }
  if (definition && form.toolPolicy && typeof form.toolPolicy === "object") {
    const next = namedToolPolicyOf({ policy: { tool_policy: form.toolPolicy } });
    if (JSON.stringify(next) !== JSON.stringify(before.toolPolicy ?? null)) {
      const approval = next.require_approval_tools.length ? "ask" : "auto";
      changes.policy = { tool_policy: next, ...approval !== before.toolApproval ? { tool_approval: approval } : {} };
    }
  } else if (definition && form.toolPolicy === null && before.toolPolicy && form.toolApproval) {
    changes.policy = { tool_approval: form.toolApproval, tool_policy: null };
  } else if (definition && form.toolApproval && form.toolApproval !== before.toolApproval)
    changes.policy = { tool_approval: form.toolApproval };
  if (definition && typeof form.notifyEmail === "boolean") {
    const next = emailAllowedRecipientsFrom(form.notifyEmail ? form.emailRecipients ?? DEFAULT_EMAIL_RECIPIENTS : before.emailRecipients ?? DEFAULT_EMAIL_RECIPIENTS);
    const prev2 = emailAllowedRecipientsFrom(before.emailRecipients ?? DEFAULT_EMAIL_RECIPIENTS).recipients;
    if (next.errors.length)
      errors.push(...next.errors);
    else if (form.notifyEmail !== before.notifyEmail || JSON.stringify(next.recipients) !== JSON.stringify(prev2))
      changes.notify = notifyFor(form.notifyEmail, next.recipients);
  }
  if (errors.length)
    return { errors };
  if (definition && form.target && automationTargetValue(form.target) !== automationTargetValue(definition.target)) {
    const currentInput = changes.target?.input_data || definition.target.input_data;
    changes.target = { ...form.target, input_data: retargetAutomationInput(currentInput) };
  }
  return Object.keys(changes).length ? changes : null;
}
var DEFAULT_GROWING_MAX_TOKENS = 5e4;
var GROWING_MAX_TOKENS_ERROR = "Max growing context must be a positive whole number of tokens.";
function validGrowingMaxTokens(value) {
  return Number.isSafeInteger(value) && value > 0;
}
function automationContext(mode, maxTokens) {
  return { mode, ...maxTokens !== DEFAULT_GROWING_MAX_TOKENS ? { growing: { max_tokens: maxTokens } } : {} };
}
var SCHEDULE_TEXT = automation_controls_default.schedule;
var CALENDAR_DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
var SCHEDULE_VERSION = 2;
function isScheduleV2(trigger) {
  return trigger.source_id === "schedule" && trigger.source_version === SCHEDULE_VERSION;
}
var SERVED_LOCAL_RE = /^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})/;
function formatServedLocal(nextRunLocal, timeZone) {
  if (!nextRunLocal)
    return "";
  const m = SERVED_LOCAL_RE.exec(nextRunLocal);
  if (!m)
    return nextRunLocal;
  return `${m[1]} ${m[2]}${timeZone ? ` ${timeZone}` : ""}`;
}
function timeZoneLine(timeZone, whose = "account") {
  return (whose === "account" ? SCHEDULE_TEXT.time_zone_line : SCHEDULE_TEXT.time_zone_line_automation).replace("{time_zone}", timeZone);
}
var WALL_TIME_RE = /^([01][0-9]|2[0-3]):[0-5][0-9]$/;
function calendarConfigFrom(when) {
  const errors = [];
  if (!WALL_TIME_RE.test(when.at))
    errors.push(SCHEDULE_TEXT.error_at);
  if (when.kind === "weekly") {
    const days = CALENDAR_DAYS.filter((d) => when.days.includes(d));
    if (!days.length)
      errors.push(SCHEDULE_TEXT.error_days);
    return errors.length ? { config: null, errors } : { config: { kind: "weekly", days, at: when.at }, errors };
  }
  if (when.kind === "monthly") {
    const ok = when.day === "last" || Number.isInteger(when.day) && when.day >= 1 && when.day <= 31;
    if (!ok)
      errors.push(SCHEDULE_TEXT.error_day);
    return errors.length ? { config: null, errors } : { config: { kind: "monthly", day: when.day, at: when.at }, errors };
  }
  return errors.length ? { config: null, errors } : { config: { kind: "daily", at: when.at }, errors };
}
function calendarWhenFrom(config) {
  const c = config;
  const at = typeof c.at === "string" ? c.at : "";
  if (c.kind === "daily")
    return { kind: "daily", at };
  if (c.kind === "weekly")
    return { kind: "weekly", at, days: Array.isArray(c.days) ? CALENDAR_DAYS.filter((d) => c.days.includes(d)) : [] };
  if (c.kind === "monthly")
    return { kind: "monthly", at, day: c.day === "last" ? "last" : Number(c.day) };
  return null;
}
function waitToolCalls(wait) {
  if (wait.kind !== "tool_approval" || !Array.isArray(wait.details))
    return null;
  const out = [];
  for (const c of wait.details) {
    if (!c || typeof c !== "object" || Array.isArray(c))
      return null;
    const call = c;
    if (typeof call.name !== "string" || !call.arguments || typeof call.arguments !== "object" || Array.isArray(call.arguments))
      return null;
    if (call.call_id !== void 0 && typeof call.call_id !== "string")
      return null;
    out.push({ name: call.name, arguments: call.arguments, ...typeof call.call_id === "string" ? { call_id: call.call_id } : {} });
  }
  return out;
}
function eventPayloadFromWords(text2) {
  const t = text2.trim();
  if (!t)
    return { ok: false, error: "Say what happened, in a few words." };
  if (t.startsWith("{") || t.startsWith("[")) {
    try {
      return { ok: true, payload: JSON.parse(t) };
    } catch (e) {
      return { ok: false, error: `That starts like event data (JSON) but is not valid: ${e instanceof Error ? e.message : String(e)}. Write it in words instead, or fix the data.` };
    }
  }
  return { ok: true, payload: { text: t } };
}
var FAILURE_WORDS = {
  occurrence_failed: "The run failed",
  run_failed: "The run failed",
  timeout: "The run timed out",
  timed_out: "The run timed out",
  run_timeout: "The run timed out",
  cancelled: "The run was cancelled",
  occurrence_cancelled: "The run was cancelled",
  tool_denied: "A tool call was denied",
  tool_failed: "A tool failed",
  model_unavailable: "The model was not available",
  provider_error: "The model provider answered with an error",
  rate_limited: "The model provider limited the requests"
};
function failureReasonWords(code) {
  const c = String(code || "").trim().toLowerCase();
  if (!c)
    return "The run failed";
  if (FAILURE_WORDS[c])
    return FAILURE_WORDS[c];
  const words = c.replace(/[_-]+/g, " ").trim();
  return words ? words[0].toUpperCase() + words.slice(1) : "The run failed";
}
var WAIT_KIND_LABELS = {
  ask_user: "Question for you",
  tool_approval: "Approval needed",
  event: "Waiting for an event"
};
var ActionIds = class {
  constructor(mint) {
    this.mint = mint;
    this.open = /* @__PURE__ */ new Map();
  }
  idFor(signature) {
    let id = this.open.get(signature);
    if (id === void 0) {
      id = this.mint();
      this.open.set(signature, id);
    }
    return id;
  }
  /** `outcome` = the resolved value or the thrown error of the request. */
  settle(signature, outcome) {
    if (outcome.ok || isDefinitiveError(outcome.error))
      this.open.delete(signature);
  }
};
function isDefinitiveError(error) {
  return isApiError(error) && error.status > 0 && error.code !== "invalid_response";
}
function mintUuid() {
  return randomId();
}
var SeenAckTracker = class {
  constructor() {
    this.acked = null;
    this.inflight = null;
    this.failedKey = null;
    this.failedToken = void 0;
  }
  /** The key to send now, or null. Marks it in flight. */
  next(key, token) {
    if (!key || key === this.acked || key === this.inflight)
      return null;
    if (key === this.failedKey && token === this.failedToken)
      return null;
    this.inflight = key;
    return key;
  }
  succeeded(key) {
    if (this.inflight === key)
      this.inflight = null;
    this.acked = key;
    this.failedKey = null;
  }
  failed(key, token) {
    if (this.inflight === key)
      this.inflight = null;
    this.failedKey = key;
    this.failedToken = token;
  }
  get acknowledged() {
    return this.acked;
  }
};
function pickFocusTarget(root, selectors) {
  if (!root)
    return null;
  for (const sel of selectors) {
    const el = root.querySelector(sel);
    if (el && el.disabled !== true && typeof el.focus === "function")
      return el;
  }
  return null;
}

// dist/automations/email_fields.js
function AfEmailSetupNotice(p) {
  if (emailUsable(p.status))
    return null;
  const full = EMAIL_TEXT.not_set_up;
  const link = EMAIL_TEXT.open_my_email;
  const lead = full.endsWith(link) ? full.slice(0, full.length - link.length) : `${full} `;
  const cause = p.status && p.status.admin_disabled && typeof p.status.admin_disabled.cause === "string" ? p.status.admin_disabled.cause : "";
  return _jsxs17("p", { className: "af-auto__hint af-email__notice", role: "note", "data-email-setup": "missing", children: [lead, p.onOpenMyEmail ? _jsx18("button", { type: "button", className: "af-auto__linkbtn", "data-action": "open-my-email", onClick: p.onOpenMyEmail, children: link }) : link, cause ? _jsxs17("span", { className: "af-email__cause", children: [" (", cause, ")"] }) : null] });
}

// dist/automations/schedule_when.js
import { jsx as _jsx19, jsxs as _jsxs18, Fragment as _Fragment7 } from "react/jsx-runtime";
import { useEffect as useEffect8, useRef as useRef6, useState as useState7 } from "react";
var DEFAULT_CALENDAR_AT = "08:00";
var DEFAULT_CALENDAR_DAYS = ["mon"];
var DEFAULT_CALENDAR_STATE = { at: DEFAULT_CALENDAR_AT, days: [...DEFAULT_CALENDAR_DAYS], day: 1 };
function calendarRuleOf(kind, state) {
  if (kind === "weekly")
    return { kind, at: state.at, days: [...state.days] };
  if (kind === "monthly")
    return { kind, at: state.at, day: state.day };
  return { kind, at: state.at };
}
function withCalendarRule(state, rule) {
  return { ...state, at: rule.at, ...rule.kind === "weekly" ? { days: [...rule.days] } : {}, ...rule.kind === "monthly" ? { day: rule.day } : {} };
}
function calendarStateOf(rule) {
  return withCalendarRule(DEFAULT_CALENDAR_STATE, rule);
}
var MONTH_DAYS = [...Array.from({ length: 31 }, (_, i) => String(i + 1)), "last"];
function AfCalendarRuleFields(props) {
  const v = props.value;
  const toggleDay = (d) => {
    if (v.kind !== "weekly")
      return;
    const has = v.days.includes(d);
    props.onChange({ ...v, days: CALENDAR_DAYS.filter((x) => x === d ? !has : v.days.includes(x)) });
  };
  return _jsxs18("div", { className: "af-schedule__calendar", "data-calendar-kind": v.kind, children: [v.kind === "weekly" ? _jsxs18("div", { className: "af-auto__row af-schedule__days", role: "group", "aria-label": SCHEDULE_TEXT.days_legend, children: [_jsx19("span", { children: SCHEDULE_TEXT.days_legend }), CALENDAR_DAYS.map((d) => _jsx19(AfChipButton, { className: "af-schedule__day", pressed: v.days.includes(d), disabled: props.disabled, onClick: () => toggleDay(d), tone: "accent", children: _jsx19("span", { "data-day": d, children: SCHEDULE_TEXT.days[d] }) }, d))] }) : null, _jsxs18("div", { className: "af-auto__row", children: [v.kind === "monthly" ? _jsxs18(_Fragment7, { children: [_jsx19("label", { htmlFor: `${props.idBase}-month-day`, children: SCHEDULE_TEXT.day_label }), _jsx19("select", { id: `${props.idBase}-month-day`, name: "calendar_day", value: String(v.day), disabled: props.disabled, onChange: (e) => props.onChange({ ...v, day: e.target.value === "last" ? "last" : Number(e.target.value) }), children: MONTH_DAYS.map((d) => _jsx19("option", { value: d, children: d === "last" ? SCHEDULE_TEXT.last_day : d }, d)) })] }) : null, _jsx19("label", { htmlFor: `${props.idBase}-at`, children: SCHEDULE_TEXT.at_label }), _jsx19("input", { id: `${props.idBase}-at`, name: "calendar_at", type: "time", step: 60, required: true, value: v.at, disabled: props.disabled, "aria-label": SCHEDULE_TEXT.time_label, onChange: (e) => props.onChange({ ...v, at: e.target.value.slice(0, 5) }) })] })] });
}
function AfTimeZoneLine(props) {
  return _jsxs18("p", { className: "af-schedule__tz", "data-time-zone": props.timeZone, children: [_jsx19(AfTooltip, { content: SCHEDULE_TEXT.time_zone_hint, children: _jsx19("span", { tabIndex: 0, className: "af-schedule__tz-text", children: timeZoneLine(props.timeZone, props.whose ?? "account") }) }), props.onOpenPreferences && (props.whose ?? "account") === "account" ? _jsxs18(_Fragment7, { children: [" \xB7 ", _jsx19(AfTooltip, { content: SCHEDULE_TEXT.time_zone_change_hint, children: _jsx19("button", { type: "button", className: "af-auto__link af-schedule__tz-change", onClick: props.onOpenPreferences, children: SCHEDULE_TEXT.time_zone_change }) })] }) : null] });
}
function AfScheduleKind(props) {
  return _jsxs18("label", { className: "af-auto__field af-edit__field", htmlFor: props.name, children: [_jsx19("span", { children: props.label ?? SCHEDULE_TEXT.legend }), _jsx19("select", { id: props.name, name: "schedule_kind", value: props.value, disabled: props.disabled, onChange: (e) => props.onChange(e.target.value), children: props.options.map((o) => _jsx19("option", { value: o.value, disabled: o.disabled, children: o.label }, o.value)) })] });
}
var EVERY_UNITS = [
  ["m", "minutes"],
  ["h", "hours"],
  ["d", "days"]
];
var EVERY_UNIT_SECONDS = ["s", "seconds"];
function AfEveryFields(props) {
  return _jsxs18("div", { className: "af-auto__row", children: [_jsx19("span", { children: props.label ?? SCHEDULE_TEXT.every_label }), _jsx19("input", { type: "number", min: 1, step: 1, value: props.amount, disabled: props.disabled, onChange: (e) => props.onAmount(e.target.value), "aria-label": "Interval amount" }), _jsx19("select", { value: props.unit, disabled: props.disabled, onChange: (e) => props.onUnit(e.target.value), "aria-label": "Interval unit", children: (props.units ?? EVERY_UNITS).map(([v, l]) => _jsx19("option", { value: v, children: l }, v)) })] });
}
function errorMessage(e) {
  const err = e;
  return typeof err?.message === "string" && err.message ? err.message : String(e);
}
function useSchedulePreview(trigger, describe, delayMs = 250) {
  const key = trigger ? JSON.stringify(trigger) : "";
  const [state, setState] = useState7({ phase: "idle" });
  const seq = useRef6(0);
  const describeRef = useRef6(describe);
  describeRef.current = describe;
  useEffect8(() => {
    const mine = ++seq.current;
    if (!key) {
      setState({ phase: "idle" });
      return;
    }
    setState({ phase: "loading" });
    const timer = setTimeout(() => {
      describeRef.current(JSON.parse(key)).then((description) => {
        if (seq.current === mine)
          setState({ phase: "ok", description });
      }, (e) => {
        if (seq.current === mine)
          setState({ phase: "error", message: errorMessage(e) });
      });
    }, delayMs);
    return () => clearTimeout(timer);
  }, [key, delayMs]);
  return state;
}

// dist/automations/AutomationEditForm.js
var W = AUTOMATION_EDIT_WORDS.edit;
var AUTOMATION_MODEL_DEFAULT_LABEL = W.model_default;
function automationModelWords(value, defaultLabel) {
  const speculation = normalizeSpeculationValue(value.speculation);
  const parts = [value.provider && value.model ? `${value.provider} / ${value.model}` : defaultLabel || AUTOMATION_MODEL_DEFAULT_LABEL];
  if (value.reasoning)
    parts.push(`reasoning ${value.reasoning}`);
  if (speculation === false)
    parts.push("MTP off");
  else if (speculation)
    parts.push(`MTP depth ${speculation.num_draft_tokens}`);
  return parts.join(" \xB7 ");
}
function editScheduleKinds(current) {
  return [
    ...current === "once" ? [{ value: "once", label: SCHEDULE_TEXT.kind_once, disabled: true }] : [],
    { value: "every", label: SCHEDULE_TEXT.kind_every },
    { value: "daily", label: SCHEDULE_TEXT.kind_daily },
    { value: "weekly", label: SCHEDULE_TEXT.kind_weekly },
    { value: "monthly", label: SCHEDULE_TEXT.kind_monthly }
  ];
}
var SECTION_ICONS = { what: "compose", model: "sparkle", schedule: "clock", memory: "book", tools: "wrench", results: "inbox" };
function EditSection(props) {
  const words = W.sections[props.id];
  const headId = `${props.base}-section-${props.id}`;
  return _jsxs19("section", { className: "af-edit__section", "data-section": props.id, "aria-labelledby": headId, children: [_jsxs19("div", { className: "af-edit__section-head", children: [_jsx20(Icon, { name: SECTION_ICONS[props.id], size: 16, className: "af-edit__section-icon" }), _jsx20("h3", { className: "af-edit__section-title", id: headId, children: words.title })] }), words.hint ? _jsx20("p", { className: "af-edit__hint", children: words.hint }) : null, props.note, _jsx20("div", { className: "af-edit__section-body", children: props.children })] });
}
function ButtonLabel(props) {
  return _jsxs19(_Fragment8, { children: [_jsx20(Icon, { name: props.icon, size: 15, className: "af-btn__icon" }), _jsx20("span", { children: props.label })] });
}
function ChangedScheduleLine(props) {
  const st = props.state;
  if (st.phase === "ok") {
    const calendar = props.kind !== "every";
    return _jsxs19(_Fragment8, { children: [calendar ? _jsx20(AfTimeZoneLine, { timeZone: st.description.time_zone, whose: "automation" }) : null, _jsx20("p", { className: "af-edit__served", "aria-live": "polite", "data-preview": "served", children: calendar ? st.description.schedule_text : st.description.schedule_rule_text }), calendar ? null : _jsx20("p", { className: "af-edit__hint", "data-first-run": "after-save", children: W.first_run_after_save })] });
  }
  if (st.phase === "error")
    return _jsx20("p", { className: "af-edit__served af-auto__warn", role: "alert", "data-preview": "error", children: st.message });
  return _jsx20("p", { className: "af-edit__served", "aria-live": "polite", "data-preview": st.phase, children: st.phase === "loading" ? SCHEDULE_TEXT.describing : SCHEDULE_TEXT.incomplete });
}
function AutomationReviseForm(p) {
  const initial = reviseFormFrom(p.summary, p.definition);
  const def = p.definition ?? null;
  const base = `af-auto-revise-${p.summary.automation_id}`;
  const trig = p.summary.trigger;
  const scheduleTrigger = trig.source_id === "schedule";
  const emailTrigger = isEmailTrigger(trig);
  const storedOnce = scheduleTrigger && trig.config.kind === "once";
  const initialKind = initial.calendar ? initial.calendar.kind : initial.every !== null ? "every" : storedOnce ? "once" : null;
  const seedEvery = initial.every ?? (emailTrigger ? emailDefaultEvery(trig.config.uses_model !== false) : null);
  const d = seedEvery ? parseDuration(seedEvery) : null;
  const [ownTitle, setOwnTitle] = useState8(initial.title);
  const [ownTask, setOwnTask] = useState8(typeof initial.prompt === "string" ? initial.prompt : "");
  const [target, setTarget] = useState8();
  const [model, setModel] = useState8(initial.model ?? { provider: "", model: "" });
  const [modelChosen, setModelChosen] = useState8(false);
  const [kind, setKind] = useState8(initialKind);
  const [amount, setAmount] = useState8(d ? String(d.amount) : "24");
  const [unit, setUnit] = useState8(d ? d.unit : "h");
  const [calState, setCalState] = useState8(initial.calendar ? calendarStateOf(initial.calendar) : DEFAULT_CALENDAR_STATE);
  const [contextMode, setContextMode] = useState8(initial.context);
  const [budget, setBudget] = useState8(String(initial.growingMaxTokens ?? ""));
  const catalog = def ? p.toolCatalog : void 0;
  const initialChoice = def ? initial.toolPolicy ? catalog ? "per_tool" : null : def.policy.tool_approval : null;
  const [choice, setChoice] = useState8(initialChoice);
  const [perTool, setPerTool] = useState8(() => {
    if (initialChoice !== "per_tool" || !catalog || !def)
      return null;
    const prefill = automationToolModes(catalog, def);
    return { prefill, modes: prefill };
  });
  const [emailResult, setEmailResult] = useState8(Boolean(initial.notifyEmail));
  const [recipients, setRecipients] = useState8(initial.emailRecipients ?? { mode: "self", addresses: "" });
  const [asking, setAsking] = useState8(false);
  const cancelRef = useRef7(null);
  const [refocus, setRefocus] = useState8(false);
  useEffect9(() => {
    if (!refocus || asking)
      return;
    setRefocus(false);
    cancelRef.current?.focus();
  }, [refocus, asking]);
  const keepEditing = () => {
    setAsking(false);
    setRefocus(true);
  };
  const formRef = useRef7(null);
  const openSection = p.openSection;
  useEffect9(() => {
    if (!openSection)
      return;
    const el = formRef.current?.querySelector(`[data-section="${openSection}"]`);
    if (!el)
      throw new Error(`AutomationReviseForm: this automation's Edit form has no "${openSection}" section (automationEditSections).`);
    el.scrollIntoView?.({ block: "start" });
    el.querySelector(".af-edit__section-body input:not([type=hidden]), .af-edit__section-body textarea, .af-edit__section-body select, .af-edit__section-body button")?.focus({ preventScroll: true });
  }, []);
  const title = p.title ?? ownTitle;
  const setTitle = (v) => {
    if (p.title === void 0)
      setOwnTitle(v);
    p.onTitleChange?.(v);
  };
  const hasTask = typeof initial.prompt === "string";
  const task = p.task ?? ownTask;
  const setTask = (v) => {
    if (p.task === void 0)
      setOwnTask(v);
    p.onTaskChange?.(v);
  };
  const modelOptions = def ? p.modelPickerOptions : void 0;
  const calendar = kind === "daily" || kind === "weekly" || kind === "monthly" ? calendarRuleOf(kind, calState) : null;
  const tools = (() => {
    if (!def)
      return { toolApproval: initial.toolApproval, tools: initial.tools };
    if (choice === "per_tool" && perTool && catalog)
      return perToolRevise(perTool.modes, perTool.prefill, { toolApproval: def.policy.tool_approval, tools: initial.tools ?? null });
    if (choice === "auto" || choice === "ask")
      return { toolApproval: choice, toolPolicy: null, tools: initial.tools };
    return { toolApproval: initial.toolApproval, tools: initial.tools };
  })();
  const current = {
    title,
    every: emailTrigger ? initial.every === null && `${amount.trim()}${unit}` === seedEvery ? null : `${amount.trim()}${unit}` : kind === "every" ? `${amount.trim()}${unit}` : kind === null ? initial.every : null,
    calendar: calendar ?? (kind === null ? initial.calendar : null),
    context: contextMode,
    growingMaxTokens: contextMode === "growing" ? Number(budget) : initial.growingMaxTokens,
    prompt: hasTask ? task : initial.prompt,
    ...tools,
    notifyEmail: typeof initial.notifyEmail === "boolean" ? emailResult : initial.notifyEmail,
    emailRecipients: initial.emailRecipients ? recipients : initial.emailRecipients,
    ...target ? { target } : {},
    ...modelOptions ? { model: modelChosen ? model : initial.model } : {}
  };
  const changes = reviseChanges(p.summary, current, def);
  const dirty = changes !== null || p.hostChanged === true;
  const flowMissing = p.summary.flow_missing === true && !target;
  const canSave = dirty && !p.busy && !flowMissing;
  const writtenTrigger = changes && !("errors" in changes) && changes.trigger && scheduleTrigger ? changes.trigger : null;
  const scheduleChanged = Boolean(writtenTrigger);
  const described = useSchedulePreview(writtenTrigger, p.previewSchedule);
  const requestCancel = () => {
    if (!p.onCancel)
      return;
    if (dirty)
      setAsking(true);
    else
      p.onCancel();
  };
  const gatewayModes = catalog ? inheritedToolModes(catalog, {}, "session") : null;
  const flowOwnTools = def !== null && initial.tools === null;
  const pickChoice = (next) => {
    if (next === "per_tool" && catalog && def && gatewayModes && !perTool) {
      const prefill = initial.toolPolicy ? automationToolModes(catalog, def) : flowOwnTools ? gatewayModes : automationToolModes(catalog, def, choice === "ask" ? "ask" : choice === "auto" ? "auto" : def.policy.tool_approval);
      setPerTool({ prefill, modes: prefill });
    }
    setChoice(next);
  };
  const perToolLayer = () => {
    const out = {};
    if (!perTool || !catalog || !gatewayModes)
      return out;
    for (const item of catalog)
      if (item.offered && perTool.modes[item.name] !== gatewayModes[item.name])
        out[item.name] = perTool.modes[item.name];
    return out;
  };
  const setLayer = (layer) => {
    if (!perTool || !catalog || !gatewayModes)
      return;
    const next = {};
    for (const item of catalog) {
      const m = layer[item.name];
      next[item.name] = !item.offered ? "off" : m === "off" || m === "ask" || m === "auto" ? m : gatewayModes[item.name];
    }
    setPerTool({ ...perTool, modes: next });
  };
  const usable = emailUsable(p.emailStatus);
  const units = d && d.unit === "s" ? [EVERY_UNIT_SECONDS, ...EVERY_UNITS] : EVERY_UNITS;
  const dialog = p.presentation === "dialog";
  if (dialog && !p.onCancel)
    throw new Error(`AutomationReviseForm presentation="dialog" needs onCancel (the dialog's only way out).`);
  const dialogId = `${base}-dialog`;
  const headingText = p.heading ?? W.heading;
  const form = _jsxs19("form", { ref: formRef, className: "af-auto__revise", "data-presentation": dialog ? "dialog" : "inline", ...openSection ? { "data-open-section": openSection } : {}, "aria-labelledby": dialog ? `${dialogId}-title` : `${base}-heading`, "aria-busy": p.busy, onSubmit: (e) => {
    e.preventDefault();
    if (canSave)
      p.onSubmit(current);
  }, onKeyDown: (e) => {
    if (e.key !== "Escape" || !p.onCancel || e.defaultPrevented)
      return;
    if (e.target?.type === "search")
      return;
    e.preventDefault();
    if (asking)
      keepEditing();
    else
      requestCancel();
  }, children: [dialog ? null : p.heading === null ? _jsx20("span", { id: `${base}-heading`, hidden: true, children: W.heading }) : _jsxs19("h3", { className: "af-auto__form-title", id: `${base}-heading`, children: [_jsx20(Icon, { name: "edit", size: 14 }), " ", headingText] }), _jsxs19(EditSection, { id: "what", base, children: [_jsxs19("label", { className: "af-edit__field", htmlFor: `${base}-title`, children: [_jsx20("span", { className: "af-edit__label", children: W.fields.title }), _jsx20("input", { id: `${base}-title`, name: "title", value: title, required: true, "data-af-autofocus": "", disabled: p.busy, onChange: (e) => setTitle(e.target.value) })] }), hasTask ? _jsxs19("label", { className: "af-edit__field", htmlFor: `${base}-prompt`, children: [_jsx20("span", { className: "af-edit__label", children: W.fields.task }), _jsx20("textarea", { id: `${base}-prompt`, name: "prompt", value: task, rows: Math.min(10, Math.max(3, task.split("\n").length + 1)), required: true, disabled: p.busy, onChange: (e) => setTask(e.target.value) })] }) : null, def && p.workflowPickerOptions ? _jsx20("div", { className: "af-edit__field af-edit__flow", "data-field": "flow", children: _jsx20(AutomationWorkflowPicker, { target: target || def.target, options: p.workflowPickerOptions, onChange: setTarget, currentSuffix: flowMissing ? W.flow_not_installed_suffix : void 0 }) }) : null, flowMissing ? (
    // Without a flow picker the person cannot choose here: only the fact.
    _jsxs19("p", { className: "af-edit__note is-warning", role: "alert", "data-flow-missing": "true", children: [_jsx20(Icon, { name: "warning", size: 14, className: "af-edit__note-icon" }), _jsx20("span", { children: def && p.workflowPickerOptions ? W.flow_not_installed : W.flow_not_installed_short })] })
  ) : null] }), modelOptions ? _jsx20(EditSection, { id: "model", base, children: _jsx20("div", { className: "af-edit__field af-edit__model", "data-field": "model", children: _jsx20(ProviderModelPicker, { ...modelOptions, layout: "compact", optionsDisclosure: true, enableSpeculation: true, defaultModeLabel: modelOptions.defaultModeLabel || AUTOMATION_MODEL_DEFAULT_LABEL, inheritLabel: modelOptions.defaultModeLabel || AUTOMATION_MODEL_DEFAULT_LABEL, savedUnavailableText: W.model_not_listed, savedUnavailableSuffix: W.model_not_listed_suffix, errorWords: W.model_errors, providerLabel: W.fields.provider, modelLabel: W.fields.model, optionsLabel: W.fields.reasoning_and_speed, value: model, onChange: (next, meta) => {
    setModel(next);
    if (!meta?.automatic)
      setModelChosen(true);
  }, disabled: p.busy }) }) }) : null, _jsx20(EditSection, { id: "schedule", base, children: emailTrigger ? _jsxs19("div", { className: "af-edit__field", "data-field": "interval", children: [_jsx20(AfEveryFields, { amount, unit, units, onAmount: setAmount, onUnit: setUnit, label: EMAIL_TEXT.every_label, disabled: p.busy }), _jsx20("p", { className: "af-edit__hint", "data-email-rule": "interval", children: EMAIL_TEXT.interval_rule })] }) : scheduleTrigger && kind !== null ? _jsxs19("div", { className: "af-edit__schedule", "data-field": "calendar", "data-kind": kind, children: [_jsx20(AfScheduleKind, { presentation: "select", name: `${base}-kind`, value: kind, options: editScheduleKinds(initialKind), onChange: (k) => setKind(k), disabled: p.busy }), kind === "every" ? _jsx20("div", { className: "af-edit__field", "data-field": "interval", children: _jsx20(AfEveryFields, { amount, unit, units, onAmount: setAmount, onUnit: setUnit, disabled: p.busy }) }) : calendar ? _jsx20(AfCalendarRuleFields, { value: calendar, onChange: (next) => setCalState((prev) => withCalendarRule(prev, next)), idBase: base, disabled: p.busy }) : null, scheduleChanged ? _jsx20(ChangedScheduleLine, { state: described, kind }) : _jsxs19(_Fragment8, { children: [kind !== "every" ? _jsx20(AfTimeZoneLine, { timeZone: p.summary.time_zone, whose: "automation" }) : null, _jsx20("p", { className: "af-edit__served", "data-preview": "current", children: p.summary.schedule_text })] })] }) : trig.source_id === "manual" ? _jsx20("p", { className: "af-edit__hint", "data-schedule": "manual", children: W.no_schedule_manual }) : _jsx20("p", { className: "af-edit__hint", "data-schedule": "event", children: W.no_schedule }) }), _jsxs19(EditSection, { id: "memory", base, children: [_jsx20(AfSwitch, { variant: "row", action: "memory", label: W.fields.memory_switch, description: contextMode === "growing" ? W.fields.memory_on : W.fields.memory_off, checked: contextMode === "growing", busy: p.busy, onChange: (on) => setContextMode(on ? "growing" : "independent") }), contextMode === "growing" ? _jsxs19("label", { className: "af-edit__field", htmlFor: `${base}-budget`, children: [_jsx20("span", { className: "af-edit__label", children: W.fields.memory_budget }), _jsx20("input", { id: `${base}-budget`, name: "growing_max_tokens", type: "number", inputMode: "numeric", min: 1, step: 1, value: budget, disabled: p.busy, onChange: (e) => setBudget(e.target.value) }), _jsx20("span", { className: "af-edit__hint", children: W.fields.memory_budget_hint })] }) : null] }), def ? _jsxs19(EditSection, { id: "tools", base, children: [_jsx20(AfSegmented, { action: "tool-choice", ariaLabel: W.sections.tools.title, value: choice, disabled: p.busy, onChange: pickChoice, options: [
    { value: "auto", label: W.tools.auto },
    { value: "ask", label: W.tools.ask },
    ...catalog ? [{ value: "per_tool", label: W.tools.per_tool }] : []
  ] }), choice === "per_tool" && perTool && catalog && gatewayModes ? _jsxs19(_Fragment8, { children: [flowOwnTools ? _jsxs19("p", { className: "af-edit__note", "data-tools-replace-flow": "", children: [_jsx20(Icon, { name: "info", size: 14, className: "af-edit__note-icon is-info" }), _jsx20("span", { children: W.tools_replace_flow })] }) : null, _jsx20("div", { className: "af-edit__tools", "data-field": "per-tool", children: _jsx20(ToolModeEditor, { catalog, layer: "session", value: perToolLayer(), inherited: gatewayModes, onChange: setLayer, compact: true, disabled: p.busy }) })] }) : null] }) : null, typeof initial.notifyEmail === "boolean" && initial.emailRecipients ? _jsxs19(EditSection, { id: "results", base, note: !usable ? _jsx20(AfEmailSetupNotice, { status: p.emailStatus, onOpenMyEmail: p.onOpenMyEmail }) : void 0, children: [_jsx20(AfSwitch, { variant: "row", action: "notify-email", label: EMAIL_TEXT.notify_label, description: EMAIL_TEXT.notify_hint, checked: emailResult, busy: p.busy, unavailableReason: !usable && !initial.notifyEmail ? EMAIL_TEXT.not_set_up : null, onChange: setEmailResult }), emailResult ? _jsxs19("div", { className: "af-edit__field", "data-field": "email-recipients", children: [_jsx20("span", { className: "af-edit__label", id: `${base}-recipients`, children: EMAIL_TEXT.recipients_legend }), _jsx20(AfSegmented, { action: "email-recipients", labelledBy: `${base}-recipients`, value: recipients.mode, disabled: p.busy, onChange: (mode) => setRecipients((r) => ({ ...r, mode })), options: [
    { value: "self", label: EMAIL_TEXT.recipients_self },
    { value: "list", label: EMAIL_TEXT.recipients_list, disabled: !usable && initial.emailRecipients.mode !== "list" }
  ] }), recipients.mode === "list" ? _jsxs19(_Fragment8, { children: [_jsx20("textarea", { name: "email_recipient_list", "aria-label": EMAIL_TEXT.recipients_list, rows: 2, spellCheck: false, value: recipients.addresses, disabled: p.busy || !usable && initial.emailRecipients.mode !== "list", onChange: (e) => {
    const addresses = e.target.value;
    setRecipients((r) => ({ ...r, addresses }));
  } }), _jsx20("span", { className: "af-edit__hint", children: EMAIL_TEXT.recipients_hint })] }) : null] }) : null] }) : null, p.errors.length ? _jsx20("ul", { className: "af-auto__form-errors", role: "alert", children: p.errors.map((e) => _jsx20("li", { children: e }, e)) }) : null, _jsx20("div", { className: `af-edit__bar${asking ? " is-asking" : ""}`, "data-asking": asking ? "true" : "false", children: asking ? _jsxs19(_Fragment8, { children: [_jsx20("p", { className: "af-edit__bar-note af-edit__bar-question", role: "alert", children: W.discard_question }), _jsxs19("div", { className: "af-edit__bar-actions", children: [_jsx20("button", { type: "button", className: "af-btn af-btn--secondary", "data-action": "edit-keep", autoFocus: true, onClick: keepEditing, children: _jsx20(ButtonLabel, { icon: "edit", label: W.keep_editing }) }), _jsx20("button", { type: "button", className: "af-btn af-btn--danger", "data-action": "edit-discard", onClick: () => p.onCancel?.(), children: _jsx20(ButtonLabel, { icon: "trash", label: W.discard_changes }) })] })] }) : _jsxs19(_Fragment8, { children: [_jsx20("p", { className: "af-edit__bar-note", children: W.apply_note }), _jsxs19("div", { className: "af-edit__bar-actions", children: [p.onCancel ? _jsx20("button", { type: "button", ref: cancelRef, className: "af-btn af-btn--secondary", "data-action": "edit-cancel", onClick: requestCancel, children: _jsx20(ButtonLabel, { icon: "x", label: W.cancel }) }) : null, _jsx20("button", { type: "submit", className: "af-btn af-btn--primary", "data-action": "edit-save", disabled: !canSave, "aria-busy": p.busy, children: _jsx20(ButtonLabel, { icon: "check", label: p.submitLabel ?? W.save }) })] })] }) })] });
  if (!dialog)
    return form;
  return _jsx20(AfModal, { open: true, onClose: requestCancel, title: headingText, id: dialogId, closeOnBackdrop: false, closeOnEscape: false, closeLabel: W.cancel, className: "af-edit-dialog", children: form });
}

// dist/automations/AutomationPanel.js
var STATUS_ICONS = {
  active: "play",
  paused: "pause",
  completed: "check",
  failed: "error",
  archived: "archive"
};
function AutomationStateLabel(props) {
  const status = String(props.status);
  const icon = STATUS_ICONS[status];
  return _jsxs20("span", { className: `af-auto__status af-auto__status--${status}${props.className ? ` ${props.className}` : ""}`, "data-state": status, children: [_jsx21("span", { className: "af-auto__status-word", children: STATUS_LABELS[status] ?? status }), icon ? _jsx21(Icon, { name: icon, size: props.iconSize ?? 11, className: "af-auto__status-icon" }) : null] });
}
var DISCUSS_LABEL = "Discuss this run";
var plainTextRenderer = (text2) => _jsx21("div", { className: "af-auto-text", "data-unformatted": "true", children: text2 });
function toApiError(e) {
  if (isApiError(e))
    return e;
  const message = e && typeof e === "object" && "message" in e ? String(e.message) : String(e);
  return { status: 0, code: "client_error", message };
}
function WrappingPath(props) {
  const parts = props.path.split(/(?<=[/\\_-])/);
  return _jsx21("code", { className: "af-auto__path-text", children: parts.map((part, i) => _jsxs20(React6.Fragment, { children: [part, i < parts.length - 1 ? _jsx21("wbr", {}) : null] }, i)) });
}
function triggerSourceProblem(summary, sources) {
  const t = summary.trigger;
  const src = sources.find((x) => x.id === t.source_id && x.version === t.source_version);
  if (!src)
    return `This gateway does not list the trigger source ${t.source_id}@${t.source_version}.`;
  if ("available" in src && src.available === false)
    return `Trigger source ${t.source_id}@${t.source_version} is unavailable${src.unavailable_reason ? `: ${src.unavailable_reason}` : "."}`;
  return null;
}
function automationFailedNote(s) {
  if (s.status !== "failed")
    return null;
  const reason = typeof s.failed_reason === "string" && s.failed_reason.trim() ? s.failed_reason : null;
  const explain = automationControls(s, [], false).resume.enabled ? AUTOMATION_EDIT_WORDS.failed.explain : null;
  return explain || reason ? { explain, reason } : null;
}
function automationPausedNote(s) {
  return s.status === "paused" && typeof s.paused_reason === "string" && s.paused_reason.trim() ? s.paused_reason : null;
}
function automationNotice(s, editSections) {
  const F = AUTOMATION_EDIT_WORDS.failed;
  const c = automationControls(s, [], false);
  const resume = (label, hint, icon) => c.resume.enabled ? { kind: "command", command: CONTROL_COMMANDS.resume, label, hint, icon } : null;
  if (s.status === "failed") {
    const note = automationFailedNote(s);
    if (!note)
      return null;
    const text2 = note.explain ?? note.reason;
    return { fact: "failed", tone: "error", icon: "error", text: text2, served: note.explain === null, reason: note.explain !== null ? note.reason : null, action: resume(F.restart, F.restart_hint, "refresh") };
  }
  if (s.status === "paused") {
    const why = automationPausedNote(s);
    if (!why)
      return null;
    const action = s.flow_missing === true ? editSections?.has("what") ? { kind: "edit", section: "what", label: CONTROL_LABELS.revise, hint: F.edit_flow_hint, icon: CONTROL_ICONS.revise } : null : resume(F.turn_on, CONTROL_HINTS.resume, CONTROL_ICONS.resume);
    return { fact: "paused_reason", tone: "warning", icon: "pause", text: why, served: true, action };
  }
  if (s.status === "archived") {
    return {
      fact: "archived",
      tone: "neutral",
      icon: "archive",
      text: AUTOMATION_EDIT_WORDS.header.archived,
      served: false,
      action: c.unarchive.enabled ? { kind: "command", command: CONTROL_COMMANDS.unarchive, label: CONTROL_LABELS.unarchive, hint: CONTROL_HINTS.unarchive, icon: CONTROL_ICONS.unarchive } : null
    };
  }
  return null;
}
function AutomationNoticeLine(props) {
  const st = props.state ?? {};
  const a = props.onAction ? props.notice.action : null;
  const bare = props.notice.fact === "failed" && !a && !props.notice.served;
  if (bare && !props.notice.reason)
    return null;
  const n = bare ? { ...props.notice, text: props.notice.reason, served: true, reason: null } : props.notice;
  const toneClass = n.tone === "error" ? "af-auto__failed" : n.tone === "warning" ? "af-auto__note af-auto__note--warning" : "af-auto__note";
  return _jsxs20("div", { className: `${toneClass} af-auto__notice-line`, role: "note", "data-fact": n.fact, children: [_jsx21(Icon, { name: n.icon, size: 14, className: "af-auto__btn-icon" }), _jsxs20("span", { className: "af-auto__notice-words", children: [_jsx21("span", { "data-fact": n.fact === "failed" && n.served ? "failed_reason" : void 0, children: n.text }), n.reason ? _jsx21("span", { "data-fact": "failed_reason", children: n.reason }) : null, st.error ? _jsx21("span", { className: "af-auto__notice-error", role: "alert", "data-fact": "notice_error", children: st.error }) : null] }), a ? _jsxs20("button", { type: "button", className: "af-auto__btn af-auto__btn--primary af-auto__notice-btn", "data-action": a.kind === "edit" ? "notice-edit" : `notice-${a.command === CONTROL_COMMANDS.unarchive ? "unarchive" : n.fact === "failed" ? "restart" : "resume"}`, disabled: props.disabled || st.busy === true, "aria-busy": st.busy === true || void 0, title: a.hint, "aria-description": a.hint, onClick: () => props.onAction?.(a), children: [_jsx21(Icon, { name: st.busy ? "loader" : a.icon, size: 14, className: "af-auto__btn-icon" }), _jsx21("span", { children: a.label })] }) : null] });
}
function useAutomationNoticeAction(summary, ids, onCommand, openEdit, nowMs) {
  const [st, setSt] = useState9(null);
  const done = st?.done;
  useEffect10(() => {
    if (!done)
      return;
    const t = setTimeout(() => setSt(null), NOTICE_MS);
    return () => clearTimeout(t);
  }, [done]);
  const mine = st && st.id === summary.automation_id ? st : null;
  const F = AUTOMATION_EDIT_WORDS.failed;
  const state = mine ? {
    busy: mine.busy === true,
    error: mine.error ?? null,
    // The next run once the refreshed summary serves it active ("Back on." until then).
    done: mine.done === CONTROL_COMMANDS.resume ? summary.status === "active" ? fillWords(F.restarted, { when: nextRunLabel(summary, nowMs ?? Date.now()) }) : F.back_on : mine.done ? COMMAND_NOTICES[mine.done] ?? null : null
  } : {};
  const onAction = (a) => {
    if (a.kind === "edit") {
      openEdit(a.section);
      return;
    }
    const id = summary.automation_id;
    const signature = `command:${a.command}`;
    setSt({ id, busy: true });
    onCommand(a.command, void 0, { command_id: ids.idFor(signature) }).then(() => {
      ids.settle(signature, { ok: true });
      setSt({ id, done: a.command });
    }, (error) => {
      ids.settle(signature, { ok: false, error });
      const e = toApiError(error);
      setSt({ id, error: e.message.trim() || apiErrorText(e).title });
    });
  };
  return { state, onAction };
}
var fillWords = (s, values) => s.replace(/\{(\w+)\}/g, (_m, k) => String(values[k] ?? ""));
function HeaderChip(props) {
  const inner = _jsxs20(_Fragment9, { children: [_jsx21(Icon, { name: props.icon, size: 13, className: "af-auto__chip-icon" }), _jsx21("span", { className: "af-auto__chip-text", children: props.text })] });
  return _jsx21("li", { className: "af-auto__chip", "data-fact": props.fact, children: props.onClick ? _jsx21(AfChipButton, { tone: props.tone ?? "neutral", title: props.title, ariaLabel: props.ariaLabel ?? props.title, onClick: props.onClick, ...props.action ? { action: props.action } : {}, children: inner }) : _jsx21(AfChip, { tone: props.tone ?? "neutral", title: props.title, children: inner }) });
}
function AutomationHeader(props) {
  const s = props.summary;
  const d = props.definition;
  const W2 = AUTOMATION_EDIT_WORDS.header;
  const problem = triggerSourceProblem(s, props.triggerSources);
  const nowMs = props.nowMs ?? Date.now();
  const notice = automationNotice(s, props.editSections);
  const taskValue = d?.target.input_data?.prompt;
  const task = typeof taskValue === "string" ? taskValue.trim() : "";
  const rule = triggerSummary(s.trigger, s, { connections: props.triggerConnections, mailboxes: props.mailboxes });
  const nextShown = Boolean(s.next_run_at && s.next_run_local);
  const growing = s.context_mode === "growing";
  const budget = d?.context.mode === "growing" ? Number(d.context.growing?.max_tokens ?? DEFAULT_GROWING_MAX_TOKENS) : null;
  const model = d ? automationModelFrom(d.target.input_data) : null;
  const E = AUTOMATION_EDIT_WORDS.edit;
  const sections = props.onEditSection ? props.editSections : void 0;
  const edit = (section, title) => sections?.has(section) ? { title: `${title}
${W2.change_hint}`, onClick: () => props.onEditSection?.(section), action: `edit-${section}` } : { title };
  const tools = d ? d.policy.tool_policy ? E.tools.per_tool : d.policy.tool_approval === "ask" ? E.tools.ask : d.policy.tool_approval === "auto" ? E.tools.auto : String(d.policy.tool_approval) : null;
  const results = d ? notifyLabel(d.notify) : null;
  const modelWords = model ? model.provider && model.model ? `${model.provider} / ${model.model}` : props.defaultModelLabel || E.model_default : null;
  const taskLine = task.split("\n")[0] ?? "";
  return _jsxs20("header", { className: "af-auto__head", children: [_jsxs20("div", { className: "af-auto__titlebar", children: [_jsx21("h2", { className: "af-auto__title", id: props.titleId, tabIndex: -1, title: s.title, children: s.title }), _jsx21(AutomationStateLabel, { status: s.status }), s.legacy ? _jsx21("span", { className: "af-auto__legacy", children: "Legacy schedule" }) : null] }), props.controls ? _jsx21("div", { className: "af-auto__actionrow", children: props.controls }) : null, _jsxs20("ul", { className: "af-auto__chips", "aria-label": W2.parameters, children: [task ? _jsx21(HeaderChip, { fact: "task", icon: "compose", text: taskLine, ...edit("what", fillWords(W2.task_title, { task })) }) : null, props.workflowLabel ? _jsx21(HeaderChip, { fact: "workflow", icon: "branch", text: props.workflowLabel, ...edit("what", fillWords(W2.flow_title, { name: props.workflowLabel })) }) : null, _jsx21(HeaderChip, { fact: "trigger", icon: "clock", text: rule, tone: problem ? "warning" : "neutral", ...edit("schedule", [fillWords(W2.when_title, { rule }), problem].filter(Boolean).join("\n")) }), nextShown ? _jsx21(HeaderChip, { fact: "next", icon: "playCircle", text: fillWords(W2.next, { when: relativeIn(String(s.next_run_at), nowMs) }), title: fillWords(W2.next_title, { when: nextRunLabel(s, nowMs) }) }) : null, _jsx21(HeaderChip, { fact: "context", icon: "book", text: growing ? E.fields.memory_switch : W2.memory_off, ...edit("memory", growing ? budget !== null ? fillWords(W2.memory_on_title, { tokens: budget.toLocaleString("en-US") }) : E.fields.memory_on : E.fields.memory_off) }), model && modelWords ? _jsx21(HeaderChip, { fact: "model", icon: "sparkle", text: modelWords, ...edit("model", fillWords(W2.model_title, { model: automationModelWords(model, props.defaultModelLabel) })) }) : null, tools ? _jsx21(HeaderChip, { fact: "tools", icon: "wrench", text: tools, ...edit("tools", fillWords(W2.tools_title, { tools })) }) : null, results ? _jsx21(HeaderChip, { fact: "results", icon: "inbox", text: results, ...edit("results", fillWords(W2.results_title, { results })) }) : null, props.extraChip ? _jsx21(HeaderChip, { fact: "workspaces", action: "open-workspaces", icon: "board", text: props.extraChip.label, title: props.extraChip.title ?? props.extraChip.label, onClick: props.extraChip.onClick }) : null, s.workspace_root && props.onOpenWorkspace ? (
    // The folder's path is under Details (UX review 2026-10-25 #4: no paths in the person's view).
    _jsx21(HeaderChip, { fact: "workspace", action: "open-workspace", icon: "folder", text: W2.files, title: W2.files_title, onClick: () => props.onOpenWorkspace?.(s.automation_id) })
  ) : null] }), props.noticeState?.done ? _jsxs20("p", { className: "af-auto__note af-auto__note--ok", role: "status", "data-fact": "notice_done", children: [_jsx21(Icon, { name: "check", size: 14, className: "af-auto__btn-icon" }), _jsx21("span", { children: props.noticeState.done })] }) : notice ? _jsx21(AutomationNoticeLine, { notice, state: props.noticeState, disabled: props.busy, onAction: props.onNoticeAction }) : null] });
}
function AutomationDefinitionBlock(props) {
  const d = props.definition;
  const render = props.renderText ?? plainTextRenderer;
  const task = d.target.input_data.prompt;
  const retry = d.policy.retry;
  const approval = d.policy.tool_approval;
  return _jsx21("div", { className: "af-auto__definition", "data-definition-revision": d.revision, children: _jsxs20("dl", { className: "af-auto__facts", children: [_jsx21("dt", { children: "Flow" }), _jsx21("dd", { "data-def": "target", children: _jsx21("code", { children: d.target.workflow_id }) }), typeof task === "string" && task ? _jsxs20(_Fragment9, { children: [_jsx21("dt", { children: "Task" }), _jsx21("dd", { "data-def": "prompt", children: render(task) })] }) : null, _jsx21("dt", { children: "Model" }), _jsx21("dd", { "data-def": "model", children: automationModelWords(automationModelFrom(d.target.input_data), props.defaultModelLabel) }), _jsx21("dt", { children: "Trigger" }), _jsxs20("dd", { "data-def": "trigger", children: [triggerSummary(d.trigger, props.served, { connections: props.triggerConnections, mailboxes: props.mailboxes }), isEmailTrigger(d.trigger) ? _jsx21("div", { className: "af-auto__hint", "data-def": "email_rule", children: emailTriggerLabel(d.trigger.config) }) : null] }), _jsx21("dt", { children: "Exact configuration" }), _jsx21("dd", { "data-def": "trigger_config", children: _jsx21("pre", { className: "af-auto__json", children: JSON.stringify(d.trigger.config, null, 2) }) }), _jsx21("dt", { children: "Context" }), _jsxs20("dd", { "data-def": "context", children: [contextLabel(d.context.mode), d.context.mode === "growing" ? ` \xB7 ${Number(d.context.growing?.max_tokens ?? 5e4).toLocaleString()} tokens` : ""] }), _jsx21("dt", { children: "Tools" }), _jsx21("dd", { "data-def": "tool_approval", children: d.policy.tool_policy ? AUTOMATION_EDIT_WORDS.edit.tools.per_tool : approval === "ask" ? "Ask before each tool call" : approval === "auto" ? "Run without asking" : String(approval) }), _jsx21("dt", { children: "Notify" }), _jsx21("dd", { "data-def": "notify", children: notifyLabel(d.notify) }), d.notify?.channels.includes("email") ? _jsxs20(_Fragment9, { children: [_jsx21("dt", { children: "Recipients" }), _jsx21("dd", { "data-def": "email_recipients", children: emailRecipientsLabel(d.notify.recipients) })] }) : null, _jsx21("dt", { children: "Retries" }), _jsxs20("dd", { "data-def": "retry", children: [retry.max_attempts, " ", retry.max_attempts === 1 ? "attempt" : "attempts", ", backoff ", retry.backoff.initial, " \xD7", retry.backoff.factor, " up to ", retry.backoff.max] }), d.workspace_root ? _jsxs20(_Fragment9, { children: [_jsx21("dt", { children: "Folder" }), _jsx21("dd", { "data-def": "workspace", children: _jsx21(WrappingPath, { path: d.workspace_root }) })] }) : null, props.workspaces ? _jsxs20(_Fragment9, { children: [_jsx21("dt", { children: "Workspaces" }), _jsx21("dd", { "data-def": "workspaces", children: props.workspaces })] }) : null, _jsx21("dt", { children: "Revision" }), _jsx21("dd", { "data-def": "revision", children: d.revision })] }) });
}
function AutomationDetailsDialog(props) {
  const detail = props.summary.status === "failed" && typeof props.summary.failed_detail === "string" ? props.summary.failed_detail.trim() : "";
  return _jsxs20(AfModal, { open: props.open, onClose: props.onClose, size: "narrow", className: "af-auto__details-dialog", title: fillWords(AUTOMATION_EDIT_WORDS.header.details_title, { title: props.summary.title }), children: [detail ? _jsxs20("div", { className: "af-auto__technical", "data-fact": "failed_detail", children: [_jsx21("p", { className: "af-auto__technical-label", children: AUTOMATION_EDIT_WORDS.failed.technical }), _jsx21("pre", { className: "af-auto__technical-text", children: detail })] }) : null, props.children] });
}
var SPEC = automation_controls_default;
var CONTROL_LABELS = SPEC.labels;
var CONTROL_ICONS = {
  active: "play",
  pause: "pause",
  resume: "play",
  run_now: SPEC.icons.run_now.name,
  stop_current: "stop",
  revise: "edit",
  archive: "archive",
  unarchive: "unarchive",
  discuss: "chat"
};
var CONTROL_HINTS = SPEC.hints;
var RUN_NOW_ONE_LINE = SPEC.run_now_one_line;
var RUN_NOW_GLYPH = SPEC.icons.run_now;
var ATTENTION_GLYPH = SPEC.icons.attention;
var ATTENTION_TEXT = SPEC.attention;
function attentionBadgeTooltip(waiting, results) {
  const t = SPEC.attention;
  const lines = [];
  if (waiting === 1)
    lines.push(t.waiting_one);
  else if (waiting > 1)
    lines.push(t.waiting_many.replace("{n}", String(waiting)));
  if (results === 1)
    lines.push(t.result_one);
  else if (results > 1)
    lines.push(t.result_many.replace("{n}", String(results)));
  return lines.length ? [...lines, t.open_hint].join("\n") : "";
}
function attentionBadgeLabel(total) {
  return total > 0 ? SPEC.attention.label.replace("{n}", String(total)) : "";
}
var RUN_NOW_NEXT_RUN_LINE = SPEC.run_now_next_run_line;
var RUN_NOW_GROWING_LINE = SPEC.run_now_growing_line;
function controlHint(id, summary) {
  const lines = [CONTROL_HINTS[id]];
  if (id === "run_now" && summary) {
    if (summary.next_run_local)
      lines.push(RUN_NOW_NEXT_RUN_LINE.replace("{time}", formatServedLocal(summary.next_run_local, summary.time_zone)));
    if (summary.context_mode === "growing")
      lines.push(RUN_NOW_GROWING_LINE);
  }
  return lines.join("\n");
}
function disabledReasons(controls, shown, idBase) {
  const byReason = /* @__PURE__ */ new Map();
  for (const id of shown) {
    const st = controls[id];
    if (st.enabled)
      continue;
    const reason = st.reason ?? "Not available now.";
    byReason.set(reason, [...byReason.get(reason) ?? [], id]);
  }
  const lines = [];
  const describedBy = {};
  [...byReason.entries()].forEach(([reason, ids], i) => {
    const id = `${idBase}-why-${i}`;
    lines.push({ id, text: `${ids.map((c) => CONTROL_LABELS[c]).join(", ")}: ${reason}` });
    for (const c of ids)
      describedBy[c] = id;
  });
  return { lines, describedBy };
}
function IconLabel(props) {
  return _jsxs20(_Fragment9, { children: [_jsx21(Icon, { name: props.icon, size: 14, className: "af-auto__btn-icon" }), _jsx21("span", { children: props.label })] });
}
function AutomationControlsBar(p) {
  const c = automationControls(p.summary, p.occurrences, p.busy);
  const archived = p.summary.status === "archived";
  const runId = p.summary.current_occurrence ? "stop_current" : "run_now";
  const stopped = p.summary.status === "failed";
  const shown = ["active", ...stopped ? [] : [runId], "revise", archived ? "unarchive" : "archive"];
  const why = disabledReasons(c, shown, p.idBase ?? `af-auto-${p.summary.automation_id}`);
  const btn = (id, onClick, extra) => {
    const hint = controlHint(id, p.summary);
    const label = extra?.label ?? CONTROL_LABELS[id];
    return _jsx21("button", { type: "button", className: `af-auto__btn${extra?.tone ? ` af-auto__btn--${extra.tone}` : ""}`, "data-action": extra?.action ?? id, disabled: !c[id].enabled, title: c[id].enabled ? hint : `${c[id].reason}
${hint}`, "aria-label": label, "aria-description": hint, "aria-describedby": why.describedBy[id], "aria-pressed": extra?.pressed, onClick, children: _jsx21(IconLabel, { icon: CONTROL_ICONS[id], label }) }, id);
  };
  return _jsxs20("div", { className: "af-auto__controls-wrap", children: [_jsxs20("div", { className: "af-auto__actionbar", children: [_jsxs20("div", { className: "af-auto__controls", role: "toolbar", "aria-label": "Automation controls", children: [_jsx21(AfSwitch, { className: "af-auto__switch", action: "active", label: CONTROL_LABELS.active, checked: p.summary.status === "active", unavailableReason: c.active.enabled ? null : c.active.reason ?? "Not available now.", describedBy: why.describedBy.active, busy: p.busy, hint: controlHint("active", p.summary), onChange: () => p.onCommand(activeToggleCommand(p.summary)) }, "active"), stopped ? null : runId === "run_now" ? btn("run_now", () => p.onCommand(CONTROL_COMMANDS.run_now), { tone: "primary" }) : btn("stop_current", () => p.onCommand(CONTROL_COMMANDS.stop_current), { tone: "danger" }), btn("revise", p.onToggleRevise, { pressed: p.reviseOpen, action: "edit" }), p.onOpenDetails ? _jsx21("button", { type: "button", className: "af-auto__btn", "data-action": "details", "aria-haspopup": "dialog", "aria-expanded": p.detailsOpen === true, "aria-label": AUTOMATION_EDIT_WORDS.header.details, title: AUTOMATION_EDIT_WORDS.header.details_hint, onClick: p.onOpenDetails, children: _jsx21(IconLabel, { icon: "info", label: AUTOMATION_EDIT_WORDS.header.details }) }) : null, archived ? btn("unarchive", () => p.onCommand(CONTROL_COMMANDS.unarchive)) : btn("archive", p.onAskArchive, { label: "Archive\u2026" })] }), _jsx21("span", { className: `af-auto__notice${p.notice ? " af-auto__notice--on" : ""}`, role: "status", tabIndex: -1, children: p.notice ? _jsxs20(_Fragment9, { children: [_jsx21(Icon, { name: "check", size: 13 }), _jsx21("span", { className: "af-auto__notice-text", children: p.notice }), p.onDismissNotice ? _jsx21("button", { type: "button", className: "af-auto__icon-btn af-auto__icon-btn--bare", "data-action": "dismiss-notice", "aria-label": "Dismiss", title: "Dismiss", onClick: p.onDismissNotice, children: _jsx21(Icon, { name: "x", size: 12 }) }) : null] }) : null })] }), why.lines.length ? _jsx21("p", { className: "af-auto__reasons af-auto__sr-only", children: why.lines.map((l) => _jsx21("span", { id: l.id, children: l.text }, l.id)) }) : null, p.confirmingArchive && !archived ? _jsxs20("div", { className: "af-auto__confirm", role: "group", "aria-label": "Confirm archive", children: [_jsxs20("p", { children: ["Archive \u201C", p.summary.title, "\u201D? Its history stays readable; it will not run again. The current run, if any, finishes."] }), _jsxs20("div", { className: "af-auto__row", children: [_jsx21("button", { type: "button", className: "af-auto__btn af-auto__btn--danger", "data-action": "archive-confirm", disabled: !c.archive.enabled, onClick: () => p.onCommand(CONTROL_COMMANDS.archive), children: _jsx21(IconLabel, { icon: "archive", label: "Archive" }) }), _jsx21("button", { type: "button", className: "af-auto__btn", "data-action": "archive-cancel", onClick: p.onCancelArchive, children: _jsx21(IconLabel, { icon: "x", label: "Keep it" }) })] })] }) : null] });
}
function taskOfTurn(userTurn, task) {
  const t = typeof task === "string" ? task.trim() : "";
  const turn = typeof userTurn === "string" ? userTurn : "";
  const nl = turn.indexOf("\n");
  if (!t || nl < 0 || !turn.startsWith("["))
    return null;
  const rest = turn.slice(nl + 1);
  return rest === t || rest.startsWith(`${t}
`) ? t : null;
}
function occurrenceStartWords(row) {
  const source = String(row.trigger?.source_id || "");
  if (source === "schedule")
    return "on schedule";
  if (source === "manual")
    return "run by hand";
  if (source.startsWith("email"))
    return "new mail";
  return source ? "something arrived" : "";
}
var RECEIVED_LABEL = "What the agent received";
function notifyShown(row) {
  if (!row.notify)
    return false;
  const sent = (row.notify.body || "").trim() || (row.notify.title || "").trim();
  const answer = (row.answer || "").trim();
  return !answer || sent !== answer;
}
function fieldValue(form, name) {
  const el = form.elements.namedItem(name);
  return el && typeof el.value === "string" ? el.value.trim() : "";
}
var TOOL_APPROVAL_HEADING = "The automation wants to use these tools:";
function WaitAnswerForm(p) {
  const w = p.wait;
  const promptId = `${p.idBase}-${w.run_id}-${w.wait_key}-prompt`;
  const answer = (payload) => p.onAnswerWait(w.run_id, w.wait_key, payload);
  const render = p.renderText ?? plainTextRenderer;
  const head = (fallback) => _jsxs20("div", { className: "af-auto-wait__prompt", id: promptId, children: [_jsx21("span", { className: "af-auto-wait__kind", children: WAIT_KIND_LABELS[w.kind] ?? "Waiting" }), w.prompt ? render(w.prompt) : _jsxs20("span", { children: [" ", fallback] })] });
  if (w.kind === "tool_approval") {
    const calls = waitToolCalls(w);
    return _jsxs20("div", { className: "af-auto-wait af-auto-wait--tool_approval", role: "group", "data-wait-key": w.wait_key, "data-wait-kind": w.kind, "aria-labelledby": promptId, children: [calls && calls.length ? _jsx21(ToolCallWordsList, { calls, heading: TOOL_APPROVAL_HEADING, headingId: promptId, label: "Tool calls to approve", className: "af-auto-wait__calls" }) : _jsxs20(_Fragment9, { children: [_jsx21("p", { className: "af-toolwords__heading", id: promptId, children: _jsx21("strong", { children: TOOL_APPROVAL_HEADING }) }), _jsx21("p", { className: "af-auto__hint", children: "The gateway did not list the tool calls; open the run to see them before approving." })] }), _jsxs20("div", { className: "af-auto__row", children: [_jsx21("button", { type: "button", className: "af-auto__btn af-auto__btn--primary", "data-action": "wait-approve", disabled: p.busy, onClick: () => answer({ approved: true }), children: _jsx21(IconLabel, { icon: "check", label: "Approve" }) }), _jsx21("button", { type: "button", className: "af-auto__btn af-auto__btn--danger", "data-action": "wait-deny", disabled: p.busy, onClick: () => answer({ approved: false }), children: _jsx21(IconLabel, { icon: "x", label: "Deny" }) })] })] });
  }
  if (w.kind === "event") {
    return _jsxs20("form", { className: "af-auto-wait af-auto-wait--event", "data-wait-key": w.wait_key, "data-wait-kind": w.kind, "aria-labelledby": promptId, onSubmit: (e) => {
      e.preventDefault();
      const parsed = eventPayloadFromWords(fieldValue(e.currentTarget, "payload"));
      if (parsed.ok)
        answer({ payload: parsed.payload });
      else
        p.onWaitError?.(parsed.error);
    }, children: [head("The run waits for an event."), _jsx21("textarea", { name: "payload", rows: 3, "aria-label": "What happened", placeholder: "What happened, in a few words (for example: the signed contract arrived)", disabled: p.busy }), _jsx21("p", { className: "af-auto__hint", children: "Your words are sent as the event's text." }), _jsx21("div", { className: "af-auto__row", children: _jsx21("button", { type: "submit", className: "af-auto__btn af-auto__btn--primary", "data-action": "wait-send-event", disabled: p.busy, children: _jsx21(IconLabel, { icon: "send", label: "Send event" }) }) })] });
  }
  if (w.kind === "ask_user") {
    return _jsxs20("form", { className: "af-auto-wait af-auto-wait--ask_user", "data-wait-key": w.wait_key, "data-wait-kind": w.kind, "aria-labelledby": promptId, onSubmit: (e) => {
      e.preventDefault();
      const v = fieldValue(e.currentTarget, "response");
      if (v)
        answer({ response: v });
    }, children: [head("The run is waiting for your input."), w.choices && w.choices.length ? _jsx21("div", { className: "af-auto__row", role: "group", "aria-label": "Choices", children: w.choices.map((c) => _jsx21("button", { type: "button", className: "af-auto__btn", "data-action": "wait-choice", disabled: p.busy, onClick: () => answer({ response: c }), children: c }, c)) }) : null, _jsxs20("div", { className: "af-auto__row", children: [_jsx21("input", { name: "response", "aria-label": "Your answer", placeholder: "Your answer", disabled: p.busy }), _jsx21("button", { type: "submit", className: "af-auto__btn af-auto__btn--primary", "data-action": "wait-answer", disabled: p.busy, children: _jsx21(IconLabel, { icon: "send", label: "Answer" }) })] })] });
  }
  return _jsxs20("div", { className: "af-auto-wait", role: "group", "data-wait-key": w.wait_key, "data-wait-kind": String(w.kind), "aria-labelledby": promptId, children: [head("The run is waiting."), _jsxs20("p", { className: "af-auto__hint", children: ["This kind of wait (", String(w.kind), ") cannot be answered here; open the run."] })] });
}
var ATTENTION_FOCUS_MS = 2600;
function attentionTarget(root, unseenIndex) {
  if (!root)
    return null;
  const wait = root.querySelector(".af-auto-occ .af-auto-wait");
  if (wait)
    return wait;
  if (typeof unseenIndex === "number")
    return root.querySelector(`.af-auto-occ[data-index="${unseenIndex}"]`);
  return null;
}
var NEWEST_RUN_SELECTOR = ".af-auto__timeline > li.af-auto-occ:last-child";
function newestRunRow(root) {
  return root ? root.querySelector(NEWEST_RUN_SELECTOR) : null;
}
function openingTarget(root, unseenIndex) {
  const attention = attentionTarget(root, unseenIndex);
  if (attention)
    return { el: attention, reason: "attention" };
  const latest = newestRunRow(root);
  return latest ? { el: latest, reason: "latest" } : null;
}
var OpeningOnce = class {
  constructor() {
    this.decided = null;
  }
  decide(key, rowsShown, runCount) {
    if (this.decided === key)
      return false;
    if (rowsShown === 0 && runCount > 0)
      return false;
    this.decided = key;
    return rowsShown > 0;
  }
};
function scrollParentOf(el, styleOf, fallback) {
  for (let node = el?.parentElement ?? null; node; node = node.parentElement) {
    const o = styleOf(node).overflowY;
    if ((o === "auto" || o === "scroll" || o === "overlay") && node.scrollHeight > node.clientHeight)
      return node;
  }
  return fallback;
}
function visibleRunAnchor(rows, boxTop, boxBottom) {
  for (const r of rows)
    if (r.bottom > boxTop && r.top < boxBottom)
      return { runId: r.runId, offset: r.top - boxTop };
  return null;
}
function anchoredScrollTop(scrollTop, rowOffset, wantedOffset, scrollHeight, clientHeight) {
  const max = Math.max(0, scrollHeight - clientHeight);
  return Math.min(max, Math.max(0, scrollTop + rowOffset - wantedOffset));
}
var EARLIER_HOLD_MS = 1e3;
var OPENING_HOLD_MS = 3e3;
function holdRunAnchor(box, list, rowOf, offset, holdMs = EARLIER_HOLD_MS) {
  const doc = box.ownerDocument;
  const win = doc.defaultView;
  if (!win || typeof win.ResizeObserver !== "function")
    return () => {
    };
  const pageScroller = box === doc.scrollingElement || box === doc.documentElement;
  const target = pageScroller ? win : box;
  const personEvents = ["wheel", "touchstart", "pointerdown", "mousedown"];
  let stopped = false;
  const apply = () => {
    const row = rowOf();
    if (!row || !box.isConnected)
      return stop();
    box.scrollTop = anchoredScrollTop(box.scrollTop, row.getBoundingClientRect().top - scrollAreaOf(box).top, offset, box.scrollHeight, box.clientHeight);
  };
  const ro = new win.ResizeObserver(() => {
    if (!stopped)
      apply();
  });
  const timer = win.setTimeout(() => stop(), holdMs);
  function stop() {
    if (stopped)
      return;
    stopped = true;
    ro.disconnect();
    win.clearTimeout(timer);
    for (const e of personEvents)
      target.removeEventListener(e, stop, true);
    win.removeEventListener("keydown", stop, true);
  }
  for (const e of personEvents)
    target.addEventListener(e, stop, { capture: true, passive: true });
  win.addEventListener("keydown", stop, { capture: true, passive: true });
  ro.observe(list);
  return stop;
}
function scrollAreaOf(box) {
  const doc = box.ownerDocument;
  if (box === doc.scrollingElement || box === doc.documentElement)
    return { top: 0, bottom: box.clientHeight };
  const top = box.getBoundingClientRect().top + (box.clientTop || 0);
  return { top, bottom: top + box.clientHeight };
}
var useBeforePaint = typeof window === "undefined" ? useEffect10 : useLayoutEffect;
function OccurrencePair(p) {
  const { row, tone, badge, statusText } = p.view;
  const idBase = `af-auto-occ-${row.run_id}`;
  const render = p.renderText ?? plainTextRenderer;
  const discussOk = p.discuss.enabled && p.view.canDiscuss && !p.busy;
  const discussWhy = !p.discuss.enabled ? p.discuss.reason ?? "Not available." : !p.view.canDiscuss ? "Available once this run finishes." : null;
  const card = p.turnChrome === "card" && !!p.renderTurn;
  const turn = (kind, text2, extra) => p.renderTurn ? p.renderTurn({ kind, role: kind === "trigger" ? "user" : "assistant", text: text2, index: row.index, runId: row.run_id, ...card ? { chrome: "card", ...extra } : {} }) : render(text2);
  const turnClass = p.renderTurn ? " af-auto-turn--card" : "";
  const task = typeof p.task === "string" ? p.task.trim() : "";
  const showTask = taskOfTurn(row.user_turn, task) !== null;
  const started = occurrenceStartWords(row);
  const firedWords = whenWords(row.fired_at, { timeZone: p.timeZone, nowMs: p.nowMs, style: "day" });
  const liveShown = !!(p.current && automationLiveWords(p.current));
  const empty = tone === "failed" ? row.failure ? "No answer." : "No answer: the run failed." : tone === "waiting" ? "Waiting for your answer." : tone === "running" ? "Running\u2026" : "No answer.";
  const contextButton = p.onOpenContext ? _jsxs20("button", { type: "button", className: "af-btn af-btn--quiet af-auto-context-btn", "data-action": "open-context", title: AUTOMATION_EDIT_WORDS.context.button_hint, "aria-label": `${AUTOMATION_EDIT_WORDS.context.button} \xB7 Run #${row.index}`, onClick: () => p.onOpenContext?.({ runId: row.run_id, index: row.index }), children: [_jsx21(Icon, { name: "info", size: 14, className: "af-btn__icon" }), _jsx21("span", { children: AUTOMATION_EDIT_WORDS.context.button })] }) : null;
  const firedTitle = `${row.trigger.summary} \xB7 fired ${whenWords(row.fired_at, { timeZone: p.timeZone, nowMs: p.nowMs, style: "day" })}`;
  const liveAnswer = card && !row.answer && tone === "running";
  return _jsxs20("li", { className: `af-auto-occ af-auto-occ--${tone}`, "data-index": row.index, "data-tone": tone, "data-run-id": row.run_id, "aria-labelledby": `${idBase}-h`, ...card ? { "data-chrome": "card" } : {}, children: [_jsxs20("div", { className: `af-auto-turn af-auto-turn--trigger${turnClass}`, "data-turn": "trigger", children: [card ? (
    // The run line: no time (it is in the card, in the reader's zone); the automation's zone is the tooltip.
    _jsxs20("div", { className: "af-auto-turn__meta af-auto-turn__runline", title: firedTitle, children: [_jsxs20("span", { className: "af-auto-turn__runwords", id: `${idBase}-h`, children: [_jsxs20("span", { className: "af-auto-turn__index", children: ["Run #", row.index] }), started ? ` \xB7 ${started}` : ""] }), contextButton] })
  ) : _jsxs20("div", { className: "af-auto-turn__meta", id: `${idBase}-h`, title: firedTitle, children: [_jsxs20("span", { className: "af-auto-turn__index", children: ["Run #", row.index] }), started ? ` \xB7 ${started}` : "", firedWords ? ` \xB7 ${firedWords}` : ""] }), p.eventCard ? _jsxs20("div", { className: "af-auto-event", "data-event-card": "true", children: [_jsx21(Icon, { name: "inbox", size: 14, className: "af-auto__btn-icon" }), _jsxs20("span", { className: "af-auto-event__text", children: [_jsx21("strong", { className: "af-auto-event__source", children: p.eventCard.source }), p.eventCard.what ? _jsxs20("span", { children: [" \xB7 ", p.eventCard.what] }) : null, p.eventCard.at ? _jsxs20("span", { className: "af-auto-turn__muted", children: [" \xB7 ", p.eventCard.at] }) : null] })] }) : null, (showTask ? task : row.user_turn).trim() ? _jsx21("div", { className: "af-auto-turn__text", children: turn("trigger", showTask ? task : row.user_turn, { ts: row.fired_at }) }) : null, p.onOpenContext ? card ? null : _jsx21("div", { className: "af-auto-turn__context", children: contextButton }) : showTask ? _jsxs20("details", { className: "af-auto-received", "data-received": "true", children: [_jsx21("summary", { children: RECEIVED_LABEL }), _jsx21("div", { className: "af-auto-received__body", children: render(row.user_turn) })] }) : null] }), _jsxs20("div", { className: `af-auto-turn af-auto-turn--answer${turnClass}`, "data-turn": "answer", children: [card ? badge || statusText ? _jsxs20("div", { className: "af-auto-turn__meta", children: [badge ? _jsx21("span", { className: `af-auto-badge af-auto-badge--${tone}`, children: badge }) : null, statusText ? _jsx21("span", { className: "af-auto-turn__status", children: statusText }) : null] }) : null : _jsxs20("div", { className: "af-auto-turn__meta", children: [badge ? _jsx21("span", { className: `af-auto-badge af-auto-badge--${tone}`, children: badge }) : null, statusText ? _jsx21("span", { className: "af-auto-turn__status", children: statusText }) : null, row.finished_at ? _jsxs20("span", { title: whenWords(row.finished_at, { timeZone: p.timeZone, nowMs: p.nowMs, style: "clock" }), children: [" \xB7 ", whenWords(row.finished_at, { timeZone: p.timeZone, nowMs: p.nowMs, style: "day" })] }) : null] }), liveShown && !liveAnswer ? _jsx21(AutomationLiveLine, { current: p.current, nowMs: p.nowMs }) : null, row.failure ? _jsxs20("div", { className: "af-auto-failure", "data-failure": row.failure.reason_code, children: [_jsx21("strong", { children: failureReasonWords(row.failure.reason_code) }), row.failure.message && row.failure.message.trim().toLowerCase() !== failureReasonWords(row.failure.reason_code).toLowerCase() ? `: ${row.failure.message}` : "", " ", _jsxs20("span", { className: "af-auto-turn__muted", children: ["(after ", row.failure.attempts, " ", row.failure.attempts === 1 ? "attempt" : "attempts", ")"] })] }) : null, card ? row.answer || liveAnswer || row.artifacts.length ? _jsxs20(_Fragment9, { children: [!row.answer && !liveAnswer ? _jsx21("div", { className: "af-auto-turn__empty", children: empty }) : null, _jsx21("div", { className: "af-auto-turn__text", children: turn("answer", row.answer ?? "", {
    ...row.finished_at ? { ts: row.finished_at } : {},
    ...liveAnswer ? { live: { current: p.current ?? null, ...p.nowMs !== void 0 ? { nowMs: p.nowMs } : {} } } : {},
    artifacts: row.artifacts
  }) })] }) : _jsx21("div", { className: "af-auto-turn__empty", children: empty }) : row.answer ? _jsx21("div", { className: "af-auto-turn__text", children: turn("answer", row.answer) }) : liveShown ? null : _jsx21("div", { className: "af-auto-turn__empty", children: empty }), row.notify && notifyShown(row) ? _jsxs20("div", { className: "af-auto-notify", "data-notify": "true", children: [_jsx21("span", { className: "af-auto-notify__label", children: AUTOMATION_EDIT_WORDS.run.notify_sent }), _jsx21("strong", { children: row.notify.title }), row.notify.body ? _jsx21("div", { className: "af-auto-notify__body", children: render(row.notify.body) }) : null] }) : null, row.artifacts.length && !card ? _jsx21("ul", { className: "af-auto-artifacts", "aria-label": "Artifacts", children: row.artifacts.map((a) => _jsxs20("li", { children: [p.onOpenResource ? _jsxs20("button", { type: "button", className: "af-auto__linkbtn", "data-action": "open-artifact", onClick: () => p.onOpenResource?.({ kind: "artifact", url: a.url, name: a.name, mimeType: a.mime_type, runId: row.run_id }), children: [_jsx21(Icon, { name: "file", size: 13, className: "af-auto__btn-icon" }), " ", a.name] }) : _jsx21("span", { className: "af-auto-artifact__name", children: a.name }), " ", _jsx21("span", { className: "af-auto-turn__muted", children: a.mime_type })] }, a.artifact_id)) }) : null, row.waits.map((w) => _jsx21(WaitAnswerForm, { wait: w, busy: p.busy, idBase, onAnswerWait: p.onAnswerWait, onWaitError: p.onWaitError, renderText: p.renderText }, `${w.run_id}:${w.wait_key}`)), p.readMarker] }), _jsxs20("div", { className: "af-auto-occ__foot", children: [_jsxs20("details", { className: "af-auto-occ__details", children: [_jsx21("summary", { children: "Run details" }), _jsxs20("dl", { className: "af-auto__facts", children: [_jsx21("dt", { children: "Run" }), _jsx21("dd", { children: _jsx21("code", { children: row.run_id }) }), _jsx21("dt", { children: "Attempts" }), _jsx21("dd", { children: row.attempts })] }), _jsxs20("div", { className: "af-auto__row", children: [_jsx21("button", { type: "button", className: "af-auto__btn", "data-action": "open-run", onClick: () => p.onOpenRun(row.run_id), children: _jsx21(IconLabel, { icon: "list", label: "Open run ledger" }) }), p.onOpenResource ? _jsx21("button", { type: "button", className: "af-auto__btn", "data-action": "open-ledger-json", onClick: () => p.onOpenResource?.({ kind: "ledger", url: row.ledger_url, name: `run-${row.run_id}-ledger.json`, runId: row.run_id }), children: _jsx21(IconLabel, { icon: "file", label: "Ledger (JSON)" }) }) : null, row.workspace_url && p.onOpenWorkspace ? _jsx21("button", { type: "button", className: "af-auto__btn", "data-action": "open-workspace", title: "Browse this run's folder", onClick: () => p.onOpenWorkspace?.(row.run_id), children: _jsx21(IconLabel, { icon: "folder", label: "Workspace" }) }) : null] })] }), p.discussOpen ? _jsxs20("form", { className: "af-auto-discuss", "aria-label": `${DISCUSS_LABEL}, from run ${row.index}`, onSubmit: (e) => {
    e.preventDefault();
    const v = fieldValue(e.currentTarget, "prompt");
    if (v)
      p.onDiscussSubmit(row.index, v);
  }, children: [_jsxs20("p", { className: "af-auto__hint", children: ["Starts a new conversation from run #", row.index, " with the automation's whole history (runs 1\u2013", row.index, "). It works in its own folder; the automation's files can be read but not changed (by the file tools; shell commands are not sandboxed), and nothing is written back into the automation."] }), _jsx21("textarea", { name: "prompt", rows: 3, "aria-label": "Your message", placeholder: "Ask about this result\u2026", required: true }), _jsxs20("div", { className: "af-auto__row", children: [_jsx21("button", { type: "submit", className: "af-auto__btn af-auto__btn--primary", "data-action": "discuss-submit", disabled: p.busy, children: _jsx21(IconLabel, { icon: "send", label: "Start discussion" }) }), _jsx21("button", { type: "button", className: "af-auto__btn", "data-action": "discuss-cancel", onClick: p.onDiscussCancel, children: _jsx21(IconLabel, { icon: "x", label: "Cancel" }) })] })] }) : _jsxs20(_Fragment9, { children: [_jsx21("button", { type: "button", className: "af-auto__btn af-auto__btn--quiet", "data-action": "discuss", disabled: !discussOk, title: CONTROL_HINTS.discuss, "aria-description": CONTROL_HINTS.discuss, "aria-describedby": discussWhy ? `${idBase}-discuss-why` : void 0, onClick: () => p.onDiscussOpen(row.index), children: _jsx21(IconLabel, { icon: CONTROL_ICONS.discuss, label: DISCUSS_LABEL }) }), discussWhy ? _jsx21("span", { className: "af-auto__reasons", id: `${idBase}-discuss-why`, children: discussWhy }) : null] })] })] });
}
var NOTICE_MS = 5e3;
var COMMAND_NOTICES = {
  [CONTROL_COMMANDS.pause]: "Automation paused.",
  [CONTROL_COMMANDS.resume]: "Automation active.",
  [CONTROL_COMMANDS.run_now]: "Run requested.",
  [CONTROL_COMMANDS.stop_current]: "Stop requested.",
  [CONTROL_COMMANDS.unarchive]: "Unarchived: it is paused until you make it active."
};
function AutomationPanel(props) {
  const { summary, busy } = props;
  const render = props.renderText ?? plainTextRenderer;
  const titleId = useId5();
  const rootRef = useRef8(null);
  const [ownEditOpen, setOwnEditOpen] = useState9(false);
  const controlled = props.editOpen !== void 0;
  const editable = automationControls(summary, props.occurrences, false).revise.enabled;
  const reviseOpen = editable && (controlled ? props.editOpen === true : ownEditOpen);
  const editBaseRef = useRef8(null);
  if (!reviseOpen)
    editBaseRef.current = null;
  else if (!editBaseRef.current || editBaseRef.current.summary.automation_id !== summary.automation_id)
    editBaseRef.current = { summary, definition: props.definition };
  const editBase = editBaseRef.current;
  const onEditOpenChangeRef = useRef8(props.onEditOpenChange);
  onEditOpenChangeRef.current = props.onEditOpenChange;
  const setReviseOpen = (open) => {
    if (!controlled)
      setOwnEditOpen(open);
    onEditOpenChangeRef.current?.(open);
  };
  const [reviseErrors, setReviseErrors] = useState9([]);
  const [confirmingArchive, setConfirmingArchive] = useState9(false);
  const [detailsOpen, setDetailsOpen] = useState9(false);
  const [discussAt, setDiscussAt] = useState9(null);
  const [localError, setLocalError] = useState9(null);
  const [notice, setNotice] = useState9(null);
  useEffect10(() => {
    if (!notice)
      return;
    const t = setTimeout(() => setNotice(null), NOTICE_MS);
    return () => clearTimeout(t);
  }, [notice]);
  useEffect10(() => {
    if (!reviseOpen)
      return;
    setReviseErrors([]);
    const field = pickFocusTarget(rootRef.current, ['.af-auto__revise [name="title"]']);
    field?.focus();
    field?.scrollIntoView?.({ block: "nearest" });
  }, [reviseOpen, summary.automation_id]);
  const [focusAfter, setFocusAfter] = useState9(null);
  useEffect10(() => {
    if (!focusAfter)
      return;
    pickFocusTarget(rootRef.current, [...focusAfter, ".af-auto__notice", ".af-auto__title"])?.focus();
    setFocusAfter(null);
  }, [focusAfter]);
  const idsRef = useRef8(null);
  if (!idsRef.current)
    idsRef.current = new ActionIds(props.newId ?? mintUuid);
  const ids = idsRef.current;
  const noticeAction = useAutomationNoticeAction(summary, ids, props.onCommand, () => {
    setReviseErrors([]);
    setReviseOpen(true);
  }, props.nowMs);
  const report = (e) => setLocalError(toApiError(e));
  const act = (signature, run, done) => {
    setLocalError(null);
    setNotice(null);
    run(ids.idFor(signature)).then((value) => {
      ids.settle(signature, { ok: true });
      done(value);
    }, (error) => {
      ids.settle(signature, { ok: false, error });
      report(error);
    });
  };
  const consumedRef = useRef8({ id: summary.automation_id, cursors: /* @__PURE__ */ new Set() });
  const [, consumedChanged] = useState9(0);
  if (consumedRef.current.id !== summary.automation_id)
    consumedRef.current = { id: summary.automation_id, cursors: /* @__PURE__ */ new Set() };
  const currentCursors = new Set(summary.attention.items.map((it) => it.cursor));
  for (const cursor of consumedRef.current.cursors)
    if (!currentCursors.has(cursor))
      consumedRef.current.cursors.delete(cursor);
  const markConsumed = (cursor) => {
    const owner = summary.automation_id;
    if (consumedRef.current.id !== owner || consumedRef.current.cursors.has(cursor))
      return;
    consumedRef.current.cursors.add(cursor);
    consumedChanged((n) => n + 1);
  };
  const marker = (cursor) => _jsx21(VisibleContentMarker, { ownerKey: summary.automation_id, contentKey: cursor, enabled: true, onConsume: () => markConsumed(cursor) }, `${summary.automation_id}:${cursor}`);
  const ack = consumedAttentionCursor(summary, consumedRef.current.cursors);
  const onSeenRef = useRef8(props.onSeen);
  onSeenRef.current = props.onSeen;
  const seenRef = useRef8(null);
  if (!seenRef.current)
    seenRef.current = new SeenAckTracker();
  useEffect10(() => {
    const tracker = seenRef.current;
    const key = ack ? `${summary.automation_id}|${ack}` : null;
    if (!ack || !tracker.next(key, summary))
      return;
    const token = summary;
    onSeenRef.current(ack).then(() => tracker.succeeded(key), (e) => {
      tracker.failed(key, token);
      report(e);
    });
  });
  const openingRef = useRef8(null);
  if (!openingRef.current)
    openingRef.current = new OpeningOnce();
  const focusTimerRef = useRef8(null);
  const openAt = props.openAt ?? "attention";
  const firstUnseen = summary.attention.items[0]?.index;
  const cardChrome = props.turnChrome === "card" && !!props.renderTurn;
  useEffect10(() => {
    if (openAt !== "attention")
      return;
    if (!openingRef.current.decide(summary.automation_id, props.occurrences.length, summary.occurrence_count))
      return;
    const target = openingTarget(rootRef.current, firstUnseen);
    if (!target)
      return;
    target.el.scrollIntoView?.({ block: "start" });
    if (cardChrome && typeof getComputedStyle === "function") {
      const el2 = target.el;
      const doc = el2.ownerDocument;
      const box = scrollParentOf(el2, (n) => getComputedStyle(n), doc.scrollingElement ?? doc.documentElement);
      const list = rootRef.current?.querySelector(".af-auto__timeline");
      if (box && list) {
        holdRef.current?.();
        holdRef.current = holdRunAnchor(box, list, () => el2.isConnected ? el2 : void 0, 0, OPENING_HOLD_MS);
      }
    }
    if (target.reason !== "attention")
      return;
    const el = target.el;
    el.classList.add("is-attention-focus");
    if (focusTimerRef.current)
      clearTimeout(focusTimerRef.current);
    focusTimerRef.current = setTimeout(() => el.classList.remove("is-attention-focus"), ATTENTION_FOCUS_MS);
  }, [openAt, summary.automation_id, props.occurrences, summary.occurrence_count, firstUnseen, cardChrome]);
  useEffect10(() => () => {
    if (focusTimerRef.current)
      clearTimeout(focusTimerRef.current);
  }, []);
  const earlierRef = useRef8(null);
  const holdRef = useRef8(null);
  useEffect10(() => () => holdRef.current?.(), []);
  const runRows = () => Array.from(rootRef.current?.querySelectorAll("li.af-auto-occ[data-run-id]") ?? []);
  const loadEarlier = () => {
    earlierRef.current = null;
    holdRef.current?.();
    holdRef.current = null;
    const rows = runRows();
    if (rows.length) {
      const doc = rows[0].ownerDocument;
      const box = scrollParentOf(rows[0], (n) => getComputedStyle(n), doc.scrollingElement ?? doc.documentElement);
      if (box) {
        const area = scrollAreaOf(box);
        const anchor = visibleRunAnchor(rows.map((r) => {
          const b = r.getBoundingClientRect();
          return { runId: r.getAttribute("data-run-id") ?? "", top: b.top, bottom: b.bottom };
        }), area.top, area.bottom);
        if (anchor)
          earlierRef.current = { key: summary.automation_id, rows: props.occurrences.length, box, ...anchor };
      }
    }
    props.onLoadMore();
  };
  useBeforePaint(() => {
    const pending = earlierRef.current;
    if (!pending)
      return;
    const row = runRows().find((r) => r.getAttribute("data-run-id") === pending.runId);
    if (pending.key !== summary.automation_id || !row || !pending.box.isConnected) {
      earlierRef.current = null;
      return;
    }
    if (props.occurrences.length <= pending.rows)
      return;
    earlierRef.current = null;
    const box = pending.box;
    box.scrollTop = anchoredScrollTop(box.scrollTop, row.getBoundingClientRect().top - scrollAreaOf(box).top, pending.offset, box.scrollHeight, box.clientHeight);
    holdRef.current?.();
    const list = row.parentElement;
    holdRef.current = list ? holdRunAnchor(box, list, () => runRows().find((r) => r.getAttribute("data-run-id") === pending.runId), pending.offset) : null;
  }, [props.occurrences, summary.automation_id]);
  const controls = automationControls(summary, props.occurrences, busy);
  const views = occurrenceViews(props.occurrences);
  const task = props.definition?.target.input_data?.prompt;
  const eventCardOf = (runId) => props.occurrenceEvents && runId in props.occurrenceEvents ? occurrenceEventCard(props.occurrenceEvents[runId], { trigger: summary.trigger, connections: props.triggerConnections, mailboxes: props.mailboxes, timeZone: summary.time_zone, nowMs: props.nowMs }) : null;
  const more = summary.occurrence_count - props.occurrences.length;
  const shownError = localError ?? props.error ?? null;
  const errText = shownError ? apiErrorText(shownError) : null;
  const att = summary.attention;
  const current = summary.current_occurrence;
  return _jsxs20("section", { ref: rootRef, className: `af-auto${props.className ? ` ${props.className}` : ""}`, ...props.hideHeader ? { "aria-label": summary.title } : { "aria-labelledby": titleId }, "aria-busy": busy, "data-text-rendering": props.renderText ? "rich" : "unformatted", children: [props.hideHeader ? null : _jsxs20(_Fragment9, { children: [_jsx21(AutomationHeader, { summary, definition: props.definition, workflowLabel: props.workflowName, triggerSources: props.triggerSources, titleId, nowMs: props.nowMs, onOpenWorkspace: props.onOpenWorkspace, triggerConnections: props.triggerConnections, mailboxes: props.mailboxes, extraChip: props.headerChip, editSections: editable ? /* @__PURE__ */ new Set(["what"]) : void 0, onNoticeAction: noticeAction.onAction, noticeState: noticeAction.state, busy, controls: _jsx21(AutomationControlsBar, { summary, occurrences: props.occurrences, busy, confirmingArchive, reviseOpen, notice, onDismissNotice: () => setNotice(null), idBase: `${titleId}-ctl`, ...props.definition ? { onOpenDetails: () => setDetailsOpen(true), detailsOpen } : {}, onCommand: (type) => act(`command:${type}`, (command_id) => props.onCommand(type, void 0, { command_id }), () => {
    if (type === CONTROL_COMMANDS.archive) {
      setConfirmingArchive(false);
      setNotice("Archive requested.");
      setFocusAfter(['[data-action="archive"]']);
    } else
      setNotice(COMMAND_NOTICES[type] ?? "Command sent.");
  }), onToggleRevise: () => {
    setReviseErrors([]);
    setReviseOpen(!reviseOpen);
  }, onAskArchive: () => setConfirmingArchive(true), onCancelArchive: () => {
    setConfirmingArchive(false);
    setFocusAfter(['[data-action="archive"]']);
  } }) }), props.definition ? _jsx21(AutomationDetailsDialog, { open: detailsOpen, onClose: () => setDetailsOpen(false), summary, children: _jsx21(AutomationDefinitionBlock, { definition: props.definition, renderText: render, served: summary, triggerConnections: props.triggerConnections, mailboxes: props.mailboxes, defaultModelLabel: props.modelPickerOptions?.defaultModeLabel, ...props.headerChip ? { workspaces: props.headerChip.label } : {} }) }) : null] }), reviseOpen && editBase ? _jsx21(AutomationReviseForm, {
    presentation: "dialog",
    summary: editBase.summary,
    definition: editBase.definition,
    busy,
    // A refused save is said inside the dialog too (the panel's error line is behind it).
    errors: localError ? [...reviseErrors, `${apiErrorText(localError).title} ${apiErrorText(localError).detail}`.trim()] : reviseErrors,
    toolCatalog: props.toolCatalog,
    workflowPickerOptions: props.workflowPickerOptions,
    modelPickerOptions: props.modelPickerOptions,
    emailStatus: props.emailStatus,
    onOpenMyEmail: props.onOpenMyEmail,
    previewSchedule: props.previewSchedule,
    onCancel: () => {
      setReviseOpen(false);
      setFocusAfter(['[data-action="edit"]']);
    },
    onSubmit: (form) => {
      const base = editBase.summary;
      const changes = reviseChanges(base, form, editBase.definition);
      if (changes === null) {
        setReviseErrors(["Nothing changed."]);
        return;
      }
      if ("errors" in changes) {
        setReviseErrors(changes.errors);
        return;
      }
      setReviseErrors([]);
      act(`revise:${base.revision}:${JSON.stringify(changes)}`, async (command_id) => {
        const prepared = form.target && changes.target ? { ...changes, target: await (props.prepareTarget ? props.prepareTarget(changes.target) : prepareAutomationTarget(changes.target, props.workflowPickerOptions)) } : changes;
        return props.onRevise(prepared, base.revision, { command_id });
      }, () => {
        setNotice("Saved; applies from the next run.");
        setReviseOpen(false);
        setFocusAfter(['[data-action="edit"]']);
      });
    }
  }) : null, errText ? _jsxs20("div", { className: "af-auto__error", role: "alert", "data-code": shownError?.code, children: [_jsx21(Icon, { name: "error", size: 14, className: "af-auto__btn-icon" }), _jsxs20("span", { className: "af-auto__error-text", children: [_jsx21("strong", { children: errText.title }), " ", _jsx21("span", { children: errText.detail })] }), localError ? _jsx21("button", { type: "button", className: "af-auto__icon-btn af-auto__icon-btn--bare", "data-action": "dismiss-error", "aria-label": "Dismiss", title: "Dismiss", onClick: () => setLocalError(null), children: _jsx21(Icon, { name: "x", size: 12 }) }) : null] }) : null, att.items.length || att.waits.length ? _jsx21("section", { className: "af-auto__attention", "aria-label": "Needs attention", children: _jsxs20("ul", { children: [att.items.map((it) => _jsxs20("li", { className: `af-auto__attention-item af-auto__attention-item--${it.kind}`, "data-cursor": it.cursor, children: [_jsx21("span", { className: `af-auto-badge af-auto-badge--${it.kind === "failure" ? "failed" : "notified"}`, children: it.kind === "failure" ? "Failed" : "Notified" }), " ", _jsx21("strong", { children: it.title }), " ", _jsxs20("span", { className: "af-auto-turn__muted", children: ["Run #", it.index, " \xB7 ", whenWords(it.at, { timeZone: summary.time_zone, nowMs: props.nowMs, style: "day" })] }), it.body ? _jsx21("div", { className: "af-auto__attention-body", children: render(it.body) }) : null, marker(it.cursor)] }, it.cursor)), att.waits.map((w) => _jsxs20("li", { className: "af-auto__attention-item af-auto__attention-item--wait", children: [_jsx21("span", { className: "af-auto-badge af-auto-badge--waiting", "data-wait-kind": w.kind, children: WAIT_KIND_LABELS[w.kind] ?? "Waiting for you" }), " ", _jsxs20("span", { className: "af-auto-turn__muted", children: ["Run #", w.index] }), w.prompt ? _jsx21("div", { className: "af-auto__attention-body", children: render(w.prompt) }) : null] }, `${w.run_id}:${w.wait_key}`))] }) }) : null, more > 0 ? _jsx21("button", { type: "button", className: "af-auto__btn af-auto__more", "data-action": "load-more", disabled: busy, onClick: loadEarlier, children: _jsx21(IconLabel, { icon: "history", label: `Load earlier runs (${more} more)` }) }) : null, views.length ? _jsx21("ol", { className: "af-auto__timeline", "aria-label": "Runs", children: views.map((v) => {
    const rowSel = `[data-index="${v.row.index}"]`;
    return _jsx21(OccurrencePair, { view: v, busy, eventCard: eventCardOf(v.row.run_id), task: typeof task === "string" ? task : void 0, timeZone: summary.time_zone, nowMs: props.nowMs, current: current && current.run_id === v.row.run_id ? current : null, discuss: controls.discuss, renderText: render, renderTurn: props.renderTurn, ...props.turnChrome ? { turnChrome: props.turnChrome } : {}, readMarker: summary.attention.items.filter((it) => it.index === v.row.index).map((it) => marker(it.cursor)), onOpenWorkspace: props.onOpenWorkspace, onOpenContext: props.onOpenContext, onOpenResource: props.onOpenResource ? (resource) => {
      setLocalError(null);
      try {
        Promise.resolve(props.onOpenResource?.(resource)).catch(report);
      } catch (e) {
        report(e);
      }
    } : void 0, discussOpen: discussAt === v.row.index, onOpenRun: props.onOpenRun, onAnswerWait: (runId, waitKey, payload) => {
      setLocalError(null);
      props.onAnswerWait(runId, waitKey, payload).then(() => setNotice("Answer sent."), report);
    }, onWaitError: (message) => setLocalError({ status: 0, code: "invalid_payload", message }), onDiscussOpen: setDiscussAt, onDiscussCancel: () => {
      setDiscussAt(null);
      setFocusAfter([`${rowSel} [data-action="discuss"]`]);
    }, onDiscussSubmit: (index, prompt) => act(`discuss:${index}:${prompt}`, (request_id) => props.onDiscuss(index, prompt, { request_id }), () => {
      setDiscussAt(null);
      setNotice("Discussion started in a new conversation.");
      setFocusAfter([`${rowSel} [data-action="discuss"]`]);
    }) }, v.row.run_id);
  }) }) : _jsx21("p", { className: "af-auto__empty", children: "No runs yet." })] });
}
var AutomationPanel_default = AutomationPanel;
export {
  ATTENTION_FOCUS_MS,
  ATTENTION_GLYPH,
  ATTENTION_TEXT,
  AutomationControlsBar,
  AutomationDefinitionBlock,
  AutomationDetailsDialog,
  AutomationHeader,
  AutomationNoticeLine,
  AutomationPanel,
  AutomationReviseForm,
  AutomationStateLabel,
  COMMAND_NOTICES,
  CONTROL_HINTS,
  CONTROL_ICONS,
  CONTROL_LABELS,
  DISCUSS_LABEL,
  EARLIER_HOLD_MS,
  NEWEST_RUN_SELECTOR,
  NOTICE_MS,
  OPENING_HOLD_MS,
  OccurrencePair,
  OpeningOnce,
  RECEIVED_LABEL,
  RUN_NOW_GLYPH,
  RUN_NOW_GROWING_LINE,
  RUN_NOW_NEXT_RUN_LINE,
  RUN_NOW_ONE_LINE,
  STATUS_ICONS,
  TOOL_APPROVAL_HEADING,
  WaitAnswerForm,
  WrappingPath,
  anchoredScrollTop,
  attentionBadgeLabel,
  attentionBadgeTooltip,
  attentionTarget,
  automationFailedNote,
  automationNotice,
  automationPausedNote,
  controlHint,
  AutomationPanel_default as default,
  disabledReasons,
  newestRunRow,
  notifyShown,
  occurrenceStartWords,
  openingTarget,
  plainTextRenderer,
  scrollParentOf,
  taskOfTurn,
  triggerSourceProblem,
  useAutomationNoticeAction,
  visibleRunAnchor
};
