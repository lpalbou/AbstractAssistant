import { describe, expect, it } from "vitest";
import type { AutomationSummary, OccurrenceRow, RunToolPlan } from "@abstractframework/ui-kit";

import {
  AUTOMATION_INTERFACE,
  RUNS_SHOWN,
  approvalSummary,
  approveLabel,
  automationListGroups,
  everyLabel,
  newAutomationBody,
  mergeRuns,
  titleAfterTask,
  titleOfTask,
  tokensOf,
  waitingRun,
  type AutomationsListing,
} from "./automations";

const row = (id: string, status: string, section?: string): AutomationSummary =>
  ({ automation_id: id, title: id, status, ...(section ? { section } : {}) }) as unknown as AutomationSummary;

const run = (index: number, status: string, extra: Partial<OccurrenceRow> = {}): OccurrenceRow => ({
  run_id: `r${index}`, index, attempts: 1, fired_at: `2026-11-0${Math.min(index, 9)}T08:00:00Z`, status,
  trigger: { source_id: "schedule", summary: "" }, user_turn: `Check ${index}`, answer: status === "completed" ? `Answer ${index}` : "",
  notify: null, artifacts: [], waits: [], ledger_url: "", ...extra,
});

const tools: RunToolPlan = { tools: ["web_search", "write_file"], allowed_tools: ["web_search", "write_file"], tool_policy: { auto_approve_tools: ["web_search"], require_approval_tools: [] } };

describe("the list (ADR 0048, spec A): the kit's groups", () => {
  it("draws the served order; Failed (status or section) and Paused folded with the gateway's counts; archived apart", () => {
    const page: AutomationsListing = { items: [row("b", "active", "active"), row("f", "failed", "failed"), row("a", "completed", "active"),
      row("p", "paused", "paused"), row("x", "archived", "archived")], next_cursor: null,
      failed_automations_count: 3, paused_automations_count: 4, archived_automations_count: 2, archived_automations: 2 };
    const g = automationListGroups(page);
    expect(g.active.rows.map((r) => r.automation_id)).toEqual(["b", "a"]);
    expect(g.failed.rows.map((r) => r.automation_id)).toEqual(["f"]);
    expect(g.paused.rows.map((r) => r.automation_id)).toEqual(["p"]);
    expect([g.failed.count, g.paused.count, g.archivedCount]).toEqual([3, 4, 2]);
  });

  it("a failed automation an older gateway serves without a section is in Failed; no section = no Paused", () => {
    const g = automationListGroups({ items: [row("p", "paused"), row("f", "failed"), row("a", "active")], next_cursor: null, archived_automations: 3 });
    expect(g.active.rows.map((r) => r.automation_id)).toEqual(["p", "a"]);
    expect([g.failed.rows.map((r) => r.automation_id), g.failed.count]).toEqual([["f"], 1]);
    expect([g.paused.rows.length, g.paused.count, g.archivedCount]).toEqual([0, 0, 3]);
  });

  it("an active automation whose last run failed stays in the main list", () => {
    const g = automationListGroups({ items: [{ ...row("a", "active", "active"), last_occurrence: { status: "failed" } } as unknown as AutomationSummary], next_cursor: null });
    expect([g.active.rows.length, g.failed.count]).toEqual([1, 0]);
  });
});

