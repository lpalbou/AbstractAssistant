// Automations wave (spec v3, 2026-11-27), Assistant web: the Edit page is the kit's form with this
// app's Active switch above it; the list folds Failed and Paused with the kit's fold (Failed open
// by default, the choice remembered); the run in progress carries the kit's live line.
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it } from "vitest";
import { automationGroupOpenKey, normalizeToolCatalog, writeAutomationGroupOpen, type AutomationDefinition, type AutomationSummary } from "@abstractframework/ui-kit";

import { AutomationEditView, editErrorText, saveAutomationEdit, type EditBase } from "./AutomationEdit";
import { AutomationList } from "./AutomationList";
import { AutomationPage } from "./AutomationPage";
import type { Automations } from "./useAutomations";
import { withKeptLive, type AutomationsListing } from "../lib/automations";

function summary(id: string, status: string, section: string, extra: Record<string, unknown> = {}): AutomationSummary {
  return {
    automation_id: id, title: `Title ${id}`, status, section, last_activity_at: "2026-11-02T08:00:00Z", updated_at: "2026-11-02T08:00:00Z",
    trigger: { binding_id: `b-${id}`, source_id: "schedule", source_version: 2, config: { kind: "every", every: "24h" } },
    trigger_text: "Every 24 hours", schedule_rule_text: "Every 24 hours", schedule_text: "Every 24 hours", context_mode: "independent", occurrence_count: 3, current_occurrence: null,
    attention: { pending_waits: 0, unread: false, unseen_count: 0, cursor: "att1:0", items: [], waits: [] },
    legacy: false, revision: 2, capabilities: ["revise", "pause", "resume", "run_now", "archive", "discuss"], session_kind: "automation", ...extra,
  } as unknown as AutomationSummary;
}

const definition = {
  revision: 2, title: "Title a1", trigger: summary("a1", "active", "active").trigger, context: { mode: "independent" },
  target: { workflow_id: "@default", bundle_ref: "", flow_id: "@default", input_data: { prompt: "Check the news" } },
  policy: { tool_approval: "auto" }, notify: { channels: [] },
} as unknown as AutomationDefinition;

const catalog = normalizeToolCatalog({ items: [{ name: "web_search", toolset: "web", enabled: true, approval_default: "ask", risk_rank: 1 }] });
const noop = async () => { throw new Error("not called"); };
const models = { fetchProviders: async () => [], fetchModels: async () => [], fetchModelCapabilities: async () => ({}), fetchGatewayDefault: async () => null, reasoningLadder: [] };

function edit(s: AutomationSummary): string {
  const automations = { api: { previewSchedule: noop, reviseAutomation: noop, sendAutomationCommand: noop }, refresh: async () => undefined } as unknown as Pick<Automations, "api" | "refresh">;
  return renderToStaticMarkup(
    <AutomationEditView automations={automations} onDone={() => undefined} modelPickerOptions={models}
      workflowPickerOptions={{ interfaceId: "abstractcode.agent.v1", request: noop }}
      sources={{ summary: s, definition, toolCatalog: catalog, reasoningLadder: [], emailStatus: null }} />,
  );
}

describe("the Edit page is the kit's form, inline, with this app's Active switch above it", () => {
  it("every section of the shared form, in its order, and no private field", () => {
    const html = edit(summary("a1", "active", "active"));
    const sections = [...html.matchAll(/data-section="([a-z]+)"/g)].map((m) => m[1]);
    expect(sections).toEqual(["what", "model", "schedule", "memory", "tools", "results"]);
    expect(html).toContain('data-presentation="inline"');
    expect(html).toContain("Check the news");
    expect(html).not.toContain("aa-fieldset");
    // The Active switch comes before the form, on for an active automation.
    expect(html.indexOf('data-action="active"')).toBeLessThan(html.indexOf("af-auto__revise"));
    expect(html).toMatch(/data-action="active"[^>]*aria-checked="true"|aria-checked="true"[^>]*data-action="active"/);
  });

  it("a failed automation that can be resumed: the switch is off and can be turned on", () => {
    const html = edit(summary("a1", "failed", "failed"));
    const sw = /<[^>]*data-action="active"[^>]*>/.exec(html)?.[0] ?? "";
    expect(sw).toContain('aria-checked="false"');
    expect(sw).not.toMatch(/aria-disabled="true"|disabled=""/);
  });
});

