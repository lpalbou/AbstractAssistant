/**
 * Automations in the web Assistant: what the Apple Watch assistant does, from the gateway's data
 * (watch/apple Sources/App/Automations, the shared Swift client's `NewAutomation`). The rules that
 * already live in the kit are used from there (`intervalLabel`, `occurrenceViews`, `reviseChanges`);
 * this module holds only what the watch decides on its own side, written once for the web pages.
 */
import { automationGroups, intervalLabel, occurrenceViews, type AutomationGroups, type AutomationSummary, type OccurrenceRow, type RunToolPlan } from "@abstractframework/ui-kit";
import { ChatSendAttempts } from "@abstractframework/panel-chat";

/** A JSON object as the gateway sends and reads it. */
export type JsonObject = Record<string, unknown>;

/** The interface an automation's gateway default runs (the watch's: its Ask uses the same). */
export const AUTOMATION_INTERFACE = "abstractcode.agent.v1";

/** How often an automation can run, shortest first (the watch's `ScheduleLine.presets`). */
export const EVERY_PRESETS = ["30s", "1m", "5m", "15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "24h", "48h", "7d"] as const;

/** How many of its runs an automation's page shows (the watch's: the latest ten). */
export const RUNS_SHOWN = 10;

/** `GET /automations` as the gateway serves it (ADR 0048: `section` and the counts; older gateways serve none). */
export type AutomationsListing = {
  items: AutomationSummary[];
  next_cursor: string | null;
  failed_automations_count?: number;
  paused_automations_count?: number;
  archived_automations_count?: number;
  archived_automations?: number;
};

const count = (n: unknown): number | null => (typeof n === "number" && Number.isFinite(n) && n >= 0 ? Math.floor(n) : null);

/**
 * The list as the watch draws it (ADR 0048, spec A): the gateway's rows in its order (archived
 * ones are read apart, under "Archived · N"), grouped by the kit's `automationGroups` into the main
 * list, "Failed · N" and "Paused · N". Nothing is sorted here.
 */
export function automationListGroups(page: AutomationsListing | null): AutomationGroups & { archivedCount: number } {
  const rows = (page?.items ?? []).filter((s) => s.status !== "archived");
  return { ...automationGroups(rows, page), archivedCount: count(page?.archived_automations_count) ?? count(page?.archived_automations) ?? 0 };
}

/** "Every hour", "Every 12 hours": the kit's interval words, as a choice reads. */
export function everyLabel(every: string): string {
  const words = intervalLabel(every);
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/** "08:00" from a `HH:MM` input, or "" when it is not one. */
export function clockOf(value: string): string {
  const m = /^([01][0-9]|2[0-3]):([0-5][0-9])$/.exec(value.trim());
  return m ? `${m[1]}:${m[2]}` : "";
}

/** When a new automation runs: every `every`, or daily at `at` (the account's time zone). */
export type NewAutomationWhen = { kind: "every"; every: string } | { kind: "daily"; at: string };

/**
 * The default title: the task's whole first line. Stored whole (root ADR 0054: stored text is never
 * cut); a list that needs a shorter form folds it at render (the kit card clamps it to two lines).
 */
export function titleOfTask(task: string): string {
  return (task.trim().split("\n")[0] ?? "").trim();
}

/**
 * The title after the task is edited: an automation named by its task (the title is the task, its
 * first line, or a form older clients cut at 120 characters: the first 120 characters, or 119 and
 * "…") keeps that name in step, whole; a title of its own is left alone (null).
 */
export function titleAfterTask(newTask: string, oldTitle: string | undefined, oldTask: string | undefined): string | null {
  if (oldTitle === undefined || oldTask === undefined) return null;
  const firstLine = titleOfTask(oldTask);
  const legacyCut =
    (oldTitle.length === 120 && oldTask.startsWith(oldTitle)) ||
    (oldTitle.length === 120 && oldTitle.endsWith("…") && firstLine.startsWith(oldTitle.slice(0, 119)));
  const namedByTask = oldTitle === oldTask || oldTitle === firstLine || legacyCut;
  return namedByTask ? titleOfTask(newTask) : null;
}

/**
 * `POST /automations` for a new automation, as the watch writes it (`NewAutomation.body`): the task as
 * the workflow's prompt (the gateway's default for the interface, or a chosen workflow with its
 * inputs), the tools its runs may use (`tools`, `_runtime.allowed_tools` in its inputs) and which
 * run unasked or ask first (the definition's `policy.tool_policy`: the runtime applies the
 * definition's policy to every run and drops a run-input one), `schedule@2` every or daily at,
 * whether each run builds on the earlier ones (and how much of them it reads), and `tool_approval`
 * "ask" only when one tool asks.
 */
export function newAutomationBody(input: {
  requestId: string;
  task: string;
  /** null: the gateway's default workflow for `AUTOMATION_INTERFACE`. */
  workflow: { bundle_ref: string; flow_id: string; input_data: JsonObject } | null;
  when: NewAutomationWhen;
  buildsOnEarlierRuns: boolean;
  /** How much of its earlier runs each run reads, in tokens (null: the gateway's default). */
  growingMaxTokens: number | null;
  tools: RunToolPlan;
}): JsonObject {
  const task = input.task.trim();
  const base: JsonObject = input.workflow ? { ...input.workflow.input_data } : { prompt: task };
  const prior = base._runtime && typeof base._runtime === "object" && !Array.isArray(base._runtime) ? (base._runtime as JsonObject) : {};
  const input_data: JsonObject = { ...base, tools: [...input.tools.tools], _runtime: { ...prior, allowed_tools: [...input.tools.allowed_tools] } };
  const target: JsonObject = input.workflow
    ? { bundle_ref: input.workflow.bundle_ref, flow_id: input.workflow.flow_id, input_data }
    : { flow_id: "@default", interface: AUTOMATION_INTERFACE, input_data };
  const context: JsonObject = { mode: input.buildsOnEarlierRuns ? "growing" : "independent" };
  if (input.buildsOnEarlierRuns && input.growingMaxTokens && input.growingMaxTokens > 0) context.growing = { max_tokens: input.growingMaxTokens };
  const split = input.tools.tool_policy;
  const asks = (split?.require_approval_tools.length ?? 0) > 0;
  const policy: JsonObject = { tool_approval: asks ? "ask" : "auto" };
  if (split) policy.tool_policy = { auto_approve_tools: [...split.auto_approve_tools], require_approval_tools: [...split.require_approval_tools] };
  return {
    request_id: input.requestId,
    title: titleOfTask(task),
    target,
    trigger: {
      source_id: "schedule",
      source_version: 2,
      config: input.when.kind === "every" ? { kind: "every", every: input.when.every } : { kind: "daily", at: input.when.at },
    },
    context,
    policy,
  };
}

/** A whole number of tokens typed in ("50,000" and "50 000" allowed), or null. */
export function tokensOf(text: string): number | null {
  const digits = text.replace(/[\s,.'’]/g, "");
  if (!/^[0-9]+$/.test(digits)) return null;
  const n = Number(digits);
  return Number.isSafeInteger(n) && n > 0 ? n : null;
}

/** Runs read in pages, merged by run (a fresher read of a run replaces it), newest first. */
export function mergeRuns(prev: readonly OccurrenceRow[], page: readonly OccurrenceRow[]): OccurrenceRow[] {
  const byRun = new Map(prev.map((r) => [r.run_id, r] as const));
  for (const r of page) byRun.set(r.run_id, r);
  return [...byRun.values()].sort((a, b) => b.index - a.index);
}

/**
 * The summary to show when a fresher row arrives: the row, keeping the page's live line (served
 * on the detail route only) while the row names the same run in progress and carries none.
 */
export function withKeptLive(prev: AutomationSummary, next: AutomationSummary): AutomationSummary {
  const was = prev.current_occurrence;
  const now = next.current_occurrence;
  if (!now || now.live || !was?.live || !now.run_id || now.run_id !== was.run_id) return next;
  return { ...next, current_occurrence: { ...now, live: was.live } };
}

/** The run of the page that waits for you (the newest), or null. */
export function waitingRun(rows: OccurrenceRow[]): OccurrenceRow | null {
  const waiting = occurrenceViews(rows).filter((v) => v.tone === "waiting");
  return waiting.length ? waiting[waiting.length - 1].row : null;
}

/**
 * "Talk about its latest run": which talk attempts to keep when the automation's unsent list changes
 * (panel-chat `onUnsentChange`): those whose message is still there (a Retry may come). A talk that
 * went, or that the person deleted or put back in the box, is let go (`ChatSendAttempts.retain`).
 */
export function keptTalk(automationId: string, list: readonly { text: string }[], inFlight: ReadonlySet<string> = new Set()): (key: string) => boolean {
  const keep = new Set(list.map((c) => ChatSendAttempts.keyOf(automationId, c.text)));
  // A talk still being sent is kept too (deleting another message must not forget its request id).
  return (key) => keep.has(key) || inFlight.has(key);
}

/**
 * A run's tool request in one row (the approval card on a short pane): how many calls it asks for
 * (shown first, never cut), the first call, and every call for the tooltip.
 */
export function approvalSummary(sentences: readonly string[]): { count: string; first: string; all: string } {
  return { count: sentences.length > 1 ? `${sentences.length} calls` : "", first: sentences[0] ?? "", all: sentences.join("\n") };
}

/** Approve says what it grants: every call of the request ("Approve 3 calls"). */
export function approveLabel(calls: number): string {
  return calls > 1 ? `Approve ${calls} calls` : "Approve";
}