describe("a new automation, as the watch writes it", () => {
  it("the gateway's default workflow, every 12 hours, its tools and no memory", () => {
    const body = newAutomationBody({ requestId: "q1", task: "  Check the news\nand summarize  ", workflow: null, when: { kind: "every", every: "12h" },
      buildsOnEarlierRuns: false, growingMaxTokens: 30_000, tools });
    expect(body).toEqual({
      request_id: "q1",
      title: "Check the news",
      target: { flow_id: "@default", interface: AUTOMATION_INTERFACE, input_data: { prompt: "Check the news\nand summarize", tools: ["web_search", "write_file"],
        _runtime: { allowed_tools: ["web_search", "write_file"] } } },
      trigger: { source_id: "schedule", source_version: 2, config: { kind: "every", every: "12h" } },
      context: { mode: "independent" },
      policy: { tool_approval: "auto", tool_policy: { auto_approve_tools: ["web_search"], require_approval_tools: [] } },
    });
  });

  it("a chosen workflow keeps its inputs; daily at a time; memory with its budget; ask when a tool asks", () => {
    const body = newAutomationBody({ requestId: "q2", task: "Digest", workflow: { bundle_ref: "digest@1.0.0", flow_id: "main", input_data: { prompt: "Digest", lang: "fr", _runtime: { keep: true } } },
      when: { kind: "daily", at: "08:00" }, buildsOnEarlierRuns: true, growingMaxTokens: 40_000,
      tools: { ...tools, tool_policy: { auto_approve_tools: [], require_approval_tools: ["write_file"] } } });
    expect(body.target).toEqual({ bundle_ref: "digest@1.0.0", flow_id: "main", input_data: { prompt: "Digest", lang: "fr", tools: ["web_search", "write_file"],
      _runtime: { keep: true, allowed_tools: ["web_search", "write_file"] } } });
    expect(body.trigger).toEqual({ source_id: "schedule", source_version: 2, config: { kind: "daily", at: "08:00" } });
    expect(body.context).toEqual({ mode: "growing", growing: { max_tokens: 40_000 } });
    // The split rides the definition's policy (the runtime drops a run-input one).
    expect(body.policy).toEqual({ tool_approval: "ask", tool_policy: { auto_approve_tools: [], require_approval_tools: ["write_file"] } });
  });

  it("titles: the task's whole first line, stored uncut (ADR 0054); a title named by its task follows it whole", () => {
    const long = "x".repeat(300);
    expect(titleOfTask(long)).toBe(long);
    expect(titleOfTask(`  ${long}\nsecond line`)).toBe(long);
    // A new automation from a 300-character task stores the 300-character title.
    const body = newAutomationBody({ requestId: "q3", task: long, workflow: null, when: { kind: "every", every: "1h" },
      buildsOnEarlierRuns: false, growingMaxTokens: null, tools });
    expect(body.title).toBe(long);
    expect(String(body.title).length).toBe(300);
    expect(titleAfterTask("New task", "Old task", "Old task")).toBe("New task");
    expect(titleAfterTask("New task", "My own name", "Old task")).toBeNull();
    expect(titleAfterTask("y".repeat(300), long, long)).toBe("y".repeat(300));
    expect(titleAfterTask("New task\nmore", "Old task", "Old task\nmore")).toBe("New task");
    // Titles older clients cut at 120 still follow the task, now whole.
    expect(titleAfterTask("y".repeat(300), "x".repeat(120), "x".repeat(130))).toBe("y".repeat(300));
    expect(titleAfterTask("y".repeat(300), `${"x".repeat(119)}…`, "x".repeat(130))).toBe("y".repeat(300));
    expect(titleAfterTask("y".repeat(300), `${"z".repeat(119)}…`, "x".repeat(130))).toBeNull();
  });
});

describe("choices and typed numbers", () => {
  it("the watch's intervals, in the kit's words", () => {
    expect(everyLabel("1h")).toBe("Every hour");
    expect(everyLabel("12h")).toBe("Every 12 hours");
  });

  it("tokens: whole numbers, separators allowed", () => {
    expect(tokensOf("50,000")).toBe(50_000);
    expect(tokensOf("50 000")).toBe(50_000);
    expect(tokensOf("lots")).toBeNull();
    expect(tokensOf("0")).toBeNull();
  });
});

describe("its runs, read in pages", () => {
  it("merged by run, a fresher read replaces a run, newest first; the run waiting for you", () => {
    const rows = mergeRuns([run(2, "running"), run(1, "completed")], [run(3, "waiting", { waits: [{ run_id: "r3", wait_key: "k", kind: "ask_user", reason: "user" }] }), run(2, "completed")]);
    expect(rows.map((r) => [r.index, r.status])).toEqual([[3, "waiting"], [2, "completed"], [1, "completed"]]);
    expect(waitingRun(rows)?.run_id).toBe("r3");
    expect(RUNS_SHOWN).toBe(10);
  });
});

describe("a run's tool request in one row (the approval card on a short pane)", () => {
  it("says how many calls first (never cut), then the first call; the tooltip lists every call", () => {
    expect(approvalSummary(["Fetch the page example.org"])).toEqual({ count: "", first: "Fetch the page example.org", all: "Fetch the page example.org" });
    const three = approvalSummary(["Fetch the page example.org/a/very/long/path", "Write report.md", "Search the web"]);
    expect(three.count).toBe("3 calls");
    expect(three.first).toBe("Fetch the page example.org/a/very/long/path");
    expect(three.all.split("\n")).toHaveLength(3);
  });
  it("Approve says what it grants", () => {
    expect(approveLabel(1)).toBe("Approve");
    expect(approveLabel(3)).toBe("Approve 3 calls");
  });
});