describe("the list folds Failed and Paused with the kit's fold", () => {
  const store = new Map<string, string>();
  afterEach(() => {
    store.clear();
    delete (globalThis as { localStorage?: unknown }).localStorage;
  });
  const list = () => {
    const page: AutomationsListing = { items: [summary("a", "active", "active"), summary("f", "failed", "failed"), summary("p", "paused", "paused")],
      next_cursor: null, failed_automations_count: 1, paused_automations_count: 1 };
    const automations = { state: { page, error: "", loading: false, archived: null, archivedError: "" }, command: noop, loadArchived: noop, refresh: noop } as unknown as Automations;
    return renderToStaticMarkup(<AutomationList automations={automations} heading={null} activeId="" onOpen={() => undefined} onNew={() => undefined} onSettings={() => undefined} />);
  };

  it("Failed · 1 between the main list and Paused, open by default; Paused folded", () => {
    (globalThis as { localStorage?: unknown }).localStorage = { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => void store.set(k, v) };
    const html = list();
    expect(html).toContain("Failed · 1");
    expect(html.indexOf("Title a")).toBeLessThan(html.indexOf("Failed · 1"));
    expect(html.indexOf("Failed · 1")).toBeLessThan(html.indexOf("Paused · 1"));
    expect(html).toMatch(/data-section="failed" data-open="true"/);
    expect(html).toContain("Title f");
    expect(html).toMatch(/data-section="paused" data-open="false"/);
    expect(html).not.toContain("Title p");
  });

  it("the person's choice is read back through the kit's storage helper (app key assistant-web)", () => {
    (globalThis as { localStorage?: unknown }).localStorage = { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => void store.set(k, v) };
    writeAutomationGroupOpen("assistant-web", "failed", false);
    writeAutomationGroupOpen("assistant-web", "paused", true);
    expect(store.has(automationGroupOpenKey("assistant-web", "failed"))).toBe(true);
    const html = list();
    expect(html).toMatch(/data-section="failed" data-open="false"/);
    expect(html).not.toContain("Title f");
    expect(html).toContain("Title p");
  });
});

describe("an automation's page: the kit's header card, then the shared chat of its runs", () => {
  const host = { capabilities: { audioPlayback: { available: false }, microphone: { available: false } }, gatewayUrl: (p: string) => p, auth: { headers: () => ({}), credentials: "include" } };
  const page = (s: AutomationSummary) => {
    const automations = { api: { listTriggerSources: async () => ({ items: [] }), previewSchedule: noop }, replace: () => undefined, catalog: async () => [], approveTrusted: async () => false,
      trustScope: "me", models } as unknown as Automations;
    return renderToStaticMarkup(<AutomationPage client={{ fetchGateway: noop } as never} host={host as never} voicePrefs={{}} automations={automations} summary={s}
      onEdit={() => undefined} onOpenConversation={() => undefined} showErrors={false} onShowErrorsChange={() => undefined}
      onSendLost={() => undefined} lostSends={[]} onDismissLostSend={() => undefined} onSendWent={() => undefined}
      initialUnsent={[]} onUnsentChange={() => undefined} />);
  };

  it("panel-chat's AutomationView: the header card on top, the thread second, nothing between", () => {
    const html = page(summary("a", "active", "active"));
    const root = /<div class="aa-automation-page"[^>]*>(.*)<\/div>$/s.exec(html)?.[1] ?? "";
    expect(root).toMatch(/^<div class="pc-automation-view"[^>]*data-header="full"/);
    const top = root.indexOf("pc-automation-view__top"), card = root.indexOf("af-auto-headcard"), chat = root.indexOf("aa-automation-chat");
    expect(top).toBeGreaterThan(0);
    expect(card).toBeGreaterThan(top);
    expect(chat).toBeGreaterThan(card);
    // The view's top holds only the header card (no notes when nothing needs the person).
    expect(root.slice(top, chat)).not.toContain("aa-chat__notes");
  });

  it("paused: the gateway's reason, in the kit's header", () => {
    expect(page(summary("p", "paused", "paused", { paused_reason: "Its flow is no longer installed." }))).toContain("Its flow is no longer installed.");
  });

  const failedRow = (extra: Record<string, unknown> = {}) => summary("f", "failed", "failed", { capabilities: ["revise", "resume", "archive", "discuss"], ...extra });

  it("failed and resumable: the explanation, then the served reason once, the Active switch off and enabled, Edit enabled", () => {
    const reason = "It stopped on 7 Nov while starting run #38.";
    const html = page(failedRow({ failed_reason: reason }));
    expect(html.split(reason).length - 1).toBe(1);
    expect(html).toContain(`<span>This automation hit a problem and has not restarted by itself. You can restart it now.</span><span data-fact="failed_reason">${reason}</span>`);
    const sw = /<[^>]*data-action="active"[^>]*>/.exec(html)?.[0] ?? "";
    expect(sw).toContain('aria-checked="false"');
    expect(sw).not.toMatch(/aria-disabled="true"|disabled=""/);
    expect(/<button[^>]*data-action="edit"[^>]*>/.exec(html)?.[0] ?? "").not.toMatch(/disabled=""/);
  });
});

