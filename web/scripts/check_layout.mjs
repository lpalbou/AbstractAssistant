#!/usr/bin/env node
// Layout check of the BUILT app in headless Chromium against a fake gateway
// (no network, no real gateway). Fails (exit 1) when, at any of the widths
// below, the page scrolls sideways (documentElement.scrollWidth >
// clientWidth), a control of the composer is off screen, or a visible
// button is smaller than 44 px — with a long conversation title, the case
// that broke at 420/760/1024/1280 (adversary finding 1).
//
// Usage: node scripts/check_layout.mjs [--shots <dir>]   (after `npm run build`)
import { existsSync, mkdirSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

import { createAssistantServer } from "../bin/server.js";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
if (!existsSync(join(root, "dist", "index.html"))) throw new Error("check_layout: dist/ is missing — run npm run build first");
const shotsArg = process.argv.indexOf("--shots");
const shots = shotsArg > 0 ? resolve(process.argv[shotsArg + 1]) : "";
if (shots) mkdirSync(shots, { recursive: true });

const LONG =
  "Please read the whole quarterly planning document and tell me, section by section, what changed since the previous version, with a list of every owner and deadline, and also https://example.org/a/very/long/path/that/does/not/break/anywhere/at/all/because/it/is/one/word";
const sessions = [
  { run_id: "r1", session_id: "s1", session_kind: "chat", status: "completed", created_at: "2026-10-26T08:00:00Z", updated_at: "2026-10-26T09:00:00Z" },
  { run_id: "r2", session_id: "s2", session_kind: "chat", status: "waiting", created_at: "2026-10-25T08:00:00Z", updated_at: "2026-10-25T09:00:00Z" },
];
const titles = { r1: LONG, r2: "Short" };
const bundle = {
  warnings: [],
  session: {
    turns: [
      { run_id: "r1", status: "completed", created_at: "2026-10-26T08:00:00Z", prompt: LONG, answer: "Here is the list:\n\n```\n" + "x".repeat(300) + "\n```\n\nDone." },
      { run_id: "r0", status: "failed", created_at: "2026-10-26T07:00:00Z", prompt: "Before", answer: "The provider could not be reached." },
    ],
  },
};
/** Where the automation thread must keep at least half the height under the top bar. */
const SHARE_SIZES = new Set(["1440x900", "1366x650", "1000x700", "844x390", "390x844"]);
/** What each automation state's header renders (the kit's AutomationHeaderCard): [action, role, name]. */
const SWITCH = ["active", "switch", "Active"];
const TAIL = [["edit", "button", "Edit"], ["details", "button", "Details"], ["archive", "button", "Archive…"]];
const HEADER = {
  active: { controls: [SWITCH, ["run_now", "button", "Run now"], ...TAIL], restart: false },
  paused: { controls: [SWITCH, ["run_now", "button", "Run now"], ...TAIL], restart: false },
  running: { controls: [SWITCH, ["stop_current", "button", "Stop current"], ...TAIL], restart: false },
  // A stopped automation: no Run now (its notice carries Restart).
  failed: { controls: [SWITCH, ...TAIL], restart: true },
};

const json = (body, status = 200) => ({ status, contentType: "application/json", body: JSON.stringify(body) });
/** An automation summary as the gateway serves it (AbstractGateway 0.20: `section`, `last_activity_at`). */
function automation(id, title, status, section, extra = {}) {
  return {
    automation_id: id, title, status, section, last_activity_at: "2026-11-02T08:00:00Z", updated_at: "2026-11-02T08:00:00Z",
    trigger: { binding_id: `b-${id}`, source_id: "schedule", source_version: 2, config: { kind: "every", every: "24h" } },
    trigger_text: "Every 24 hours (UTC)", schedule_rule_text: "Every 24 hours (UTC)", next_run_at: "2026-11-03T08:00:00Z",
    context_mode: "growing", growing_max_tokens: 50000, occurrence_count: 41, current_occurrence: null,
    attention: { pending_waits: 0, unread: false, unseen_count: 0, cursor: "att1:0", items: [], waits: [] },
    legacy: false, revision: 2, capabilities: ["revise", "pause", "run_now", "archive", "discuss"], session_kind: "automation", ...extra,
  };
}
const automationRows = [
  automation("auto-morning", "Morning digest", "active", "active", { attention: { pending_waits: 1, unread: true, unseen_count: 1, cursor: "att1:41", items: [],
    waits: [{ run_id: "occ-4", wait_key: "tool_approval:occ-4", kind: "tool_approval", reason: "user", index: 4,
      details: [{ name: "fetch_url", arguments: { url: "https://example.org/a/very/long/path/that/does/not/break/anywhere/at/all/because/it/is/one/word" } }] }] } }),
  automation("auto-long", LONG, "active", "active"),
  automation("auto-notes", "Consolidate my notes", "paused", "paused", { occurrence_count: 0, next_run_at: undefined }),
  // Spec D: an automation that stopped (Failed · 1, open by default), which can be turned back on.
  automation("auto-broken", "Broken digest", "failed", "failed", { next_run_at: undefined, failed_reason: "It stopped on 7 Nov while starting run #38.",
    capabilities: ["revise", "resume", "archive", "discuss"] }),
  // Spec C: a run in progress (its live line is served on the detail route only).
  automation("auto-running", "Watch the news", "active", "active", { current_occurrence: { index: 4, run_id: "occ-run-4", attempt: 1, status: "running" } }),
];
/** The detail route's live line of the running automation (spec C). */
const LIVE = { started_at: new Date(Date.now() - 134_000).toISOString(), state: "tool", tool: { name: "web_search", arguments: { query: "AI news" } }, attempt: 1, steps_done: 7 };
/** Its newest run: a brief taller than any viewport, so "opened on its newest run" is measurable. */
const BRIEF = Array.from({ length: 70 }, (_, i) => `Line ${i + 1} of the brief: look for what changed in AI news today.`).join("\n");
const occurrences = [3, 2, 1].map((i) => ({
  run_id: `occ-${i}`, index: i, attempts: 1, fired_at: `2026-11-0${i}T08:00:00Z`, finished_at: `2026-11-0${i}T08:01:00Z`,
  status: i === 2 ? "failed" : "completed", trigger: { source_id: "schedule", summary: "" }, user_turn: i === 3 ? LONG : "Three things today",
  answer: i === 2 ? "" : "Here is the digest:\n\n```\n" + "y".repeat(300) + "\n```", failure: i === 2 ? { reason_code: "provider_error", message: "The provider could not be reached.", attempts: 1 } : undefined,
  notify: null, artifacts: [], waits: [], ledger_url: "",
}));
/** A small replay_view_v1 of a finished turn (AbstractGateway >= 0.17.0 serves it). */
function viewFor(runId) {
  const order = (ts, seq) => [ts, runId, seq];
  return {
    version: "replay_view_v1", root_run_id: runId, workflow: { id: "basic-agent@0.0.5:main", bundle_id: "basic-agent", bundle_version: "0.0.5", flow_id: "main", entrypoint: "main" },
    session_id: "s1", status: "completed", display_status: null,
    cursor: { token: `${runId}:2~d1`, records: 2, runs: { [runId]: 2 } },
    runs: [{ run_id: runId, parent_run_id: null, status: "completed", depth: 0, order: ["", "", 0, runId], waiting: null, holds_interaction: false }],
    interaction: null, open_waits: [],
    messages: [
      { id: `${runId}:input`, role: "user", kind: "prompt", text: titles[runId] || "Hello", run_id: runId, step_ids: [], seqs: [], source: "run_input", artifact_ids: [], order: order("2026-10-26T08:00:00Z", 0) },
      { id: `${runId}:final`, role: "assistant", kind: "final", text: "Here is the list:\n\n```\n" + "x".repeat(300) + "\n```\n\nDone.", run_id: runId, step_ids: ["done"], seqs: [2], source: "ledger", artifact_ids: [], order: order("2026-10-26T09:00:00Z", 2),
        // What the turn kept (AbstractRuntime turn notices): the kit's badges under the reply, long titles included.
        notices: [{ kind: "diary", record_id: "ex:diary-1", title: "The first durable visit, and what it changed in how the garden is watered" }, { kind: "lesson", record_id: null, title: "Visits are durable", staged: true }, { kind: "diary", record_id: "ex:diary-2", title: "", visibility: "private" }] },
    ],
    activities: [{ id: `${runId}:t1`, run_id: runId, execution_id: "t1", node_id: "act", kind: "tool", effect_type: "tool_calls", name: "fetch_url", status: "completed", started_at: "2026-10-26T08:30:00Z", ended_at: "2026-10-26T08:31:00Z", seqs: [1], step_ids: ["t1"], order: order("2026-10-26T08:30:00Z", 1), tool_calls: [{ id: "c1", name: "fetch_url", arguments: { url: "https://example.org/a/very/long/path/that/does/not/break/anywhere/at/all" }, status: "completed", output: "ok" }] }],
    artifacts: [], usage: { input_tokens: 10, output_tokens: 20, total_tokens: 30, llm_calls: 1 }, warnings: [],
  };
}
const seen = { history: 0, view: 0, turns: 0 };
function answer(path, mode) {
  if (path === "api/connection/gateway") return json({ ok: true, has_session: true, gateway_url: "http://fake", gateway: { ok: true, principal: { user_id: "demo" } } });
  if (path.startsWith("api/gateway/runs?")) return json({ items: sessions, has_more: false });
  let m = /^api\/gateway\/runs\/([^/?]+)\/input_data/.exec(path);
  if (m) return json({ input_data: { prompt: titles[m[1]] || "" } });
  // "ledger_fold": a gateway before 0.17.0 (no view route: FastAPI's unmatched-route answer), so
  // the chat folds the ledger, labeled. "replay_view": AbstractGateway >= 0.17.0 serves the view.
  if (path === "api/gateway/runs/earlier-gone/view") return json({ detail: "Run not found" }, 404);
  m = /^api\/gateway\/runs\/([^/?]+)\/view$/.exec(path);
  if (m) { seen.view += 1; return mode === "replay_view" ? json(viewFor(m[1])) : json({ detail: "Not Found" }, 404); }
  if (/^api\/gateway\/runs\/[^/?]+\/view\/stream$/.test(path)) return mode === "replay_view" ? { status: 200, contentType: "text/event-stream", body: "event: done\ndata: {}\n\n" } : json({ detail: "Not Found" }, 404);
  // panel-chat 0.6.2 lists a conversation's turns from a SMALL bundle (no sub-runs, one ledger item): not the
  // ledger fold's full bundle, counted apart.
  m = /^api\/gateway\/runs\/([^/?]+)\/history_bundle\?include_session=true&include_subruns=false&ledger_max_items=1/.exec(path);
  // Two earlier turns: one renders, one cannot be read (its labeled "History" note must fit too).
  if (m) { seen.turns += 1; return json({ session: { session_id: "s1", turns: [{ run_id: "earlier-ok" }, { run_id: "earlier-gone" }, { run_id: m[1] }] } }); }
  if (/^api\/gateway\/runs\/[^/?]+\/history_bundle/.test(path)) { seen.history += 1; return json(bundle); }
  if (/^api\/gateway\/runs\/[^/?]+\/ledger\/stream/.test(path)) return { status: 200, contentType: "text/event-stream", body: "" };
  if (/^api\/gateway\/runs\/[^/?]+\/ledger/.test(path)) return json({ items: [], next_after: 0 });
  m = /^api\/gateway\/runs\/([^/?]+)$/.exec(path);
  if (m) return json({ run_id: m[1], status: "completed", session_id: "s1" });
  // Automations (W10): the list as the gateway serves it (ADR 0048), one automation, its runs.
  if (path === "api/gateway/automations/defaults") return json({ growing_max_tokens: 50000 });
  // The Edit form: the schedule preview (POST), the email status and the Model field's reads.
  if (path === "api/gateway/automations/schedule-preview") return json({ schedule_text: "Every day at 08:00", schedule_rule_text: "Every day at 08:00", time_zone: "Europe/Paris", next_run_at: "2026-11-03T07:00:00Z" });
  if (path === "api/gateway/me/email") return json({ configured: true, effective_enabled: true, address: "me@example.org" });
  if (path.startsWith("api/gateway/discovery/providers?")) return json({ items: [{ id: "lmstudio", label: "LM Studio" }] });
  if (/^api\/gateway\/discovery\/providers\/[^/]+\/models/.test(path)) return json({ models: ["qwen3-4b"] });
  if (path.startsWith("api/gateway/discovery/models/capabilities")) return json({ capabilities: {} });
  if (path === "api/gateway/config/capability-defaults") return json({ routes: [{ key: "output.text", provider: "lmstudio", model: "qwen3-4b", source: "gateway" }] });
  if (path.startsWith("api/gateway/automations?status=archived")) return json({ items: [automation("auto-old", "Old monitor", "archived", "archived")], next_cursor: null });
  if (path.startsWith("api/gateway/automations?")) return json({ items: automationRows, next_cursor: null, failed_automations_count: 1, paused_automations_count: 1, archived_automations_count: 1, archived_automations: 1 });
  m = /^api\/gateway\/automations\/([^/?]+)\/occurrences/.exec(path);
  if (m) return json({ items: m[1] === "auto-running" ? [{ ...occurrences[0], run_id: "occ-run-4", index: 4, status: "running", user_turn: BRIEF, answer: "", finished_at: undefined }, ...occurrences] : occurrences, next_cursor: null });
  m = /^api\/gateway\/automations\/([^/?]+)$/.exec(path);
  if (m) {
    const row = automationRows.find((r) => r.automation_id === m[1]) || automationRows[0];
    const s = row.current_occurrence ? { ...row, current_occurrence: { ...row.current_occurrence, live: LIVE } } : row;
    return json({ summary: s, active_revision: 2, definition: { revision: 2, title: s.title, target: { flow_id: "@default", interface: "abstractcode.agent.v1", input_data: { prompt: LONG } }, context: { mode: "growing" }, policy: { tool_approval: "auto" }, trigger: s.trigger } });
  }
  if (path.startsWith("api/gateway/bundles?")) return json({ executable_for: "abstractcode.agent.v1", items: [
    { bundle_id: "digest", bundle_version: "1.0.0", owner: { kind: "gateway" }, shipped: true, entrypoints: [{ flow_id: "main", name: "Daily digest", interfaces: ["abstractcode.agent.v1"] }] }] });
  if (path.startsWith("api/gateway/discovery/tools")) return json({ items: [
    { name: "web_search", toolset: "web", enabled: true, approval_default: "ask", risk_rank: 1, description: "Search the web." },
    { name: "fetch_url", toolset: "web", enabled: true, approval_default: "ask", risk_rank: 1, description: "Read a web page." },
    { name: "write_file", toolset: "files", enabled: true, approval_default: "ask", risk_rank: 2, description: "Write a file in the workspace." },
  ] });
  if (path.startsWith("api/gateway/discovery/capabilities")) return json({ capabilities: {} });
  if (path.startsWith("api/gateway/voice/defaults")) return json({ tts: { configured: true, provider: "piper", model: "en_US-amy" }, stt: { configured: true, provider: "faster-whisper", model: "large-v3" }, source: "gateway" });
  if (path.startsWith("api/gateway/voice/voices")) return json({ items: [] });
  if (path.startsWith("api/gateway/me/events/stream")) return { status: 200, contentType: "text/event-stream", body: "" };
  if (path.startsWith("api/gateway/me/events")) return json({ events: [], head: 0, next_after: 0, more: false });
  return json({ detail: `fake gateway: no route for ${path}` }, 404);
}

const server = createAssistantServer({ defaultGatewayUrl: "http://127.0.0.1:9" });
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const base = `http://127.0.0.1:${server.address().port}/`;
const browser = await chromium.launch({ executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE || undefined });
const failures = [];
try {
  // CHECK_LAYOUT_ONLY=conversation | automations runs one part; CHECK_LAYOUT_SIZES=1440x900,844x390
  // only those automation sizes (a slow machine runs the check in parts).
  for (const mode of process.env.CHECK_LAYOUT_ONLY === "automations" ? [] : ["ledger_fold", "replay_view"]) {
  for (const [w, h] of [[420, 700], [760, 700], [1024, 768], [1280, 900]]) {
    for (const scheme of ["light", "dark"]) {
      seen.history = 0; seen.view = 0; seen.turns = 0;
      // Below 1024 px: a touch device (coarse pointer), where every target must reach 44 px.
      // From 1024 px: a mouse; the kit sizes its own controls for a fine pointer there, and
      // the 44 px rule covers the app's own controls (.aa-*).
      const touch = w < 1024;
      const ctx = await browser.newContext({ viewport: { width: w, height: h }, colorScheme: scheme, hasTouch: touch, isMobile: touch });
      await ctx.route("**/api/**", (route) => {
        const u = new URL(route.request().url());
        return route.fulfill(answer(u.pathname.slice(1) + u.search, mode));
      });
      const page = await ctx.newPage();
      const errors = [];
      page.on("pageerror", (e) => errors.push(String(e)));
      await page.goto(base);
      if (w < 1024) {
        await page.getByRole("button", { name: "Open Conversations" }).click();
        await page.locator(".aa-session").first().waitFor();
        if (shots) await page.screenshot({ path: join(shots, `list-${w}x${h}-${scheme}.png`) });
      }
      await page.locator(".aa-session").first().click();
      await page.locator(".pc-chat-item--user").first().waitFor();
      // A reply's notice badge opened: its panel and its Close are measured with the rest.
      if (mode === "replay_view") await page.locator(".pc-chat-notice").first().click();
      await page.waitForTimeout(150);
      const m = await page.evaluate(() => {
        const vw = window.innerWidth;
        const visible = (e) => {
          const r = e.getBoundingClientRect();
          const st = getComputedStyle(e);
          return r.width > 0 && r.height > 0 && st.visibility !== "hidden" && st.display !== "none";
        };
        const coarse = matchMedia("(pointer: coarse)").matches;
        // The part of an element left visible by its clipping ancestors (an
        // ellipsised one-line preview clips a long link; that is not off screen).
        const clipped = (e) => {
          const r = e.getBoundingClientRect();
          let left = r.left, right = r.right;
          for (let p = e.parentElement; p; p = p.parentElement) {
            const st = getComputedStyle(p);
            // Only a hiding clip: a scrolling container is covered by the scrollWidth checks.
            if (st.overflowX === "hidden" || st.overflowX === "clip") {
              const pr = p.getBoundingClientRect();
              left = Math.max(left, pr.left);
              right = Math.min(right, pr.right);
            }
          }
          return { width: Math.max(0, right - left), height: r.height, left, right };
        };
        // Links inside running text (Markdown prose and one-line previews) are
        // exempt from the 44 px target size, as WCAG 2.5.8 exempts inline targets;
        // every button and every standalone link is still measured.
        const inline = (b) => b.matches("a.pc-md_link");
        const boxes = [...document.querySelectorAll("button, a[href]")].filter(visible).map((b) => {
          const r = clipped(b);
          const own = Boolean(b.closest("[class*='aa-']")) && !b.closest("[class*='pc-'], [class*='af-']");
          return { t: (b.getAttribute("aria-label") || b.textContent || "").trim().slice(0, 24), w: Math.round(r.width), h: Math.round(r.height), left: Math.round(r.left), right: Math.round(r.right), sized: (coarse || own) && !inline(b) };
        });
        // Blocks of the conversation must sit inside the viewport too: a
        // scrolling container (the thread) can hide an overflow from the page.
        const blocks = [...document.querySelectorAll(".aa-chat__header, .aa-chat__notes, .pc-chat-item, .pc-workflow-interaction, .pc-composer, .aa-sidebar")]
          .filter(visible)
          .map((e) => ({ t: e.className.split(" ")[0], ...(({ left, right }) => ({ left: Math.round(left), right: Math.round(right) }))(e.getBoundingClientRect()) }))
          .filter((b) => b.right > vw + 0.5 || b.left < -0.5);
        const thread = document.querySelector(".pc-chat-thread");
        return {
          blocks,
          threadOverflow: thread ? thread.scrollWidth - thread.clientWidth : 0,
          // What sticks out of the thread (named when it scrolls sideways).
          threadCulprits: thread && thread.scrollWidth > thread.clientWidth ? [...thread.querySelectorAll("*")].filter((e) => {
            if (e.getBoundingClientRect().right <= thread.getBoundingClientRect().left + thread.clientWidth + 0.5) return false;
            // Not one an inner scroller clips (a code block scrolls its own lines).
            for (let p = e.parentElement; p && p !== thread; p = p.parentElement) if (getComputedStyle(p).overflowX !== "visible") return false;
            return true;
          }).slice(0, 4).map((e) => `${e.tagName.toLowerCase()}.${String(e.className).split(" ").join(".")} (${Math.round(e.getBoundingClientRect().width)} px)`)
            // Else a direct child whose margin box ends past the thread (the kit's gutter margin on a fixed width).
            .concat([...thread.children].filter((e) => e.getBoundingClientRect().right + parseFloat(getComputedStyle(e).marginRight || "0") > thread.getBoundingClientRect().left + thread.clientWidth + 0.5)
              .slice(0, 3).map((e) => `${e.tagName.toLowerCase()}.${String(e.className).split(" ")[0]} (width ${getComputedStyle(e).width}, margin-right ${getComputedStyle(e).marginRight})`)) : [],
          sidebarShown: [...document.querySelectorAll(".aa-sidebar")].some(visible),
          scrollWidth: document.documentElement.scrollWidth,
          clientWidth: document.documentElement.clientWidth,
          offscreen: boxes.filter((b) => b.right > vw + 0.5 || b.left < -0.5),
          small: boxes.filter((b) => b.sized && (b.w < 44 || b.h < 44)),
          coarse,
        };
      });
      const tag = `${mode}-${w}x${h}-${scheme}`;
      // The conversation came from where the mode says, and the fallback is labeled.
      const hint = await page.locator(".aa-chat__source").count();
      if (mode === "replay_view" && (seen.history > 0 || seen.view === 0)) failures.push(`${tag}: not rendered from the replay view (history ${seen.history}, view ${seen.view})`);
      if (mode === "replay_view" && seen.turns === 0) failures.push(`${tag}: the conversation's turns were not listed (panel-chat 0.6.2)`);
      if (mode === "replay_view" && !(await page.getByText("could not be restored", { exact: false }).count())) failures.push(`${tag}: the unreadable earlier turn is not labeled`);
      if (mode === "replay_view" && hint) failures.push(`${tag}: the ledger-fold label shows while the view is used`);
      if (mode === "replay_view" && (await page.locator(".pc-chat-notice").count()) < 3) failures.push(`${tag}: the reply's notice badges are not shown`);
      if (mode === "replay_view" && !(await page.locator(".pc-chat-notice-pop__close").count())) failures.push(`${tag}: a notice badge did not open its panel`);
      if (mode === "ledger_fold" && !hint) failures.push(`${tag}: the ledger fold is not labeled`);
      if (touch && !m.coarse) failures.push(`${tag}: the touch emulation did not give a coarse pointer`);
      if (m.scrollWidth > m.clientWidth) failures.push(`${tag}: the page scrolls sideways (scrollWidth ${m.scrollWidth} > clientWidth ${m.clientWidth})`);
      for (const b of m.blocks) failures.push(`${tag}: ${b.t} is outside the viewport (${b.left}..${b.right})`);
      if (m.threadOverflow > 0) failures.push(`${tag}: the conversation scrolls sideways by ${m.threadOverflow} px (${m.threadCulprits.join(" | ")})`);
      // Below 1024 px an open conversation is the whole page: the list is a sheet, closed after picking.
      if (w < 1024 && m.sidebarShown) failures.push(`${tag}: the conversation list is still on screen after opening a conversation`);
      if (w >= 1024 && !m.sidebarShown) failures.push(`${tag}: no conversation list beside the conversation`);
      for (const b of m.offscreen) failures.push(`${tag}: "${b.t}" is off screen (${b.left}..${b.right})`);
      for (const b of m.small) failures.push(`${tag}: "${b.t}" is ${b.w}x${b.h}, under 44 px`);
      for (const e of errors) failures.push(`${tag}: page error ${e}`);
      if (shots) await page.screenshot({ path: join(shots, `conversation-${tag}.png`) });
      // The thread is what scrolls (never the page around it), so its jump buttons appear once the
      // person scrolls away from the bottom (panel-chat 0.9.17, every width).
      const thread = page.locator(".aa-chat .pc-chat-thread");
      const scrolls = await thread.evaluate((e) => e.scrollHeight > e.clientHeight + 1);
      const outer = await page.evaluate(() => [document.scrollingElement, document.querySelector(".aa-experience")].some((e) => e && e.scrollHeight > e.clientHeight + 1));
      if (!scrolls && outer) failures.push(`${tag}: the page around the conversation scrolls instead of its thread`);
      else if (scrolls) {
        await thread.evaluate((e) => { e.scrollTop = 0; e.dispatchEvent(new Event("scroll")); });
        await page.waitForTimeout(250);
        if ((await page.locator(".aa-chat .pc-chat-jump").getAttribute("data-visible")) !== "true") failures.push(`${tag}: the conversation's jump buttons do not appear on scroll`);
        if (shots) await page.screenshot({ path: join(shots, `conversation-${tag}-scrolled.png`) });
      }
      // Settings → Voice (a drawer panel): it opens, names the gateway default, and fits.
      await page.getByRole("button", { name: "Assistant settings", exact: true }).click();
      await page.getByRole("heading", { name: "Voice" }).waitFor();
      await page.waitForTimeout(150);
      const settings = await page.evaluate(() => ({
        scrollWidth: document.documentElement.scrollWidth,
        clientWidth: document.documentElement.clientWidth,
        text: document.querySelector(".aa-settings")?.textContent || "",
      }));
      if (settings.scrollWidth > settings.clientWidth) failures.push(`${tag}: with Settings open the page scrolls sideways (${settings.scrollWidth} > ${settings.clientWidth})`);
      if (!/Gateway default · piper \/ en_US-amy/.test(settings.text)) failures.push(`${tag}: Settings → Voice does not name the gateway default`);
      if (shots) await page.screenshot({ path: join(shots, `settings-${tag}.png`) });
      console.log(`${tag}: scrollWidth ${m.scrollWidth}/${m.clientWidth}, off screen ${m.offscreen.length}, under 44 px ${m.small.length}`);
      await ctx.close();
    }
  }
  }
  // Automations (W10 + automations wave): the list (Failed open, Paused and Archived opened), an
  // automation's page, Edit (the kit's form), a failed one, a running one, and New, at
  // every width including a 400 px phone, light and dark: nothing scrolls sideways, nothing is off
  // screen, every control reaches 44 px on touch and the app's own everywhere.
  // 1366 x 650 and 844 x 390: short screens, where a pinned header card and message box can leave
  // the thread a strip.
  const sizes = process.env.CHECK_LAYOUT_SIZES ? new Set(process.env.CHECK_LAYOUT_SIZES.split(",")) : null;
  for (const [w, h] of (process.env.CHECK_LAYOUT_ONLY === "conversation" ? [] : [[360, 780], [375, 812], [390, 844], [400, 860], [430, 932], [760, 900], [1000, 700], [1024, 768], [1440, 900], [1366, 650], [844, 390]]).filter(([w, h]) => !sizes || sizes.has(`${w}x${h}`))) {
    for (const scheme of ["light", "dark"]) {
      const touch = w < 1024;
      const ctx = await browser.newContext({ viewport: { width: w, height: h }, colorScheme: scheme, hasTouch: touch, isMobile: touch });
      await ctx.route("**/api/**", (route) => {
        const u = new URL(route.request().url());
        return route.fulfill(answer(u.pathname.slice(1) + u.search, "replay_view"));
      });
      const page = await ctx.newPage();
      const errors = [];
      page.on("pageerror", (e) => errors.push(String(e)));
      await page.goto(base);
      const tag = `automations-${w}x${h}-${scheme}`;
      const openNav = async () => { if (w < 1024) await page.getByRole("button", { name: /^Open (Conversations|Automations)$/ }).click(); };
      await openNav();
      await page.getByRole("button", { name: "Automations", exact: true }).click();
      await page.getByText("Morning digest").first().waitFor();
      const paused = page.getByRole("button", { name: /Paused · 1/ });
      const archived = page.getByRole("button", { name: /Archived · 1/ });
      if (!(await paused.count())) failures.push(`${tag}: no "Paused · 1" section`);
      if (await page.getByText("Consolidate my notes").count()) failures.push(`${tag}: a paused automation shows among the active ones`);
      // Spec A: "Failed · 1" between the main list and Paused, open by default (its card shown).
      const failedFold = page.locator('button[data-action="fold-failed"]');
      if ((await failedFold.textContent())?.trim() !== "Failed · 1") failures.push(`${tag}: no "Failed · 1" fold`);
      if ((await failedFold.getAttribute("aria-expanded")) !== "true") failures.push(`${tag}: the Failed fold is not open by default`);
      if (!(await page.getByText("Broken digest").isVisible())) failures.push(`${tag}: the failed automation is not shown in its open fold`);
      const foldTop = async (l) => (await l.boundingBox())?.y ?? -1;
      if (!((await foldTop(page.getByText("Watch the news").first())) < (await foldTop(failedFold)) && (await foldTop(failedFold)) < (await foldTop(paused))))
        failures.push(`${tag}: Failed is not between the main list and Paused`);
      if (shots) await page.screenshot({ path: join(shots, `${tag}-list-failed.png`) });
      await paused.click();
      await archived.click();
      await page.getByText("Old monitor").waitFor();
      await page.waitForTimeout(150);
      await measureView(page, `${tag}-list`, errors);
      if (shots) await page.screenshot({ path: join(shots, `${tag}-list.png`) });
      await page.getByRole("button", { name: /Morning digest/ }).first().click();
      await page.locator(".aa-automation-page .pc-chat-thread").waitFor();
      await page.locator(".aa-automation-page .pc-chat-item").first().waitFor();
      // The earlier failed run (#2) is hidden behind the kit's one line (panel-chat 0.9.17); Show
      // reveals it, Hide puts it back (the choice is the app's, per account).
      const errorsLine = page.locator(".aa-automation-page .pc-chat-errors");
      await errorsLine.waitFor();
      if (!/1 failed run hidden/.test((await errorsLine.textContent()) || "")) failures.push(`${tag}: no "1 failed run hidden" line`);
      if (await page.locator(".aa-automation-page .pc-chat-thread").getByText("The provider could not be reached.").count()) failures.push(`${tag}: an earlier failed run shows by default`);
      await errorsLine.locator('[data-action="toggle-errors"]').click();
      await page.locator(".aa-automation-page .pc-chat-thread").getByText("The provider could not be reached.").first().waitFor();
      if (shots) await page.screenshot({ path: join(shots, `${tag}-page-errors-shown.png`) });
      await errorsLine.locator('[data-action="toggle-errors"]').click();
      await page.getByRole("group", { name: "A run asks for approval" }).waitFor();
      // On a short pane the request is one row: Details opens the whole card (Approve all).
      const approvalDetails = page.locator(".aa-approval__details");
      if (await approvalDetails.isVisible()) {
        if (shots) await page.screenshot({ path: join(shots, `${tag}-approval-row.png`) });
        await approvalDetails.click();
      }
      await page.getByRole("button", { name: "Approve all" }).waitFor();
      if (await approvalDetails.isVisible()) await approvalDetails.click();
      await page.waitForTimeout(150);
      // An automation reads like a chat: the kit's header card first, the shared thread second,
      // nothing between; no fabricated "[Trigger…" text; each answer has its speaker.
      // panel-chat's AutomationView: its top (the header card, or one row with Controls) then the runs.
      const structure = await page.evaluate(() => [...(document.querySelector(".aa-automation-page > .pc-automation-view")?.children ?? [])].map((e) => e.className));
      if (structure.length !== 2 || !/\bpc-automation-view__top\b/.test(structure[0]) || !/\bpc-workflow-chat\b/.test(structure[1]))
        failures.push(`${tag}: the automation page is not the view's top then the thread (${structure.join(" | ")})`);
      if (await page.evaluate(() => (document.querySelector(".aa-automation-page")?.innerText ?? "").split("\n").some((l) => l.trim().startsWith("[Trigger"))))
        failures.push(`${tag}: a message starts with "[Trigger"`);
      const answers = page.locator(".aa-automation-page .pc-chat-item--assistant");
      if (!(await answers.count()) || (await answers.first().locator("[data-speak-state]").count()) !== 1) failures.push(`${tag}: an answer has no speaker`);
      // Jump buttons appear once the person scrolls away from the bottom.
      await page.locator(".aa-automation-page .pc-chat-thread").evaluate((e) => { e.scrollTop = 0; e.dispatchEvent(new Event("scroll")); });
      await page.waitForTimeout(250);
      if ((await page.locator(".aa-automation-page .pc-chat-jump").getAttribute("data-visible")) !== "true") failures.push(`${tag}: the jump buttons do not appear on scroll`);
      // A run's tool request needs the person: it stays in view without opening Controls; the thread
      // keeps the rest (printed), and nothing around it scrolls.
      if (!(await page.getByRole("group", { name: "A run asks for approval" }).isVisible())) failures.push(`${tag}: the pending tool request is not in view`);
      const busyRoom = await threadRoom(page);
      console.log(`${tag}: automation thread ${Math.round(busyRoom.share * 100)}% of the height under the top bar, with a tool request pending`);
      if (busyRoom.outer.length) failures.push(`${tag}: something around the automation thread scrolls: ${busyRoom.outer.join(", ")}`);
      await openHeader(page);
      await measureView(page, `${tag}-page`, errors, HEADER.active);
      if (shots) await page.screenshot({ path: join(shots, `${tag}-page.png`) });
      await page.locator('.af-auto-headcard [data-action="edit"]').click();
      await page.getByRole("heading", { name: "Edit" }).waitFor();
      await page.getByLabel("Task").waitFor();
      // The kit's Edit form, inline, every section in its order, this app's Active switch above it.
      const sections = await page.locator(".af-auto__revise [data-section]").evaluateAll((els) => els.map((e) => e.getAttribute("data-section")));
      if (sections.join(",") !== "what,model,schedule,memory,tools,results") failures.push(`${tag}: the Edit form's sections are ${sections.join(",") || "absent"}`);
      if (!(await page.locator('.aa-edit__active [data-action="active"]').count())) failures.push(`${tag}: no Active switch above the Edit form`);
      await page.waitForTimeout(150);
      await measureView(page, `${tag}-edit`, errors);
      if (shots) await page.screenshot({ path: join(shots, `${tag}-edit.png`), fullPage: false });
      // The whole form, section by section (the page scrolls; the bar stays at the bottom).
      if (shots) {
        const form = page.locator(".aa-form-page");
        const total = await form.evaluate((e) => e.scrollHeight);
        for (let y = 0, i = 1; y < total; y += h - 120, i++) {
          await form.evaluate((e, top) => { e.scrollTop = top; }, y);
          await page.waitForTimeout(60);
          await page.screenshot({ path: join(shots, `${tag}-edit-${i}.png`) });
        }
      }
      await page.getByRole("button", { name: "Cancel" }).click();
      // Spec D: a failed automation reads as Failed with the kit's note, Edit enabled; its Edit page
      // has the Active switch off and enabled ("turn it back on").
      await openNav();
      await page.getByRole("button", { name: /Broken digest/ }).first().click();
      await openHeader(page);
      await page.locator('.af-auto-headcard [data-fact="failed"]').waitFor();
      await page.locator(".aa-automation-page .pc-chat-item").first().waitFor();
      if (await page.locator(".af-auto-headcard").getByText("Ended").count()) failures.push(`${tag}: a failed automation that can be resumed reads "Ended"`);
      // Two lines: the kit's explanation, then the served reason (a plain fact); and the page's own Active switch.
      const noteLines = (await page.locator('.af-auto-headcard [data-fact="failed"] .af-auto__notice-words > span').allTextContents()).map((t) => t.trim());
      if (JSON.stringify(noteLines) !== JSON.stringify(["This automation hit a problem and has not restarted by itself. You can restart it now.", "It stopped on 7 Nov while starting run #38."]))
        failures.push(`${tag}: the failed note is not the explanation then the served reason: ${JSON.stringify(noteLines)}`);
      const pageSwitch = page.locator('.af-auto-headcard [data-action="active"]');
      if (!(await pageSwitch.count()) || (await pageSwitch.getAttribute("aria-checked")) !== "false" || (await pageSwitch.isDisabled()))
        failures.push(`${tag}: a failed automation's page has no Active switch (off, enabled)`);
      await measureView(page, `${tag}-failed`, errors, HEADER.failed);
      if (shots) await page.screenshot({ path: join(shots, `${tag}-failed.png`) });
      // A paused automation's header (the switch off, Run now there): the same one row.
      await openNav();
      await page.getByRole("button", { name: /Consolidate my notes/ }).first().click();
      await openHeader(page);
      await page.locator(".af-auto-headcard .af-auto__controls").waitFor();
      await page.waitForTimeout(150);
      await measureView(page, `${tag}-paused`, errors, HEADER.paused);
      if (shots) await page.screenshot({ path: join(shots, `${tag}-paused.png`) });
      await openNav();
      await page.getByRole("button", { name: /Broken digest/ }).first().click();
      await openHeader(page);
      await page.locator('.af-auto-headcard [data-fact="failed"]').waitFor();
      await page.locator('.af-auto-headcard [data-action="edit"]').click();
      const active = page.locator('.aa-edit__active [data-action="active"]');
      await active.waitFor();
      if ((await active.getAttribute("aria-checked")) !== "false" || (await active.getAttribute("aria-disabled")) === "true" || (await active.isDisabled()))
        failures.push(`${tag}: a failed automation's Active switch is not off and enabled`);
      // Turning it on is a change of this page's own (hostChanged): Save is enabled, and leaving
      // asks the form's one Discard question.
      await active.click();
      if (!(await page.locator('[data-action="edit-save"]').isEnabled())) failures.push(`${tag}: turning a failed automation back on does not enable Save`);
      await page.getByRole("button", { name: "Cancel" }).click();
      if ((await page.locator('[data-action="edit-discard"]').count()) !== 1) failures.push(`${tag}: leaving with the switch turned on does not ask the one Discard question`);
      else {
        await page.waitForTimeout(300); // the bar's buttons and the switch finish their transitions
        if (shots) await page.screenshot({ path: join(shots, `${tag}-failed-edit-discard.png`) });
        await page.locator('[data-action="edit-discard"]').click();
      }
      // Spec B + C: a running automation opens on its newest run (its Task message at the top of the
      // thread, not stuck to the bottom), its Working… message carries the live line, and the 3 s
      // re-read never scrolls.
      await openNav();
      await page.getByRole("button", { name: /Watch the news/ }).first().click();
      await page.locator(".af-auto-live").waitFor({ state: "attached" });
      await page.waitForTimeout(300);
      const opened = () => page.evaluate(() => {
        const thread = document.querySelector(".aa-automation-page .pc-chat-thread");
        const users = [...document.querySelectorAll(".aa-automation-page .pc-chat-item--user")];
        const task = users[users.length - 1];
        const line = document.querySelector(".aa-automation-page .pc-chat-errors");
        return thread && task ? { top: Math.round(task.getBoundingClientRect().top - thread.getBoundingClientRect().top), line: line ? Math.round(line.getBoundingClientRect().bottom - thread.getBoundingClientRect().top) : 0, scrollTop: Math.round(thread.scrollTop),
          max: thread.scrollHeight - thread.clientHeight, live: document.querySelector(".af-auto-live")?.textContent || "" } : null;
      });
      const first = await opened();
      if (!first) failures.push(`${tag}: the running automation's thread or newest Task message is missing`);
      else {
        // Under the kit's sticky errors line when there is one (it never covers the opened message).
        if (first.top < -2 || first.top > first.line + 24) failures.push(`${tag}: the newest run's Task message is not at the top (${first.top} px from it, errors line ${first.line} px)`);
        if (first.scrollTop >= first.max - 20) failures.push(`${tag}: the thread is stuck to the bottom instead of opening on the newest run`);
        if (!/^\d+:\d\d · .+7 steps so far$/.test(first.live)) failures.push(`${tag}: the live line reads "${first.live}"`);
        await page.waitForTimeout(3500);
        const later = await opened();
        if (later && later.scrollTop !== first.scrollTop) failures.push(`${tag}: the 3 s re-read scrolled the thread (${first.scrollTop} -> ${later.scrollTop})`);
      }
      await openHeader(page);
      await measureView(page, `${tag}-running`, errors, HEADER.running);
      // A stored title longer than 120 characters opens unchanged, and nothing is to save.
      if (shots) await page.screenshot({ path: join(shots, `${tag}-running.png`) });
      await openNav();
      await page.getByRole("button", { name: /^Please read the whole quarterly/ }).first().click();
      // Nothing pending here: panel-chat's AutomationView keeps the runs at least half the height
      // under the top bar at these sizes (a strip of a thread fails).
      await page.locator(".aa-automation-page .pc-chat-thread").waitFor();
      await page.waitForTimeout(300);
      const room = await threadRoom(page);
      console.log(`${tag}: automation thread ${Math.round(room.share * 100)}% of the height under the top bar`);
      if (shots) await page.screenshot({ path: join(shots, `${tag}-plain.png`) });
      if (SHARE_SIZES.has(`${w}x${h}`) && room.share < 0.5) failures.push(`${tag}: the automation thread keeps ${Math.round(room.share * 100)}% of the height under the top bar`);
      if (room.outer.length) failures.push(`${tag}: something around the automation thread scrolls: ${room.outer.join(", ")}`);
      await openHeader(page);
      await page.locator('.af-auto-headcard [data-action="edit"]').click();
      await page.getByLabel("Title").waitFor();
      if ((await page.getByLabel("Title").inputValue()) !== LONG) failures.push(`${tag}: a long stored title does not open unchanged in Edit`);
      if (await page.locator('[data-action="edit-save"]').isEnabled()) failures.push(`${tag}: Save is enabled on an untouched long-titled automation`);
      if (shots) await page.screenshot({ path: join(shots, `${tag}-edit-long-title.png`) });
      await page.getByRole("button", { name: "Cancel" }).click();
      await openNav();
      await page.getByRole("button", { name: /Watch the news/ }).first().click();
      await page.locator(".af-auto-live").waitFor({ state: "attached" });
      if (shots) await page.screenshot({ path: join(shots, `${tag}-running.png`) });
      if (shots) {
        await page.locator(".aa-automation-page .pc-chat-thread").evaluate((e) => { e.scrollTop = e.scrollHeight; });
        await page.waitForTimeout(100);
        await page.screenshot({ path: join(shots, `${tag}-running-live.png`) });
      }
      await openNav();
      await page.getByRole("button", { name: "New", exact: true }).click();
      await page.getByRole("heading", { name: "New automation" }).waitFor();
      // Its tools, opened (the watch's Tools page for "This automation").
      await page.getByRole("button", { name: /^Change/ }).first().click();
      await page.getByText("It runs on its own: a tool on Ask waits for you.").waitFor();
      await page.waitForTimeout(150);
      await measureView(page, `${tag}-new`, errors);
      if (shots) await page.screenshot({ path: join(shots, `${tag}-new.png`) });
      for (const e of errors) failures.push(`${tag}: page error ${e}`);
      console.log(`${tag}: list, page, edit, failed, running and new checked`);
      await ctx.close();
    }
  }
} finally {
  await browser.close();
  server.close();
}

/** The automation thread's share of the height under the top bar, and any scroller around it. */
async function threadRoom(page) {
  return page.locator(".aa-automation-page .pc-chat-thread").evaluate((t) => {
    const bar = Math.max(0, document.querySelector(".af-shell__top")?.getBoundingClientRect().bottom ?? 0);
    const r = t.getBoundingClientRect();
    const outer = [];
    for (let p = t.parentElement; p && p !== document.documentElement; p = p.parentElement) {
      const cs = getComputedStyle(p);
      if (/(auto|scroll)/.test(cs.overflowY) && p.scrollHeight > p.clientHeight + 1) outer.push(String(p.className).slice(0, 50));
    }
    return { share: (Math.min(r.bottom, innerHeight) - Math.max(r.top, bar)) / (innerHeight - bar), outer };
  });
}

/**
 * The automation's header card, shown: panel-chat's AutomationView turns it into one row with
 * Controls when the full card would leave the runs less than most of the height; Controls opens it.
 */
async function openHeader(page) {
  await page.locator(".aa-automation-page .pc-chat-thread").waitFor();
  await page.waitForTimeout(150);
  const toggle = page.locator('.aa-automation-page .pc-automation-view[data-header="compact"] [data-action="toggle-header"]');
  if ((await toggle.count()) && (await toggle.getAttribute("aria-expanded")) !== "true") await toggle.click();
  await page.locator(".aa-automation-page .af-auto-headcard").waitFor();
}

/**
 * No sideways scroll, nothing off screen, 44 px targets (touch: all; mouse: the app's own).
 * A control in a row that scrolls sideways (the header card's chips on a phone: one row you swipe,
 * by design) is measured where a swipe brings it, and must then be wholly on screen. A pill that
 * keeps its geometry and grows an invisible 44 px hit area (the kit's `::after` rule for chips)
 * counts that area only when a tap 21 px above, below, left and right of its centre lands on it.
 */
async function measureView(page, tag, errors, expected = null) {
  const m = await page.evaluate(() => {
    const vw = window.innerWidth;
    const coarse = matchMedia("(pointer: coarse)").matches;
    const visible = (e) => { const r = e.getBoundingClientRect(); const st = getComputedStyle(e); return r.width > 0 && r.height > 0 && st.visibility !== "hidden" && st.display !== "none"; };
    const swipeRow = (e) => {
      for (let p = e.parentElement; p && p !== document.body; p = p.parentElement) {
        if (["auto", "scroll"].includes(getComputedStyle(p).overflowX) && p.scrollWidth > p.clientWidth + 1) return p;
      }
      return null;
    };
    const hitArea = (e, r) => {
      const a = getComputedStyle(e, "::after");
      if (a.content === "none" || a.position !== "absolute") return null;
      const w = parseFloat(a.width);
      const h = parseFloat(a.height);
      if (!Number.isFinite(w) || !Number.isFinite(h)) return null;
      const cx = r.left + r.width / 2;
      const cy = r.top + r.height / 2;
      const lands = [[cx, cy - 21], [cx, cy + 21], [cx - 21, cy], [cx + 21, cy]].every(([x, y]) => {
        const hit = document.elementFromPoint(x, y);
        return Boolean(hit) && (hit === e || e.contains(hit));
      });
      return lands ? { w: Math.max(w, r.width), h: Math.max(h, r.height) } : null;
    };
    // A search input's target is its 44 px label (.aa-search), as in the conversation list.
    const targets = [...document.querySelectorAll("button, a[href], input, select, textarea, .aa-search")].filter((e) => !e.matches(".aa-search input"));
    const boxes = targets.filter(visible).map((b) => {
      const row = swipeRow(b);
      const kept = row ? row.scrollLeft : 0;
      if (row) b.scrollIntoView({ block: "nearest", inline: "nearest" });
      const r = b.getBoundingClientRect();
      const area = hitArea(b, r);
      if (row) row.scrollLeft = kept;
      const own = Boolean(b.closest("[class*='aa-']")) && !b.closest("[class*='pc-'], [class*='af-']");
      const inline = b.matches("a.pc-md_link") || b.matches("input[type=checkbox], input[type=radio]");
      return { t: (b.getAttribute("aria-label") || b.textContent || b.getAttribute("placeholder") || b.tagName).trim().slice(0, 24), w: Math.round(area?.w ?? r.width), h: Math.round(area?.h ?? r.height), left: Math.round(r.left), right: Math.round(r.right), sized: (coarse || own) && !inline };
    });
    // An automation's header: its controls share ONE row (every control overlaps every other
    // vertically) and the card never scrolls sideways (operator 2026-11-28: no second row).
    const row = document.querySelector(".af-auto-headcard .af-auto__controls");
    const kids = row ? [...row.children].filter(visible).map((c) => c.getBoundingClientRect()) : [];
    const card = document.querySelector(".af-auto-headcard");
    const name = (e) => (e.getAttribute("aria-label") || e.textContent || "").trim();
    const header = card
      ? {
          oneRow: kids.length > 1 && Math.max(...kids.map((k) => k.top)) < Math.min(...kids.map((k) => k.bottom)),
          controls: row ? [...row.children].filter(visible).map((c) => [c.getAttribute("data-action"), c.getAttribute("role") || c.tagName.toLowerCase(), name(c)]) : [],
          restart: [...card.querySelectorAll('[data-fact="failed"] [data-action="notice-restart"]')].filter(visible).map(name),
          chips: [...card.querySelectorAll(".af-auto__chips .af-chip")].filter(visible).map((c) => { const r = c.getBoundingClientRect(); return [r.width, r.height]; }),
          cardScrolls: card.scrollWidth > card.clientWidth,
        }
      : null;
    return { header, scrollWidth: document.documentElement.scrollWidth, clientWidth: document.documentElement.clientWidth,
      offscreen: boxes.filter((b) => b.right > vw + 0.5 || b.left < -0.5), small: boxes.filter((b) => b.sized && !(b.w >= 44 && b.h >= 44)) };
  });
  if (m.scrollWidth > m.clientWidth) failures.push(`${tag}: the page scrolls sideways (${m.scrollWidth} > ${m.clientWidth})`);
  if (expected) {
    // An automation's page: its header is there, with exactly the controls its state renders (by
    // action, role and name), on ONE row; Restart in a stopped one's notice; at least one chip, each
    // with a measured size. Absence fails: nothing to measure is not a pass.
    const h = m.header;
    if (!h) failures.push(`${tag}: no automation header card`);
    else {
      if (JSON.stringify(h.controls) !== JSON.stringify(expected.controls)) failures.push(`${tag}: the header's controls are ${JSON.stringify(h.controls)}, expected ${JSON.stringify(expected.controls)}`);
      if (!h.oneRow) failures.push(`${tag}: the header's ${h.controls.length} controls are not on one row`);
      if (JSON.stringify(h.restart) !== JSON.stringify(expected.restart ? ["Restart"] : [])) failures.push(`${tag}: the notice's Restart is ${JSON.stringify(h.restart)}, expected ${expected.restart ? "Restart" : "none"}`);
      if (!h.chips.length) failures.push(`${tag}: the header shows no chip`);
      for (const [w, hh] of h.chips) if (!(Number.isFinite(w) && Number.isFinite(hh) && w > 0 && hh > 0)) failures.push(`${tag}: a header chip has no measured size (${w}x${hh})`);
      if (h.cardScrolls) failures.push(`${tag}: the header card scrolls sideways`);
    }
  }
  for (const b of m.offscreen) failures.push(`${tag}: "${b.t}" is off screen (${b.left}..${b.right})`);
  for (const b of m.small) failures.push(`${tag}: "${b.t}" is ${b.w}x${b.h}, under 44 px`);
  void errors;
}
if (failures.length) {
  for (const f of failures) console.error(`  FAIL ${f}`);
  process.exit(1);
}
console.log("check_layout: OK");
