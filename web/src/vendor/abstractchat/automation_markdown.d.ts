import React from "react";
import { type AfGatewayFetch, type AutomationPanelProps, type AutomationTurn } from "@abstractframework/ui-kit";
import { type ChatMessage, type ChatMessageCardProps } from "./chat_message_card.js";
import { type MessageArtifact } from "./message_artifacts.js";
import { type RunContextReader } from "./run_context.js";
import { type GatewayFetch } from "./workspace_browser.js";
/** The chat's renderer for automation text (prompts, bodies). */
export declare function renderAutomationText(text: string): React.ReactElement;
/** Speaker shown on each turn's card: the trigger sent the message; the automation answered. */
export declare const AUTOMATION_TURN_TITLES: Record<AutomationTurn["kind"], string>;
/** One occurrence turn as the shared chat card. A turn with card chrome (`turn.chrome === "card"`)
 * also carries its time, files and working state into the card (`AutomationTurnCard`). */
export declare function renderAutomationTurn(turn: AutomationTurn, messageProps?: Omit<ChatMessageCardProps, "message">): React.ReactElement;
export declare function runInputFiles(fetchGateway: AfGatewayFetch, runId: string): Promise<MessageArtifact[]>;
type InputFiles = {
    status: "none" | "loading" | "ready" | "failed";
    files: MessageArtifact[];
    error: string;
};
/** The chat message a card-chrome turn is (pure: the checks map every case). `inputs` = the run's handed files. */
export declare function automationTurnMessage(turn: AutomationTurn, inputs: InputFiles): ChatMessage;
/** A card-chrome turn: the shared card with its stamp, files, and (a run in progress) its working state + live line. */
export declare function AutomationTurnCard(props: {
    turn: AutomationTurn;
    messageProps?: Omit<ChatMessageCardProps, "message">;
}): React.ReactElement;
/** Spread into `AutomationPanel`: `<AutomationPanel {...automationRenderers} … />`. */
export declare const automationRenderers: {
    renderText: (text: string) => React.ReactElement;
    renderTurn: (turn: AutomationTurn) => React.ReactElement;
};
export type AutomationPanelWithMarkdownProps = Omit<AutomationPanelProps, "renderText" | "renderTurn" | "turnChrome"> & {
    /**
     * The host's credentialed gateway request. When given (and `onOpenResource`
     * is not), the ledger JSON and artifact links open through it
     * (`openGatewayResource`), and the cards' file chips read the files through
     * it (`ArtifactFetchContext`); without it the chips show names only.
     */
    fetchGateway?: GatewayFetch;
    /**
     * Shared chat affordances on every turn's card — the host's voice output
     * (`onSpeakToggle` + `getSpeakState`: the speaker on each answer), the same
     * props the host passes to its chat.
     */
    messageProps?: Omit<ChatMessageCardProps, "message">;
    /** Drawn under a run's answer card, in the run's frame (Observer: "After the run"). */
    answerFooter?: (turn: AutomationTurn) => React.ReactNode;
    /**
     * What a run was given (`GET runs/{id}/input_data` and `GET runs/{id}`): each run line gains the
     * Context button, opening `RunContextDialog` (the panel's `onOpenContext` wins when both are given).
     */
    readRunContext?: RunContextReader;
};
/**
 * `AutomationPanel` with the shared chat rendering wired, in card chrome (`turnChrome="card"`): every
 * turn is the shared chat card with its stamp, the host's voice props, copy, files and working state.
 * Hosts mount THIS, not the bare panel.
 */
export declare function AutomationPanelWithMarkdown(props: AutomationPanelWithMarkdownProps): React.ReactElement;
export {};
//# sourceMappingURL=automation_markdown.d.ts.map