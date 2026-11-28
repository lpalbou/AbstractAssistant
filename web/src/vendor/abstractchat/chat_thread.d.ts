import React from "react";
import { type ChatMessage, type ChatMessageCardProps } from "./chat_message_card.js";
export type ChatThreadProps = {
    messages: ChatMessage[];
    className?: string;
    empty?: React.ReactNode;
    autoScroll?: boolean;
    autoScrollThresholdPx?: number;
    /** Optional content after messages, kept inside the same scroll surface. */
    after?: React.ReactNode;
    /** A stable identity for `after`, so newly presented content can follow
     * normal auto-scroll intent without treating arbitrary React nodes as data. */
    afterKey?: string | number | null;
    messageProps?: Omit<ChatMessageCardProps, "message">;
    /**
     * Opens the thread with the message `messageId` at the TOP of the scroll surface instead of
     * sticking to the bottom (an automation opened on its newest run, or on what needs the person).
     * Decided ONCE per `key` (e.g. the automation's id): the first render that carries the message
     * places it; nothing scrolls the thread after that (new messages, content growth, a later
     * change of `messageId`) until the person scrolls to the bottom themselves, which brings back
     * the usual following. A message that never arrives leaves the thread where it is. Absent = the
     * thread sticks to the bottom, exactly as before (the markup is the same either way).
     */
    openAt?: {
        key: string;
        messageId: string;
    } | null;
    /**
     * Earlier messages exist that the host has not loaded (an automation's older runs): a "load
     * earlier" control at the top of the thread, and the person's own scroll to the top asks for
     * them too (`onLoad`, never while `loading`). Once they are in (the first message changed), the
     * thread keeps the person's place: what they were reading stays where it was. Absent = no
     * control (the markup is the same as before).
     */
    earlier?: {
        label: string;
        loading?: boolean;
        loadingLabel?: string;
        onLoad: () => void;
    } | null;
};
/** The jump buttons' words (panel-chat's own chat strings; operator 2026-11-28). */
export declare const CHAT_JUMP_WORDS: {
    readonly start: "Go to the beginning";
    readonly end: "Go to the latest";
};
/** How long the jump buttons stay after the person stops scrolling. */
export declare const CHAT_JUMP_HIDE_MS = 1400;
type JumpRect = {
    top: number;
    bottom: number;
    left: number;
    right: number;
};
/**
 * How far to lift the jump buttons (px) so they never cover a message's own actions (copy,
 * speaker, the footer's buttons): above every action box they would overlap, lowest first, as long
 * as they stay below `limitTop` (the scroll surface's top); 0 when nothing is under them. Pure.
 */
export declare function chatJumpLift(stack: JumpRect, actions: readonly JumpRect[], limitTop: number, gap?: number): number;
export declare function ChatThread(props: ChatThreadProps): React.ReactElement;
export default ChatThread;
//# sourceMappingURL=chat_thread.d.ts.map