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
    /**
     * Earlier errors are shown (`true`) or hidden (`false`, the default): see `chatHiddenErrors` for
     * what is hidden and what never is. Controlled when given; the thread's own state otherwise.
     * The thread stores nothing: a host that remembers the choice keeps it and passes it back.
     */
    showErrors?: boolean;
    /** Asked with the new choice when the person presses the toggle (controlled or not). */
    onShowErrorsChange?: (show: boolean) => void;
    /** The toggle's words (`CHAT_ERROR_WORDS`), e.g. the host's noun `{ one: "failed run", many: "failed runs" }`. */
    errorWords?: Partial<ChatErrorWords>;
    /**
     * Message ids never hidden, with their turn: what needs the person (an unread result) or what a
     * link points at. `openAt.messageId` is always kept.
     */
    keepVisible?: readonly string[];
    /**
     * Message ids the person has not seen yet (an automation's unseen results). Hidden like the
     * others when they are errors; the toggle then says how many of the hidden are new ("28 failed
     * runs hidden, 12 new"). A hidden message is not drawn, so nothing in it can count as seen.
     */
    unreadIds?: readonly string[];
    /**
     * The "New" marker of the hidden unread messages: drawn inside the errors line while it counts
     * some, with exactly the ids it counts (e.g. a `VisibleContentMarker` that acknowledges them once
     * the line has been on screen). The line IS their marker: they are not drawn.
     */
    renderUnreadMarker?: (ids: readonly string[]) => React.ReactNode;
};
/** The errors toggle's words (panel-chat's own chat strings; a host passes its own noun). */
export declare const CHAT_ERROR_WORDS: {
    readonly one: "error";
    readonly many: "errors";
    readonly hidden: "{count} {noun} hidden";
    readonly hiddenNew: "{count} {noun} hidden, {new} new";
    readonly shown: "{count} {noun} shown";
    readonly show: "Show";
    readonly hide: "Hide";
};
export type ChatErrorWords = {
    [K in keyof typeof CHAT_ERROR_WORDS]: string;
};
/** The toggle's sentence: "28 failed runs hidden", "28 failed runs hidden, 12 new", "28 failed runs shown". */
export declare function chatErrorsLabel(count: number, shown: boolean, words?: Partial<ChatErrorWords>, unread?: number): string;
/**
 * THE rule of hidden errors (operator 2026-12-13: "by default, we should hide the errors with a
 * toggle to show/hide them"). While errors are hidden, an error-level message (`level: "error"`:
 * a failed run, a failed turn, an error card) is hidden together with its turn (`turnKey`: an
 * automation run's task goes with its failure), EXCEPT what answers what the person did last:
 *  - the newest entry: the turn of the thread's last message that is not an unsent one (the run
 *    that just failed, the answer to what they just sent);
 *  - an error newer than the person's last (sent) message: it belongs to the current turn;
 *  - a turn holding a message in `keep` (a deep-link target);
 *  - never a message that could not be sent (`unsent`) nor one still being written (`live`).
 * `count`: the error messages hidden; `unread`: the hidden messages whose id is in `unreadIds`. Pure.
 */
export declare function chatHiddenErrors(messages: readonly ChatMessage[], keep?: readonly string[], unreadIds?: readonly string[]): {
    hidden: ReadonlySet<ChatMessage>;
    count: number;
    unread: number;
    unreadHidden: string[];
};
/** How many pages of earlier messages that are all hidden errors the thread asks for by itself, in a row. */
export declare const CHAT_EARLIER_AUTO_ASKS = 3;
/** The jump buttons' words (panel-chat's own chat strings; operator 2026-11-28). */
export declare const CHAT_JUMP_WORDS: {
    readonly start: "Go to the beginning";
    readonly end: "Go to the latest";
};
/** How long the jump buttons stay after the person stops scrolling. */
export declare const CHAT_JUMP_HIDE_MS = 1400;
/** The jump buttons' flags. */
export type ChatJumpFlags = {
    mounted: boolean;
    visible: boolean;
    top: boolean;
    bottom: boolean;
};
/**
 * The jump buttons after one scroll event of the person (pure, constant work): shown, and whether
 * the thread is at its top / bottom. `changed` is false when nothing the buttons show changed: the
 * thread then sets no state.
 */
export declare function chatJumpStep(prev: ChatJumpFlags, m: {
    scrollTop: number;
    scrollHeight: number;
    clientHeight: number;
}): {
    next: ChatJumpFlags;
    changed: boolean;
};
export declare function ChatThread(props: ChatThreadProps): React.ReactElement;
export default ChatThread;
//# sourceMappingURL=chat_thread.d.ts.map