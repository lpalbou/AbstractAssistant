import React from "react";
import { type AutomationSummary, type CurrentOccurrence, type OccurrenceRow, type OccurrenceWait } from "@abstractframework/ui-kit";
import type { ChatMessage, ChatMessageCardProps } from "./chat_message_card.js";
import { type MessageArtifact } from "./message_artifacts.js";
import { type RunContextReader } from "./run_context.js";
import { type WorkflowInteraction } from "./workflow_interaction.js";
import { type WorkflowChatProps } from "./workflow_chat.js";
import type { GatewayFetch } from "./workspace_browser.js";
/** The id of a run's user message (its task) and of its answer (or its failure card). */
export declare const automationTaskMessageId: (runId: string) => string;
export declare const automationAnswerMessageId: (runId: string) => string;
/** A run's quiet one-line state ("It was stopped before it answered."): the card's hint line. */
export declare const AUTOMATION_NOTE_KIND = "automation_note";
/** A run in progress on a later attempt: "Run #40 · on schedule · attempt 2". */
export declare const RUN_ATTEMPT_WORDS = "attempt {attempt}";
/** The errors toggle's noun in an automation's thread ("28 failed runs hidden"). */
export declare const AUTOMATION_CHAT_ERROR_WORDS: {
    readonly one: "failed run";
    readonly many: "failed runs";
};
/** The files a run was handed, by run (`runInputFiles`): only "ready" ones are shown. */
export type AutomationRunInputs = ReadonlyMap<string, MessageArtifact[]>;
/**
 * The runs as the thread's messages, oldest first (pure: the checks map every case). Per run: the
 * task (`automationRunTask`; a run with no task says what its trigger is, as served) stamped
 * `fired_at`; then, by its state, the answer (stamped `finished_at`), the card's working state (a
 * run in progress: `current` is the summary's `current_occurrence`), the failure card (error level,
 * the answer text when there is one, else the served reason), a quiet hint line (stopped, finished
 * without a written answer), or nothing for the run the thread's question panel asks about (`asked`;
 * another run waiting on the person is the card's working state, "waiting for you"). The messages
 * carry no `runId`: the shared chat's own attachment recovery (by run) never applies to them; this
 * thread reads its runs' files itself.
 */
export declare function automationChatMessages(rows: readonly OccurrenceRow[], opts?: {
    current?: CurrentOccurrence | null;
    inputs?: AutomationRunInputs;
    asked?: string | null;
}): ChatMessage[];
/** The wait the thread asks about: the newest run waiting on the person, its oldest open wait (one
 * question at a time; answering it shows the next), or null. */
export declare function automationAskedWait(rows: readonly OccurrenceRow[]): OccurrenceWait | null;
/** The thread's question / approval for `automationAskedWait`, or null. */
export declare function automationWaitInteraction(rows: readonly OccurrenceRow[], answer: (wait: OccurrenceWait, payload: Record<string, unknown>) => Promise<unknown>): WorkflowInteraction | null;
export type AutomationChatProps = {
    summary: AutomationSummary;
    /** The loaded runs, any order. */
    occurrences: OccurrenceRow[];
    /** The runs are being read for the first time (the empty thread says so). */
    loading?: boolean;
    /** Loads the next older page of runs (the thread's "load earlier" control and the scroll to the top). */
    onLoadEarlier?: () => void;
    loadingEarlier?: boolean;
    /** The host's header inside the chat (the Assistant web's). A host that draws its header as its
     * own card above the thread (Observer's `AutomationHeaderCard`) leaves it out. */
    header?: React.ReactNode;
    /** Credentialed gateway request: the cards' file chips and each run's handed files read through it. */
    fetchGateway?: GatewayFetch;
    /** The chat's own message props from the host (the voice output's `onSpeakToggle` + `getSpeakState`). */
    messageProps?: Omit<ChatMessageCardProps, "message">;
    /** "Talk about its latest run": the composer, only when given (`index` = the newest run that can be talked about). */
    onTalk?: (text: string, index: number) => Promise<unknown>;
    composerTrailingActions?: React.ReactNode;
    /** What a run was given: the task's footer gains Context, opening `RunContextDialog`. */
    readRunContext?: RunContextReader;
    /** Where a run's result went, ONE line under its answer; null when nothing was sent (Observer: `GET runs/{id}/after`). */
    renderSent?: (row: OccurrenceRow) => React.ReactNode;
    /** Answers a run's question / approval (`ask_user` → `{response}`, `tool_approval` → `{approved}`, `event` → `{payload}`). */
    onAnswerWait?: (runId: string, waitKey: string, payload: Record<string, unknown>) => Promise<unknown>;
    /** The cursor of the last unseen result the person has seen (on screen, the window focused). */
    onSeen?: (cursor: string) => Promise<void>;
    nowMs?: number;
    /** The host's notes under the thread (an error, "a run is waiting"). */
    footer?: React.ReactNode;
    /**
     * The host's own actions on one run (e.g. Discuss this run, its files, its ledger), drawn in the
     * run's task footer after Context. Small buttons; null for none.
     */
    renderRunActions?: (row: OccurrenceRow) => React.ReactNode;
    /** The composer's starting height in lines (`AutomationView` asks for 1 on a short pane). */
    composerRows?: number;
    /** The "Not sent" talk messages the host kept (`WorkflowChat` `initialUnsent`; under the automation's id). */
    initialUnsent?: WorkflowChatProps["initialUnsent"];
    /** Told the talk messages that could not be sent, per automation (`WorkflowChat` `onUnsentChange`). */
    onUnsentChange?: WorkflowChatProps["onUnsentChange"];
    /** Earlier failed runs shown or hidden (default hidden; the newest run always shows; unseen failed runs are hidden and counted as new). */
    showErrors?: boolean;
    onShowErrorsChange?: (show: boolean) => void;
    className?: string;
};
/** One automation's runs as the shared chat thread. */
export declare function AutomationChat(props: AutomationChatProps): React.ReactElement;
export default AutomationChat;
//# sourceMappingURL=automation_chat.d.ts.map