describe("saving an edit (W1)", () => {
  const refused = (status: number, code: string, message: string) => ({ status, code, message });
  const base: EditBase = { summary: summary("a1", "failed", "failed"), definition };
  const fresh = { summary: { ...summary("a1", "failed", "failed"), revision: 3 }, definition: { ...definition, revision: 3 } };
  const fakeApi = (failCommand: unknown = null, failRevise: unknown = null) => {
    const calls: unknown[][] = [];
    return {
      calls,
      api: {
        reviseAutomation: async (...a: unknown[]) => { calls.push(["revise", ...a]); if (failRevise) throw failRevise; return {}; },
        getAutomation: async (...a: unknown[]) => { calls.push(["get", ...a]); return fresh; },
        sendAutomationCommand: async (...a: unknown[]) => { calls.push(["command", ...a]); if (failCommand) throw failCommand; return {}; },
      } as never,
    };
  };

  it("only revision_conflict reads 'Changed elsewhere'; another refusal keeps the gateway's own message", () => {
    expect(editErrorText(refused(409, "revision_conflict", "stale"))).toBe("Changed elsewhere meanwhile. Open it again.");
    const other = editErrorText(refused(409, "invalid_state", "Nothing is left to run: the schedule is exhausted."));
    expect(other).not.toContain("Changed elsewhere");
    expect(other).toContain("Nothing is left to run: the schedule is exhausted.");
  });

  it("the edit, then the automation read again, then the switch; all with the revision it was read at", async () => {
    const f = fakeApi();
    const r = await saveAutomationEdit(f.api, base, { title: "New" }, "automation.resume");
    expect(f.calls.map((c) => c[0])).toEqual(["revise", "get", "command"]);
    expect(f.calls[0][2]).toMatchObject({ changes: { title: "New" }, expected_revision: 2 });
    expect(r).toEqual({ base: fresh, error: null });
  });

  it("an edit saved but the switch refused: the gateway's words, and the re-read base for the retry (the switch alone)", async () => {
    const f = fakeApi(refused(409, "invalid_state", "Nothing is left to run."));
    const r = await saveAutomationEdit(f.api, base, { title: "New" }, "automation.resume");
    expect(r.error).toContain("Nothing is left to run.");
    expect(r.error).not.toContain("Changed elsewhere");
    expect(r.base.definition?.revision).toBe(3);
    const retry = fakeApi();
    await saveAutomationEdit(retry.api, r.base, null, "automation.resume");
    expect(retry.calls.map((c) => c[0])).toEqual(["command"]);
  });

  it("a revision conflict on the edit: nothing else is sent, the base is unchanged", async () => {
    const f = fakeApi(null, refused(409, "revision_conflict", "stale"));
    const r = await saveAutomationEdit(f.api, base, { title: "New" }, "automation.resume");
    expect(f.calls.map((c) => c[0])).toEqual(["revise"]);
    expect(r).toEqual({ base, error: "Changed elsewhere meanwhile. Open it again." });
  });
});

describe("the list's row does not erase the page's live line (W2)", () => {
  const live = { started_at: "2026-11-27T08:00:00Z", state: "thinking" as const, tool: null, attempt: 1, steps_done: 2 };
  const withRun = (runId: string | null, l?: typeof live) =>
    summary("r", "active", "active", { current_occurrence: { index: 4, run_id: runId, attempt: 1, status: "running", ...(l ? { live: l } : {}) } });

  it("keeps the live line while the row names the same run; drops it for another run or none", () => {
    expect(withKeptLive(withRun("r4", live), withRun("r4")).current_occurrence?.live).toEqual(live);
    expect(withKeptLive(withRun("r4", live), withRun("r5")).current_occurrence?.live).toBeUndefined();
    expect(withKeptLive(withRun("r4", live), summary("r", "active", "active")).current_occurrence).toBeNull();
    const newer = { ...live, steps_done: 3 };
    expect(withKeptLive(withRun("r4", live), withRun("r4", newer)).current_occurrence?.live).toEqual(newer);
    expect(withKeptLive(withRun(null, live), withRun(null)).current_occurrence?.live).toBeUndefined();
  });
});
