import type { AfGatewayFetch } from "@abstractframework/ui-kit";
import React from "react";
import { type ComposerAttachment } from "./attachment_uploads.js";
import type { ChatMessage, ChatMessageCardProps } from "./chat_message_card.js";
import { type ChatThreadProps } from "./chat_thread.js";
import { type WorkflowInteraction } from "./workflow_interaction.js";
import type { StreamRepliesMode } from "./llm_delta.js";
import { type AvatarConversationOptions } from "./avatar_conversation.js";
import { type ChatMentionCandidate, type ChatMentionSent } from "./mentions.js";
import { type ChatUnsentCopy, type ChatUnsentWords } from "./chat_unsent.js";
/** What the host's steer door answered (`POST commands {type:"inject_guidance"}`
 * answers `{accepted, duplicate, seq}`; ui-kit `SteerSubmitResult` fits). */
export type ChatSteerResult = {
    accepted: boolean;
    seq?: number;
    duplicate?: boolean;
};
/** "guide": steer the live run (inject_guidance). "queue": hold the message for the next turn. */
export type ChatSteerMode = "guide" | "queue";
export type ChatSteer = {
    /**
     * Called instead of `onSend` while `busy`. The host posts it (ui-kit
     * `submitSteer` posts `inject_guidance` through the app-origin proxy) or
     * queues it for the next turn. The chat never fetches.
     */
    onSteer: (text: string, mode: ChatSteerMode, ctx?: {
        mentions: ChatMentionSent[];
    }) => Promise<ChatSteerResult>;
    /** Default `["guide"]`. With both, the busy composer offers a mode switch. */
    modes?: ChatSteerMode[];
    /** The run is parked on a wait: guidance delivers at its next wake (steers do not wake runs). */
    parked?: boolean;
};
export type ChatToolbar = {
    onNewSession?: () => void | Promise<unknown>;
    onClear?: () => void | Promise<unknown>;
    /** Download the transcript as Markdown (`chatToMarkdown`). */
    exportTranscript?: {
        filename: string;
        heading?: string;
    } | false;
    /** Copy the transcript as Markdown. */
    copyTranscript?: boolean;
};
/** What a send through the chat came to: `sent`; `failed` (kept as a "Not sent" message, or in the
 * Avatar view the words in the box); `stopped` by the person (the words in the box); `held` (the chat
 * could not send now: the words in the box); `partial` (went, some mentions stopped); `moved` (stopped
 * after the person went to another conversation: no box holds the words, the host keeps them). A send
 * still pending when the chat unmounts resolves `stopped` or `failed` with no box holding the words:
 * the host keeps them. */
