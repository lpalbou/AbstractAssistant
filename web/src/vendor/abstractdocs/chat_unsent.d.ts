import type { ChatMention, ChatMentionSent } from "./mentions.js";
/** The words of a message that could not be sent (panel-chat's own chat strings; a host may rename them). */
export declare const CHAT_UNSENT_WORDS: {
    readonly notSent: "Not sent";
    readonly sending: "Sending…";
    readonly retry: "Retry";
    readonly edit: "Edit";
    readonly discard: "Delete";
    /** Retry's tooltip. */
    readonly retryHint: "Send this message again";
    /** Edit's tooltip. */
    readonly editHint: "Put this message back in the message box";
    /** Delete's tooltip. */
    readonly discardHint: "Remove this message";
};
export type ChatUnsentWords = {
    [K in keyof typeof CHAT_UNSENT_WORDS]: string;
};
/**
 * On a user message: it could not be sent. Data only: the card shows "Not sent" and `reason` (or
 * "Sending…" while `sending`); its actions come from the thread (`messageProps`). Never hidden.
 */
export type ChatUnsent = {
    /** Why, in plain words. */
    reason: string;
    /** A Retry is in flight. */
    sending?: boolean;
};
/** One message `WorkflowChat` could not send, as it keeps it (internal). */
export type UnsentSend = {
    id: string;
    /** The conversation it was written in: shown and retried only there. */
    conversation: string;
    text: string;
    /** The mention chips that were in `text` (Edit puts them back). */
    chips: ChatMention[];
    /** What the send carried (Retry sends the same). */
    mentions: ChatMentionSent[];
    /** The route it was written for: a new message (`onSend`) or guidance to the running run (`onSteer`). */
    route: {
        kind: "send";
    } | {
        kind: "steer";
        mode: "guide" | "queue";
    };
    reason: string;
    sending: boolean;
    /** The id of the thread's last message when it was sent (it shows right after it); null = the thread was empty. */
    after: string | null;
};
/**
 * A message that could not be sent, as a host keeps it between mounts (`WorkflowChat`
 * `onUnsentChange` / `initialUnsent`): plain data, under the conversation identity it was written in
 * (`conversationKey`, else `mentionSessionKey`, else `attachmentScope`). Only messages of a keyed
 * conversation are reported.
 */
export type ChatUnsentCopy = {
    id: string;
    /** The conversation identity it belongs to: shown and retried only there. */
    conversation: string;
    text: string;
    mentions: ChatMentionSent[];
    route: UnsentSend["route"];
    reason: string;
    /** The id of the thread's last message when it was sent; null = the thread was empty. */
    after: string | null;
};
/** The host's copy of a kept message (null for one of an unkeyed conversation: it cannot be told apart later). */
export declare function unsentCopy(e: UnsentSend): ChatUnsentCopy | null;
/** A kept message from the host's copy (its chips are its mentions; never sending). */
export declare function unsentFromCopy(c: ChatUnsentCopy): UnsentSend;
export type UnsentStep = {
    type: "failed";
    entry: UnsentSend;
} | {
    type: "retrying";
    id: string;
} | {
    type: "stopped";
    id: string;
} | {
    type: "sent";
    id: string;
} | {
    type: "drop";
    id: string;
} | {
    type: "drop_conversation";
    conversation: string;
};
/**
 * The unsent messages after one step (pure): `failed` adds the entry or, for a Retry that failed
 * again, replaces it in place with the new reason; `retrying` marks it sending; `stopped` (a Retry the
 * person stopped) is back to not sent with its reason; `sent` and `drop` remove it (a Retry that went
 * leaves nothing behind); `drop_conversation` removes a conversation's. Same array when nothing changed.
 */
export declare function unsentStep(list: readonly UnsentSend[], step: UnsentStep): UnsentSend[];
/**
 * The message is in the thread after all: a user message with the same words AFTER the message
 * that was last when it was sent. Positional: an older message with the same words never counts.
 * When there is no such anchor (the thread was empty: it may have been still loading) or it is not
 * in the thread (an earlier window, a reload), nothing can be told: false (the copy stays until a
 * Retry goes or the person deletes it).
 */
export declare function unsentArrived(messages: readonly {
    id?: string;
    role: string;
    content: string;
    unsent?: unknown;
}[], entry: Pick<UnsentSend, "text" | "after">): boolean;
/**
 * The thread's messages with the unsent ones in their place: each right after the message that was
 * last when it was sent (at the end when that message is not loaded; first when the thread was empty).
 */
export declare function withUnsentMessages<M extends {
    id?: string;
}>(messages: readonly M[], entries: readonly UnsentSend[], present: (entry: UnsentSend) => M): M[];
/** A send the person stopped (Stop, the host's Cancel): an AbortError is never a failure to report. */
export declare function isStoppedSend(reason: unknown): boolean;
/** The reason in words, whatever was thrown: an Error's message, a string, an object's `message` /
 * `detail` / `error` sentence; never "[object Object]". */
export declare function sendFailureReason(reason: unknown): string;
//# sourceMappingURL=chat_unsent.d.ts.map