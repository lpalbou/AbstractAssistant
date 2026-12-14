/**
 * "Context" of one automation run: what the run was given, opened from the automation panel's
 * Context button (`AutomationPanel.onOpenContext`; `AutomationPanelWithMarkdown.readRunContext`
 * wires it) in the kit's modal (a phone gets the full-screen sheet). Any host of the panel opens
 * the same view (spec H: moved here from AbstractObserver).
 *
 * Where each fact lives (AbstractRuntime `automations/controller.py` prepares an occurrence's inputs
 * at admission; AbstractGateway serves them):
 * - the run is the occurrence's own `run_id` (the controller's child run);
 * - `GET runs/{id}/input_data` → `input_data`: the flow's entry pins of that run — `context.messages`
 *   (the earlier runs carried in, each stamped `metadata.kind === "session_turn"` with its own
 *   `run_id` and `ts`; the oldest kept one carries `metadata.replay_truncated` + `history_window`
 *   when the history window left older turns out), `context.task`, `system`, `provider`, `model`,
 *   `tools`;
 * - `GET runs/{id}` → `session_history`: the window's receipt (`replayed_messages`,
 *   `replayed_tokens`, `max_tokens`, …), absent for a run that starts fresh;
 * - this run's trigger message as the agent received it: the occurrence's `user_turn`.
 *
 * Every fact is READ from typed fields, never parsed out of a message's text: a carried message is
 * labelled by its run only when its metadata names the run and the host knows that run's number.
 * The earlier messages are the shared chat card; the raw inputs the chat's `JsonViewer`.
 */
import React from "react";
import { type ChatMessage } from "./chat_message_card.js";
/** One earlier message carried in: who said it (the task the run received, or its answer). */
export type CarriedMessage = {
    who: "task" | "answer";
    first_line: string;
    text: string;
    run_id: string | null;
    /** The message's own time (`metadata.ts`), when it carries one. */
    ts: string | null;
    /** The history window left older messages out before this one (`metadata.history_window`). */
    left_out: {
        messages: number;
        tokens: number;
        budget: number;
    } | null;
};
export type RunContextSummary = {
    kind: "builds_on";
    messages: number;
    tokens: number;
    budget: number;
} | {
    kind: "builds_on_no_numbers";
} | {
    kind: "starts_fresh";
};
export type RunContextData = {
    summary: RunContextSummary;
    /** The receipt counts a different number of carried messages than the inputs list: said, never hidden. */
    count_differs: {
        counted: number;
        listed: number;
    } | null;
    /** Instructions beyond the task, when the inputs carry them. */
    instructions: Array<{
        kind: "system" | "context_task";
        text: string;
    }>;
    /** Oldest first. */
    earlier: CarriedMessage[];
    /** This run's message as the agent received it (the occurrence's `user_turn`); "" when it has none. */
    trigger: string;
    /** The model (`provider / model`) and the tools it was allowed, each only when the inputs carry it. */
    details: {
        model: string | null;
        tools: string[] | null;
    };
    /** The `input_data` response, for the folded "Raw inputs". */
    raw: unknown;
};
/**
 * The view's data from the two answers: `input` (`GET runs/{id}/input_data`), `run` (`GET runs/{id}`)
 * and the occurrence's `user_turn`.
 */
export declare function runContextView(input: unknown, run: unknown, user_turn: string): RunContextData;
export declare function runContextSummarySentence(s: RunContextSummary): string;
export type RunContextState = {
    status: "loading";
} | {
    status: "failed";
    reason: string;
} | {
    status: "ready";
    data: RunContextData;
};
/** An earlier message as the shared chat card: who said it, and its run when the host knows its number. */
export declare function carriedMessage(m: CarriedMessage, i: number, runIndex?: (runId: string) => number | undefined): ChatMessage;
/** The dialog's body in one state (pure; the checks render each). */
/** The run's id line in the Context dialog: selectable text, to copy (the old Occurrences fold showed it). */
export declare const RUN_CONTEXT_ID_LABEL = "Run id";
export declare function RunContextBody(props: {
    state: RunContextState;
    runIndex?: (runId: string) => number | undefined;
    runId?: string;
}): React.ReactElement;
/** The run whose context is open: the occurrence's own run id, its index and its `user_turn`. */
export type RunContextTarget = {
    run_id: string;
    index: number;
    user_turn: string;
};
export type RunContextReader = {
    input_data(run_id: string): Promise<unknown>;
    run(run_id: string): Promise<unknown>;
};
/** The Context dialog: reads both routes when it opens (never during a render). */
export declare function RunContextDialog(props: {
    target: RunContextTarget | null;
    read: RunContextReader;
    onClose(): void;
    /** The number (#N) of a run of this automation, when the host knows it: carried messages are labelled by it. */
    runIndex?: (runId: string) => number | undefined;
}): React.ReactElement | null;
//# sourceMappingURL=run_context.d.ts.map