export type ChatSendOutcome = "sent" | "failed" | "stopped" | "held" | "partial" | "moved";
/** A host's own send through the chat (`WorkflowChatProps.sendRef`). */
export type WorkflowChatSend = (text: string, opts?: {
    mentions?: ChatMentionSent[];
}) => Promise<ChatSendOutcome>;
export type WorkflowChatProps = {
    /** Optional second presentation; the existing controlled composer and actions stay mounted.
     * Its `sessionKey` defaults to `conversationKey`. */
    avatarConversation?: Omit<AvatarConversationOptions, "sessionKey"> & {
        sessionKey?: string;
    };
    /** Fully controlled transcript. The host owns message persistence and identity. */
    messages: ChatMessage[];
    /**
     * Opens the thread with this message at the top instead of at the bottom, once per `key`
     * (`ChatThreadProps.openAt`; e.g. an automation's id and its newest run's first message).
     * Absent = the thread sticks to the bottom, as before.
     */
    openAt?: ChatThreadProps["openAt"];
    /** Earlier messages the host can load (`ChatThreadProps.earlier`): the thread's "load earlier"
     * control, and the person's scroll to the top. Absent = none. */
    earlier?: ChatThreadProps["earlier"];
    /** `false`: no composer (a read-only thread whose host offers no message to send). Default true. */
    composer?: boolean;
    /** The message box's starting height in lines (it grows as the person types). Default 2. */
    composerRows?: number;
    /**
     * The host's own send through the chat (push-to-talk, dictation that sends at once): the chat
     * puts its `send(text, {mentions?})` here. It goes through `onSend` (or the steer) like the
     * composer's Send, so a failure is the same "Not sent" message with Retry / Edit / Delete, kept
     * with its conversation; a pending send is not a failure; a stopped one, or one the chat cannot
     * make now ("held": a busy run, another send in flight), puts the words in the box. When the box
     * held the start of the message (words typed before speaking), it is emptied on failure like a
     * composer send. A host send asked while another send is in flight waits for it, then goes (or is
     * held); the same words asked again while they are being sent are that same send. Mentions are
     * dropped while `mentionsUnavailable`, as for the composer. Resolves with a `ChatSendOutcome`.
     */
    sendRef?: React.MutableRefObject<WorkflowChatSend | null>;
    /** Earlier errors shown or hidden (default hidden): `ChatThreadProps.showErrors`. */
    showErrors?: ChatThreadProps["showErrors"];
    onShowErrorsChange?: ChatThreadProps["onShowErrorsChange"];
    /** The errors toggle's words, e.g. `{ one: "failed run", many: "failed runs" }` (`CHAT_ERROR_WORDS`). */
    errorWords?: ChatThreadProps["errorWords"];
    /** Message ids never hidden with the errors (a link's target): `ChatThreadProps.keepVisible`. */
    keepVisible?: ChatThreadProps["keepVisible"];
    /** Message ids not seen yet, counted in the errors line when hidden: `ChatThreadProps.unreadIds`. */
    unreadIds?: ChatThreadProps["unreadIds"];
    /** The hidden unread messages' marker in the errors line: `ChatThreadProps.renderUnreadMarker`. */
    renderUnreadMarker?: ChatThreadProps["renderUnreadMarker"];
    /**
     * THE identity of the conversation shown (e.g. the session id; an automation's id); without it
     * `mentionSessionKey`, else `attachmentScope`, is the identity (and those two, with
     * `avatarConversation.sessionKey`, default to it). A message that could not be sent is shown and
     * retried only in the conversation it was written in. When the identity changes, the errors are
     * hidden again (unless the host controls `showErrors`); nothing is remounted (a half-typed answer
     * in the question panel stays). With none of the three, a new conversation is recognised when
     * `messages` is replaced by a non-empty list with nothing in common with the previous non-empty
     * one (by ids; without ids, by the first message): an empty thread getting its first message, or
     * a reload through an empty list, is the same conversation.
     */
    conversationKey?: string;
    /** The words of a message that could not be sent (`CHAT_UNSENT_WORDS`). */
    unsentWords?: Partial<ChatUnsentWords>;
    /**
     * The messages that could not be sent, as the host last received them from `onUnsentChange`: read
     * once, when the chat mounts, so a "Not sent" message survives a remount (a host that mounts one
     * chat per conversation). Each shows only under its own conversation identity.
     */
    initialUnsent?: readonly ChatUnsentCopy[];
    /**
     * Told, for one conversation identity at a time, its messages that could not be sent whenever they
     * change: `(list, conversation)`. One is added on a failed send, its reason changes on a failed
     * Retry, and it leaves the list when a Retry goes (even after the chat unmounted), when the person
     * deletes it, or when Edit puts it back in the box. A host keeps a list for all identities,
     * replacing that identity's part (`kept = [...kept.filter((c) => c.conversation !== conversation),
     * ...list]`), passes it back as `initialUnsent`, and lets go of what it holds for a message that left
     * it (a request id kept for a Retry). Chats of different identities can share one list. Drop the
     * list when the person signs out or another account signs in.
     */
    onUnsentChange?: (list: ChatUnsentCopy[], conversation: string) => void;
    /** Authenticated app-origin artifact reads, never model-provided URLs. */
    artifactFetch?: AfGatewayFetch;
    attachmentScope?: string;
    attachmentRun?: {
        runId: string;
        output: unknown;
    };
    /** Fully controlled composer value. It is intentionally retained on failed sends. */
    draft: string;
    onDraftChange: (draft: string) => void;
    /**
     * Submit a chat message. A rejection is a message that could not be sent: the person's bubble
     * stays in the thread marked "Not sent" with the error's message as the reason, and Retry (this
     * same callback again, same words and mentions, once per press), Edit (the words back in the
     * message box) and Delete; the message box is emptied when it still holds those words. A send that
     * is still waiting is not a failure (keep the promise pending); a rejection with an `AbortError`
     * (a send the person cancelled) is not one either and keeps the draft. `signal` is aborted when the user presses Stop during this send
     * (or the chat unmounts): a request/response host ties its fetch to it.
     * `mentions`: the names picked with `@` (`mentionCandidates`) that are in
     * `draft` (each chip written there as "@Name"), in text order: `index` = the
     * gateway's `mention_index` (0, 1, …), `start` = where its "@Name" sits in
     * `draft`; empty without a pick (and while `mentionsUnavailable`). The chips of this send clear once it resolves and
     * stay when it fails, like the draft; chips picked while it is in flight
     * always stay. A send whose mentions stopped partway names the chips to keep
     * as `unsentMentions` on what it resolves or rejects with
     * (`mentionsStoppedError`): only those stay, for the resend.
     */
    onSend: (draft: string, ctx: {
        signal: AbortSignal;
        mentions: ChatMentionSent[];
    }) => void | Promise<unknown>;
    /**
     * `@` mentions in the composer: the names to offer for the query typed after
     * `@` (the host decides the source, e.g. `GET /entities`). Absent: no list,
     * no chips. See `ChatComposer`.
     */
    mentionCandidates?: (query: string) => Promise<ChatMentionCandidate[]>;
    /** The sentence under a chip on the first pick of its name in this conversation. */
    mentionNotice?: (candidate: ChatMentionCandidate) => string | null | undefined;
    /** The conversation "the first pick" counts in (e.g. the session id). */
    mentionSessionKey?: string;
    /** The host's sentence when mentions cannot be used (e.g. "This gateway does not offer
     * mentions yet"): `@` shows it instead of names. See `ChatComposer`. */
    mentionsUnavailable?: string | null;
    /** A sentence about the last mentions sent (e.g. "Castor is in another conversation."). */
    mentionStatus?: string | null;
    busy?: boolean;
    /**
     * The assistant is working on a reply (the host's run state, e.g. `workflowProgress(...).tone
     * === "working"`): three rising dots (`WorkingDots`) sit at the transcript's tail, where the
     * reply will appear. Not shown while an interaction waits on the person, nor in the Avatar view.
     */
    working?: boolean;
    /** Accessible name of the working dots. Default "Working". */
    workingLabel?: string;
    /** Keep the composer active while busy, for hosts that queue/steer messages. */
    sendWhileBusy?: boolean;
    sendLabel?: string;
    /** Optional host-specific explanation while the composer is busy. */
    busyLabel?: string;
    /**
     * Cancels current host work. Only rendered while busy. Stop first aborts
     * the in-flight send's signal (the one `onSend` received), then calls this
     * with that signal; when no send is in flight here (a ledger host whose run
     * outlives `onSend`) the signal is a fresh one, aborted at the same moment.
     */
    onCancel?: (signal: AbortSignal) => void | Promise<unknown>;
    /**
     * Ledger-derived Stop state (`WorkflowSessionSnapshot.stop`). While busy the
     * Stop button reads "Stopping…" for `stopping`. Once the host is no longer
     * busy the composer is back to idle (Send, the host's trailing actions,
     * nothing else): the outcome ("Stopped", or the gateway's forced-stop text)
     * belongs to the host's run status (`workflowProgress`), never the composer.
     */
    stopState?: {
        phase: "stopping" | "stopped" | "forced";
        label: string;
    } | null;
    /** Read-only/observer mode. It disables all actions without hiding context. */
    disabled?: boolean;
    blockedNotice?: React.ReactNode;
    emptyState?: React.ReactNode;
    header?: React.ReactNode;
    footer?: React.ReactNode;
    composerExtras?: React.ReactNode;
    /** Host controls beside Send (e.g. voice); left-side controls stay in composerExtras. */
    composerTrailingActions?: React.ReactNode;
    /** Rounded multiline by default; `legacy` opts into the former layout. */
    composerVariant?: import("./chat_composer.js").ChatComposerVariant;
    /** Optional host-owned attachment picker/action. */
    onAttach?: () => void | Promise<unknown>;
    /**
     * Receives files dropped on the chat (transcript or composer) or pasted into
     * the message field. Setting it turns on the drop zone and paste-to-attach;
     * size policy, upload and chips stay with the host. Folders are refused
     * here with a visible message and never reach the host.
     */
    onFiles?: (files: File[]) => void | Promise<unknown>;
    /** Host-rendered attachment chips, shown inside the composer above the
     * message field. Escape hatch: prefer `attachmentItems`. */
    attachments?: React.ReactNode;
    /**
     * Typed attachment chips (`useAttachmentUploads().items`). While one is
     * queued/uploading/refused/failed, Send refuses with the reason in words
     * (a visible chip is never left behind silently by a send).
     */
    attachmentItems?: ComposerAttachment[];
    /** Required with `attachmentItems`: a refused/failed chip blocks Send until it is removed. */
    onRemoveAttachment?: (id: string) => void;
    onRetryAttachment?: (id: string) => void;
    /** Steer/queue while busy: the send button becomes "Steer"/"Queue". */
    steer?: ChatSteer;
    /** Standard transcript actions in the header row; each only when injected. */
    toolbar?: ChatToolbar;
    /** A pending workflow wait rendered after the transcript. */
    interaction?: WorkflowInteraction | null;
    /** Optional host sanitizer/renderer for every transcript message. */
    renderMarkdown?: (markdown: string) => React.ReactElement;
    placeholder?: string;
    className?: string;
    messageProps?: Omit<ChatMessageCardProps, "message">;
    /**
     * The host's "Stream replies" choice. The widget does not start runs: the
     * host maps it into the start-run input with `streamRepliesRuntime(mode)`
     * — `"on"` → `_runtime.stream: true`, `"off"` → `_runtime.stream: false`,
     * `"gateway_default"` (or omitted) → `_runtime.stream` left unset so the
     * gateway's `agents.streaming_default` decides. Live replies arrive through
     * the transport's `onDelta`; messages carrying `live` render as a streaming
     * bubble whatever this value is. Exposed on the root as `data-stream-replies`.
     */
    streamReplies?: StreamRepliesMode;
};
/**
 * Controlled chat presentation for workflow hosts. Optional artifactFetch supplies
 * authenticated attachment reads; run execution, persistence and approvals stay
 * with the embedding host and controller.
 */
export declare function WorkflowChat(props: WorkflowChatProps): React.ReactElement;
export default WorkflowChat;
//# sourceMappingURL=workflow_chat.d.ts.map